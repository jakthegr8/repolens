"""The embedding seam: a deterministic fake, and local models pinned to exact revisions (design 7).

The real-model tests use the smallest candidate, which `make models` fetches before the tests run, so they
need no network.
"""

import dataclasses
import math
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest
from huggingface_hub import constants

from repolens.embeddings import (
    MODELS,
    Embedder,
    FastEmbedEmbedder,
    ModelMissing,
    fetch,
    load_embedder,
    main,
    token_batches,
)
from repolens.ingest.chunker import TokenCounter

TEST_MODEL = "BAAI/bge-small-en-v1.5"
TEXTS = ["def verify_token(token: str) -> int:", "How are passwords hashed?", "SELECT id FROM orders", "x"]


def close(first: Sequence[float], second: Sequence[float]) -> bool:
    return all(math.isclose(a, b, abs_tol=1e-4) for a, b in zip(first, second, strict=True))


def dot(first: Sequence[float], second: Sequence[float]) -> float:
    return sum(a * b for a, b in zip(first, second, strict=True))


def same_direction(first: Sequence[float], second: Sequence[float]) -> bool:
    """Equal for retrieval, which ranks by cosine. Measured on 2026-11-26: padding in a batch moves the
    quantized bge-small vectors by up to 2e-4 per component, at a cosine similarity of 1.000000."""
    return dot(first, second) / math.sqrt(dot(first, first) * dot(second, second)) > 0.99999


@pytest.fixture(params=["fake", "bge"])
def embedder(request: pytest.FixtureRequest, fake_embedder: Embedder, bge: FastEmbedEmbedder) -> Embedder:
    return fake_embedder if request.param == "fake" else bge


def test_vectors_have_the_model_dimension(embedder: Embedder) -> None:
    vectors = embedder.embed_documents(TEXTS)

    assert len(vectors) == len(TEXTS)
    assert all(len(vector) == embedder.dim for vector in vectors)
    assert len(embedder.embed_query("token")) == embedder.dim


def test_embedding_is_deterministic(embedder: Embedder) -> None:
    first, second = embedder.embed_documents(TEXTS), embedder.embed_documents(TEXTS)

    assert all(close(a, b) for a, b in zip(first, second, strict=True))


def test_batching_does_not_change_vectors(embedder: Embedder) -> None:
    together = embedder.embed_documents(TEXTS)
    alone = [embedder.embed_documents([text])[0] for text in TEXTS]

    assert all(same_direction(a, b) for a, b in zip(together, alone, strict=True))


def test_token_counts_grow_with_the_text(embedder: Embedder) -> None:
    assert embedder.max_tokens > 0
    assert embedder.count_tokens("one two three") > embedder.count_tokens("one")


def test_fake_limit_is_configurable(make_counter: Callable[[int], TokenCounter]) -> None:
    assert make_counter(64).max_tokens == 64


def test_fake_puts_texts_sharing_words_near(fake_embedder: Embedder) -> None:
    query = fake_embedder.embed_query("where is the password hashed")
    near, far = fake_embedder.embed_documents(["def hash_password(password): ...", "def list_orders(): ..."])

    assert dot(query, near) > dot(query, far)


def test_model_counts_its_whole_input(bge: FastEmbedEmbedder) -> None:
    assert (bge.model_id, bge.dim, bge.max_tokens) == (TEST_MODEL, 384, 512)
    assert bge.count_tokens("hello") == 3  # [CLS] hello [SEP]
    assert bge.count_tokens("word " * 2000) > 2000  # counted in full, never cut at the model's limit


def test_query_carries_the_model_prefix(bge: FastEmbedEmbedder) -> None:
    question = "how are passwords stored"
    prefixed = bge.embed_documents([MODELS[TEST_MODEL].query_prefix + question])[0]
    plain = bge.embed_documents([question])[0]

    query = bge.embed_query(question)

    assert close(query, prefixed)
    assert not close(query, plain)


def test_document_prefix_is_read_and_counted(bge: FastEmbedEmbedder) -> None:
    card = dataclasses.replace(MODELS[TEST_MODEL], document_prefix="search_document: ")
    prefixed = FastEmbedEmbedder(TEST_MODEL, card, bge.folder)
    text = "def verify_token(token: str) -> int:"

    assert prefixed.count_tokens(text) == bge.count_tokens(f"search_document: {text}")
    assert close(prefixed.embed_documents([text])[0], bge.embed_documents([f"search_document: {text}"])[0])
    assert not close(prefixed.embed_documents([text])[0], bge.embed_documents([text])[0])


def test_batches_fit_the_token_budget() -> None:
    lengths = [600, 10, 2000, 600, 300]

    batches = token_batches(lengths, budget=1200)

    # Sorted by length, so each batch pads to its own last document. A document over the budget goes alone.
    assert batches == [[1, 4], [0, 3], [2]]
    assert all(len(batch) * lengths[batch[-1]] <= 1200 for batch in batches if len(batch) > 1)


def test_batches_return_vectors_in_input_order(
    bge: FastEmbedEmbedder, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("repolens.embeddings.TOKENS_PER_BATCH", 16)  # forces several batches
    texts = ["a much longer document about orders, their totals and their discounts", *TEXTS, "x y"]

    batched = bge.embed_documents(texts)

    assert all(
        same_direction(vector, bge.embed_documents([text])[0])
        for vector, text in zip(batched, texts, strict=True)
    )


def test_input_is_capped_for_long_context_models(
    bge: FastEmbedEmbedder, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Measured on 2026-11-26: one 830-token document in a fastembed batch of 32 took nomic to a 5 GB peak,
    # and one of 4,718 tokens was killed, because the whole batch pads to its longest document.
    monkeypatch.setattr("repolens.embeddings.MAX_INPUT_TOKENS", 100)

    capped = FastEmbedEmbedder(TEST_MODEL, MODELS[TEST_MODEL], bge.folder)

    assert capped.max_tokens == 100


def test_prefixes_follow_the_model_cards() -> None:
    nomic, bge_card, jina = (
        MODELS["nomic-ai/nomic-embed-text-v1.5-Q"],
        MODELS["BAAI/bge-small-en-v1.5"],
        MODELS["jinaai/jina-embeddings-v2-base-code"],
    )

    assert (nomic.query_prefix, nomic.document_prefix) == ("search_query: ", "search_document: ")
    assert bge_card.query_prefix == "Represent this sentence for searching relevant passages: "
    assert (bge_card.document_prefix, jina.query_prefix, jina.document_prefix) == ("", "", "")


def test_every_model_is_pinned_to_a_revision(bge: FastEmbedEmbedder) -> None:
    assert len(MODELS) == 4
    assert all(re.fullmatch(r"[0-9a-f]{40}", model.revision) for model in MODELS.values())
    assert bge.folder.name == MODELS[TEST_MODEL].revision  # the cache keeps each revision in its own folder


def test_offline_mode_reads_the_cache_alone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Found by the compose smoke: in the image the app user could not read the tree listing that the Hugging
    # Face cache keeps beside a model, so loading fell back to the network, and offline mode refused it.
    model = MODELS[TEST_MODEL]
    name = f"models--{model.repository.replace('/', '--')}"
    # Only the snapshot, with its links resolved: no tree listing, no refs, no shared blob store.
    shutil.copytree(Path(constants.HF_HUB_CACHE) / name / "snapshots", tmp_path / name / "snapshots")
    monkeypatch.setattr(constants, "HF_HUB_OFFLINE", True)

    assert fetch(TEST_MODEL, cache_dir=tmp_path).name == model.revision


def test_missing_model_fails_offline(tmp_path: Path) -> None:
    with pytest.raises(ModelMissing, match=re.escape("python -m repolens.embeddings BAAI/bge-small-en-v1.5")):
        load_embedder(TEST_MODEL, cache_dir=tmp_path, offline=True)


def test_partly_fetched_model_reported_missing(tmp_path: Path) -> None:
    model = MODELS[TEST_MODEL]
    folder = tmp_path / f"models--{model.repository.replace('/', '--')}" / "snapshots" / model.revision
    folder.mkdir(parents=True)
    (folder / "tokenizer.json").write_text("{}\n")  # the ONNX file never arrived

    with pytest.raises(ModelMissing, match="not cached"):
        load_embedder(TEST_MODEL, cache_dir=tmp_path, offline=True)


def test_missing_model_names_offline_mode(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "HF_HUB_OFFLINE", True)

    with pytest.raises(ModelMissing, match="HF_HUB_OFFLINE is set, so nothing can be downloaded"):
        fetch(TEST_MODEL, cache_dir=tmp_path)


def test_unknown_model_rejected() -> None:
    with pytest.raises(ValueError, match="unknown embedding model"):
        load_embedder("acme/embedder")


def test_command_reports_dimensions_and_limit(capsys: pytest.CaptureFixture[str]) -> None:
    main(["--offline", TEST_MODEL])

    revision = MODELS[TEST_MODEL].revision[:7]
    assert capsys.readouterr().out == f"{TEST_MODEL} at {revision}: 384 dimensions, 512 tokens\n"


def test_onnx_runtime_telemetry_stays_off(tmp_path: Path) -> None:
    """ONNX Runtime keeps its telemetry state in the home folder, so a fresh one shows whether it started."""
    env = {name: value for name, value in os.environ.items() if name != "ORT_DISABLE_TELEMETRY"}
    probe = (
        "from repolens.embeddings import load_embedder; "
        f"load_embedder({TEST_MODEL!r}, offline=True).embed_query('x')"
    )
    subprocess.run(
        [sys.executable, "-c", probe], env={**env, "HOME": str(tmp_path)}, check=True, capture_output=True
    )

    assert not list(tmp_path.rglob(".onnxruntime"))


def test_explicit_telemetry_setting_is_kept() -> None:
    probe = "import os, repolens; print(os.environ['ORT_DISABLE_TELEMETRY'])"
    env = {**os.environ, "ORT_DISABLE_TELEMETRY": "0"}
    shown = subprocess.run([sys.executable, "-c", probe], env=env, check=True, capture_output=True, text=True)

    assert shown.stdout.strip() == "0"
