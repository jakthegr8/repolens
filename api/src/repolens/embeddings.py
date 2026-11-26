"""Embedding models behind one seam, pinned to exact revisions: local models that need no API key, and
voyage-code-4, which runs on Voyage's API when its key is set.

fastembed runs the local models with ONNX Runtime, without PyTorch. It adds no query or document prefixes, so
this module adds the ones each model card asks for. Left to itself, fastembed also fetches the newest revision
of a model; here each model is fetched at a pinned commit, so retrieval results stay comparable between runs.
"""

import argparse
import http.client
import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from email.message import Message
from pathlib import Path
from typing import IO, Protocol

from fastembed import TextEmbedding

# Internal to fastembed, but it builds the exact tokenizer and input limit fastembed itself uses. The version
# is capped below 0.10 in pyproject.toml, so a change to it shows up as a deliberate upgrade.
from fastembed.common.preprocessor_utils import load_tokenizer
from huggingface_hub import constants, snapshot_download
from huggingface_hub.errors import LocalEntryNotFoundError
from pydantic import SecretStr
from tokenizers import Tokenizer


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
    """Where a model's files live, at which commit, and the prefixes its card asks for. A hosted model has no
    ONNX file: only its tokenizer is fetched, to count tokens, and the model runs on its provider's API."""

    repository: str
    revision: str
    onnx_file: str | None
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
    # Hosted: the tokenizer at https://huggingface.co/MongoDB/voyage-code-4, where voyageai/voyage-code-4
    # redirects. Voyage adds its own prompts, so RepoLens adds none (m2-answers, design decision 19).
    "voyage-code-4": Model("MongoDB/voyage-code-4", "ac780b405e54ff8b3aff681270e0e03840fed2f3", None),
}
_TOKENIZER_FILES = ["config.json", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json"]
_REQUIRED_TOKENIZER_FILES = ["tokenizer.json", "tokenizer_config.json"]  # the others are optional

# Parameters. Attention memory grows with the square of an input's length, and fastembed pads a batch to its
# longest document: measured on 2026-11-26, one 830-token document in a batch of 32 took nomic to a 5 GB peak.
# So no document may exceed MAX_INPUT_TOKENS, whatever the model accepts (the chunker gives a longer line
# its own chunk, with a marker for the model), and a batch holds at most TOKENS_PER_BATCH, padding included.
MAX_INPUT_TOKENS = 1024
TOKENS_PER_BATCH = 8192

# Voyage's API, from its docs on 2026-11-26 (m2-answers, design decision 19). The request names no output
# dimension, since the docs disagree on whether voyage-code-4 takes one, so every vector's length is checked.
VOYAGE_URL = "https://api.voyageai.com/v1/embeddings"
VOYAGE_DIM = 1024  # the model table's default
VOYAGE_CONTEXT_TOKENS = 32_000
VOYAGE_MAX_INPUTS = 1000  # per request, Voyage's stated limit
# Voyage prepends this to every document (its docs, `input_type`), so a document's count includes it.
VOYAGE_DOCUMENT_PROMPT = "Represent the document for retrieval: "
# Parameters, not facts from the docs. They state no per-request token limit for voyage-code-4, and the lowest
# they state for any model is 120,000. The waits come before the second and third attempts, as for Claude.
VOYAGE_TOKENS_PER_REQUEST = 100_000
VOYAGE_TIMEOUT_S = 30.0
VOYAGE_BACKOFF_S = (1.0, 2.0)


class ModelMissing(RuntimeError):
    """The model is not in the local cache, and downloading is not allowed."""


class UnknownModel(ValueError):
    """The configured model is not one RepoLens can run."""


class EmbeddingFailed(RuntimeError):
    """A hosted model's API refused a request, sent back something unusable, or could not be reached. The
    message gives the status or the shape, and the API's own reason, cut short; RepoLens adds none of the text
    it sent."""


def fetch(model_id: str, cache_dir: Path | None = None, *, offline: bool = False) -> Path:
    """The folder holding the model's files at its pinned revision. They are downloaded first, unless
    `offline`."""
    model = _model(model_id)
    try:
        folder = snapshot_download(
            model.repository,
            revision=model.revision,
            allow_patterns=[*_model_files(model), *_TOKENIZER_FILES],
            cache_dir=cache_dir,
            # Offline, the cache alone answers. Otherwise huggingface_hub may list the repository online, and
            # in offline mode that refuses even when every file is cached.
            local_files_only=offline or constants.HF_HUB_OFFLINE,
        )
    except LocalEntryNotFoundError as missing:
        raise _missing(model_id) from missing
    # Offline, the cache returns the revision's folder even when a fetch stopped partway.
    if any(
        not (Path(folder) / name).is_file() for name in [*_model_files(model), *_REQUIRED_TOKENIZER_FILES]
    ):
        raise _missing(model_id)
    return Path(folder)


def _model_files(model: Model) -> list[str]:
    return [model.onnx_file] if model.onnx_file else []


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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuses every redirect, which then fails as an HTTP error, so the key goes to Voyage alone."""

    def redirect_request(
        self, req: urllib.request.Request, fp: IO[bytes], code: int, msg: str, headers: Message, newurl: str
    ) -> None:
        return None


class VoyageEmbedder:
    """voyage-code-4 on Voyage's API. Every text it embeds, document or query, leaves the machine."""

    def __init__(
        self,
        model_id: str,
        folder: Path,
        api_key: SecretStr,
        *,
        url: str = VOYAGE_URL,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.model_id = model_id
        self.folder = folder
        self.dim = VOYAGE_DIM
        self.model_limit = VOYAGE_CONTEXT_TOKENS
        self.max_tokens = MAX_INPUT_TOKENS  # the chunk cap, shared with the local models
        self.tokens_used = 0  # as Voyage reports them
        self._key = api_key
        self._url = url
        self._sleep = sleep
        self._opener = urllib.request.build_opener(_NoRedirect)
        self._tokenizer = counting_tokenizer(folder)

    def count_tokens(self, text: str) -> int:
        return len(self._tokenizer.encode(VOYAGE_DOCUMENT_PROMPT + text).ids)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        lengths = [
            len(encoding.ids)
            for encoding in self._tokenizer.encode_batch([VOYAGE_DOCUMENT_PROMPT + text for text in texts])
        ]
        vectors: list[list[float]] = [[] for _ in texts]
        # token_batches bounds a batch's size times its longest text, which bounds the sum Voyage limits too.
        for batch in token_batches(lengths, VOYAGE_TOKENS_PER_REQUEST):
            for start in range(0, len(batch), VOYAGE_MAX_INPUTS):
                part = batch[start : start + VOYAGE_MAX_INPUTS]
                for index, vector in zip(
                    part, self._embed([texts[i] for i in part], "document"), strict=True
                ):
                    vectors[index] = vector
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "query")[0]

    def _embed(self, inputs: list[str], input_type: str) -> list[list[float]]:
        body = {"input": inputs, "model": self.model_id, "input_type": input_type, "truncation": False}
        reply = self._post(json.dumps(body).encode())
        try:
            payload = json.loads(reply)
            data = sorted(payload["data"], key=lambda item: int(item["index"]))
            vectors: list[list[float]] = [list(item["embedding"]) for item in data]
            tokens = int(payload.get("usage", {}).get("total_tokens", 0))
        except (ValueError, KeyError, TypeError, AttributeError) as unusable:
            raise EmbeddingFailed(f"Voyage sent an unusable reply ({type(unusable).__name__})") from None
        if len(vectors) != len(inputs):
            raise EmbeddingFailed(f"Voyage returned {len(vectors)} vectors for {len(inputs)} inputs")
        if wrong := {len(vector) for vector in vectors} - {self.dim}:
            raise EmbeddingFailed(f"Voyage returned vectors of {min(wrong)} values, not {self.dim}")
        self.tokens_used += tokens
        return vectors

    def _post(self, body: bytes) -> bytes:
        """POST to Voyage, retrying 429, 5xx and network errors. Three attempts in all."""
        headers = {
            "Authorization": f"Bearer {self._key.get_secret_value()}",
            "Content-Type": "application/json",
        }
        attempt = 1
        while True:
            # The URL is Voyage's constant, or a test's stub on 127.0.0.1; no setting can change it.
            request = urllib.request.Request(self._url, data=body, headers=headers, method="POST")  # noqa: S310
            try:
                with self._opener.open(request, timeout=VOYAGE_TIMEOUT_S) as response:
                    reply: bytes = response.read()
                    return reply
            except urllib.error.HTTPError as refused:
                failure = f"Voyage answered {refused.code}{_detail(refused)}"
                if refused.code != 429 and refused.code < 500:
                    raise EmbeddingFailed(failure) from None
            # Refused or dropped connections, timeouts, and a body cut short.
            except (OSError, http.client.HTTPException) as unreachable:
                failure = (
                    f"could not reach Voyage: {type(getattr(unreachable, 'reason', unreachable)).__name__}"
                )
            if attempt > len(VOYAGE_BACKOFF_S):
                raise EmbeddingFailed(f"{failure} (after {attempt} attempts)") from None
            self._sleep(VOYAGE_BACKOFF_S[attempt - 1])
            attempt += 1


def counting_tokenizer(folder: Path) -> Tokenizer:
    """A hosted model's tokenizer, set to count a text in full."""
    tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    return tokenizer


def _detail(refused: urllib.error.HTTPError) -> str:
    """Voyage's own reason for a refusal, cut short. Its errors describe the request, not the text sent."""
    try:
        detail = json.load(refused).get("detail")
    except (ValueError, OSError, AttributeError):
        return ""
    finally:
        refused.close()
    return f": {str(detail)[:200]}" if detail else ""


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
    model_id: str, cache_dir: Path | None = None, *, offline: bool = False, api_key: SecretStr | None = None
) -> FastEmbedEmbedder | VoyageEmbedder:
    model = _model(model_id)
    if model.onnx_file is None:
        if api_key is None:
            raise ModelMissing(f"{model_id} runs on Voyage's API and needs VOYAGE_API_KEY, which is not set")
        return VoyageEmbedder(model_id, fetch(model_id, cache_dir, offline=offline), api_key)
    return FastEmbedEmbedder(model_id, model, fetch(model_id, cache_dir, offline=offline))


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
        revision = MODELS[model_id].revision[:7]
        if MODELS[model_id].onnx_file is None:
            vocabulary = counting_tokenizer(fetch(model_id, offline=args.offline)).get_vocab_size()
            print(
                f"{model_id} at {revision}: tokenizer of {vocabulary} tokens; the model runs on Voyage's API"
            )
            continue
        embedder = load_embedder(model_id, offline=args.offline)
        limit = f"{embedder.model_limit} tokens"
        if embedder.max_tokens < embedder.model_limit:
            limit += f", of which RepoLens uses {embedder.max_tokens}"
        print(f"{model_id} at {revision}: {embedder.dim} dimensions, {limit}")


if __name__ == "__main__":
    main()
