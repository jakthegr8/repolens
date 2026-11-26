"""Embedding models behind one seam, run locally with no API key and pinned to exact revisions.

fastembed runs the models with ONNX Runtime, without PyTorch. It adds no query or document prefixes, so this
module adds the ones each model card asks for. Left to itself, fastembed also fetches the newest revision of a
model; here each model is fetched at a pinned commit, so retrieval results stay comparable between runs.
"""

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from fastembed import TextEmbedding

# Internal to fastembed, but it builds the exact tokenizer and input limit fastembed itself uses. The version
# is capped below 0.10 in pyproject.toml, so a change to it shows up as a deliberate upgrade.
from fastembed.common.preprocessor_utils import load_tokenizer
from huggingface_hub import constants, snapshot_download
from huggingface_hub.errors import LocalEntryNotFoundError


class Embedder(Protocol):
    """What ingest and search need from an embedding model."""

    @property
    def model_id(self) -> str: ...

    @property
    def dim(self) -> int: ...

    @property
    def max_tokens(self) -> int: ...

    def count_tokens(self, text: str) -> int:
        """Tokens the model reads for `text` as a document, its prefix and special tokens included."""
        ...

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


@dataclass(frozen=True)
class Model:
    """Where a model's files live, at which commit, and the prefixes its card asks for."""

    repository: str
    revision: str
    onnx_file: str
    query_prefix: str = ""
    document_prefix: str = ""


# The prefixes come from each model card: https://huggingface.co/BAAI/bge-small-en-v1.5 (an instruction for
# short queries against passages), https://huggingface.co/nomic-ai/nomic-embed-text-v1.5 (task prefixes, which
# it requires) and https://huggingface.co/jinaai/jina-embeddings-v2-base-code (none).
MODELS = {
    "BAAI/bge-small-en-v1.5": Model(
        "Qdrant/bge-small-en-v1.5-onnx-Q",
        "aa8f8b060edb00e03bfdd08813a2949946c8ba55",
        "model_optimized.onnx",
        query_prefix="Represent this sentence for searching relevant passages: ",
    ),
    "nomic-ai/nomic-embed-text-v1.5-Q": Model(
        "nomic-ai/nomic-embed-text-v1.5",
        "e9b6763023c676ca8431644204f50c2b100d9aab",
        "onnx/model_quantized.onnx",
        query_prefix="search_query: ",
        document_prefix="search_document: ",
    ),
    "jinaai/jina-embeddings-v2-base-code": Model(
        "jinaai/jina-embeddings-v2-base-code",
        "516f4baf13dec4ddddda8631e019b5737c8bc250",
        "onnx/model.onnx",
    ),
}
_TOKENIZER_FILES = ["config.json", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json"]
_REQUIRED_TOKENIZER_FILES = ["tokenizer.json", "tokenizer_config.json"]  # the others are optional

# Parameters. Attention memory grows with the square of an input's length, and fastembed pads a batch to its
# longest document: measured on 2026-11-26, one 830-token document in a batch of 32 took nomic to a 5 GB peak.
# So no document may exceed MAX_INPUT_TOKENS, whatever the model accepts (the chunker gives a longer line
# its own chunk, with a marker for the model), and a batch holds at most TOKENS_PER_BATCH, padding included.
MAX_INPUT_TOKENS = 1024
TOKENS_PER_BATCH = 8192


class ModelMissing(RuntimeError):
    """The model is not in the local cache, and downloading is not allowed."""


class UnknownModel(ValueError):
    """The configured model is not one RepoLens can run."""


def fetch(model_id: str, cache_dir: Path | None = None, *, offline: bool = False) -> Path:
    """The folder holding the model's files at its pinned revision. They are downloaded first, unless
    `offline`."""
    model = _model(model_id)
    try:
        folder = snapshot_download(
            model.repository,
            revision=model.revision,
            allow_patterns=[model.onnx_file, *_TOKENIZER_FILES],
            cache_dir=cache_dir,
            # Offline, the cache alone answers. Otherwise huggingface_hub may list the repository online, and
            # in offline mode that refuses even when every file is cached.
            local_files_only=offline or constants.HF_HUB_OFFLINE,
        )
    except LocalEntryNotFoundError as missing:
        raise _missing(model_id) from missing
    # Offline, the cache returns the revision's folder even when a fetch stopped partway.
    if any(not (Path(folder) / name).is_file() for name in [model.onnx_file, *_REQUIRED_TOKENIZER_FILES]):
        raise _missing(model_id)
    return Path(folder)


def _missing(model_id: str) -> ModelMissing:
    blocked = (
        " (HF_HUB_OFFLINE is set, so nothing can be downloaded: unset it first)"
        if constants.HF_HUB_OFFLINE
        else ""
    )
    return ModelMissing(
        f"embedding model {model_id} at {MODELS[model_id].revision[:7]} is not cached; "
        f"fetch it with `python -m repolens.embeddings {model_id}`{blocked}"
    )


class FastEmbedEmbedder:
    """One pinned model, run by fastembed, that counts tokens with the model's own tokenizer."""

    def __init__(self, model_id: str, model: Model, folder: Path) -> None:
        self.model_id = model_id
        self.folder = folder
        self._model = model
        self._engine = TextEmbedding(model_id, specific_model_path=str(folder), local_files_only=True)
        self.dim = self._engine.embedding_size
        # The tokenizer fastembed feeds the model, which cuts input at the model's limit. A copy without the
        # cut counts a long text in full, so the chunker can tell when it would not fit.
        tokenizer, _ = load_tokenizer(folder)
        self.model_limit = int((tokenizer.truncation or {})["max_length"])  # what the model itself accepts
        self.max_tokens = min(self.model_limit, MAX_INPUT_TOKENS)
        tokenizer.no_truncation()
        tokenizer.no_padding()
        self._tokenizer = tokenizer

    def count_tokens(self, text: str) -> int:
        return len(self._tokenizer.encode(self._model.document_prefix + text).ids)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        documents = [self._model.document_prefix + text for text in texts]
        lengths = [len(encoding.ids) for encoding in self._tokenizer.encode_batch(documents)]
        vectors: list[list[float]] = [[] for _ in documents]
        for batch in token_batches(lengths, TOKENS_PER_BATCH):
            embedded = self._engine.embed([documents[index] for index in batch], batch_size=len(batch))
            for index, vector in zip(batch, embedded, strict=True):
                vectors[index] = vector.tolist()
        return vectors

    def embed_query(self, text: str) -> list[float]:
        (vector,) = self._engine.embed([self._model.query_prefix + text])
        return list(vector.tolist())


def token_batches(lengths: Sequence[int], budget: int) -> list[list[int]]:
    """Group document indexes, shortest first, so that each batch's size times its longest document stays
    within `budget`. A document over the budget forms a batch of its own."""
    batches: list[list[int]] = []
    batch: list[int] = []
    for index in sorted(range(len(lengths)), key=lengths.__getitem__):
        if batch and (len(batch) + 1) * lengths[index] > budget:
            batches.append(batch)
            batch = []
        batch.append(index)
    return [*batches, batch] if batch else batches


def load_embedder(
    model_id: str, cache_dir: Path | None = None, *, offline: bool = False
) -> FastEmbedEmbedder:
    return FastEmbedEmbedder(model_id, _model(model_id), fetch(model_id, cache_dir, offline=offline))


def _model(model_id: str) -> Model:
    try:
        return MODELS[model_id]
    except KeyError:
        raise UnknownModel(
            f"unknown embedding model {model_id!r}; choose one of {', '.join(MODELS)}"
        ) from None


def main(argv: Sequence[str] | None = None) -> None:
    """Fetch models at their pinned revisions, then print each one's dimensions and input limit."""
    parser = argparse.ArgumentParser(prog="python -m repolens.embeddings", description=main.__doc__)
    parser.add_argument("models", nargs="+", choices=list(MODELS), metavar="MODEL")
    parser.add_argument("--offline", action="store_true", help="use the local cache only")
    args = parser.parse_args(argv)
    for model_id in args.models:
        embedder = load_embedder(model_id, offline=args.offline)
        revision = MODELS[model_id].revision[:7]
        limit = f"{embedder.model_limit} tokens"
        if embedder.max_tokens < embedder.model_limit:
            limit += f", of which RepoLens uses {embedder.max_tokens}"
        print(f"{model_id} at {revision}: {embedder.dim} dimensions, {limit}")


if __name__ == "__main__":
    main()
