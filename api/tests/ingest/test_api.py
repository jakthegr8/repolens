"""Ingest over HTTP and from the command line: start, progress, one at a time, recovery and the report
(spec: ingest)."""

import json
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from repolens.cli import main
from repolens.config import Settings
from repolens.embeddings import Embedder
from repolens.ingest.secrets import GitleaksScanner, ScanError

MakeApi = Callable[..., TestClient]
Settle = Callable[[TestClient], dict[str, Any]]


class GatedScanner:
    """Holds its scan until the test opens the gate, so an ingest stays in progress."""

    def __init__(self) -> None:
        self.started, self.gate = threading.Event(), threading.Event()

    def scan(self, root: Path) -> dict[str, str]:
        self.started.set()
        self.gate.wait(timeout=30)
        return {}


class FailingScanner:
    def scan(self, root: Path) -> dict[str, str]:
        raise ScanError("gitleaks exited with status 2")


def test_ingest_progress_reported(
    make_api: MakeApi, settle: Settle, database_url: str, sources: Path, fake_embedder: Embedder
) -> None:
    settings = Settings(database_url=database_url, sources_root=sources)
    api = make_api(settings, embedder=fake_embedder, scanner=GitleaksScanner())

    started = api.post("/repos", json={"source": "tiny-shop"})
    report = settle(api)

    assert started.status_code == 202
    assert started.json()["status"] == "indexing"
    assert report["last_attempt"] is None
    index = report["index"]
    assert (index["id"], index["status"], index["files"], index["skipped"]) == (
        started.json()["id"],
        "ready",
        10,
        0,
    )


def test_concurrent_ingest_refused(
    make_api: MakeApi, settle: Settle, database_url: str, sources: Path, fake_embedder: Embedder
) -> None:
    scanner = GatedScanner()
    api = make_api(
        Settings(database_url=database_url, sources_root=sources), embedder=fake_embedder, scanner=scanner
    )

    first = api.post("/repos", json={"source": "tiny-shop"})
    try:
        assert scanner.started.wait(timeout=30)
        progress = api.get("/repos/current").json()["last_attempt"]
        second = api.post("/repos", json={"source": "tiny-shop"})
    finally:
        scanner.gate.set()

    assert (progress["status"], progress["phase"]) == ("indexing", "scan")
    assert first.status_code == 202
    assert second.status_code == 409
    assert second.json()["detail"] == "an ingest is already running"
    assert settle(api)["index"]["id"] == first.json()["id"]  # the running ingest was unaffected


def test_model_load_failure_ends_the_attempt(
    make_api: MakeApi, settle: Settle, database_url: str, sources: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken_loader(*_: object, **__: object) -> Embedder:
        raise RuntimeError("the ONNX runtime broke")

    monkeypatch.setattr("repolens.main.load_embedder", broken_loader)
    api = make_api(Settings(database_url=database_url, sources_root=sources), scanner=GitleaksScanner())

    api.post("/repos", json={"source": "tiny-shop"})
    attempt = settle(api)["last_attempt"]

    assert (attempt["status"], attempt["error"]) == ("failed", "internal error: RuntimeError")
    assert api.post("/repos", json={"source": "tiny-shop"}).status_code == 202  # the slot was freed


def test_interrupted_ingest_marked_failed(
    make_api: MakeApi, settle: Settle, database_url: str, sources: Path, fake_embedder: Embedder
) -> None:
    with psycopg.connect(database_url) as conn:
        (stale,) = (
            conn.execute(
                "INSERT INTO repos (source, provider, status, phase, embedder, chunker_version)"
                " VALUES ('/sources/gone', 'local', 'indexing', 'embed', 'fake', '1') RETURNING id"
            ).fetchone()
            or ()
        )

    api = make_api(
        Settings(database_url=database_url, sources_root=sources),
        embedder=fake_embedder,
        scanner=GitleaksScanner(),
    )

    with psycopg.connect(database_url) as conn:
        row = conn.execute("SELECT status, error FROM repos WHERE id = %s", (stale,)).fetchone()
    assert row == ("failed", "interrupted")
    assert api.post("/repos", json={"source": "tiny-shop"}).status_code == 202
    assert settle(api)["index"]["status"] == "ready"


def test_report_shows_failed_last_attempt(
    make_api: MakeApi, settle: Settle, database_url: str, sources: Path, fake_embedder: Embedder
) -> None:
    settings = Settings(database_url=database_url, sources_root=sources)
    healthy = make_api(settings, embedder=fake_embedder, scanner=GitleaksScanner())
    healthy.post("/repos", json={"source": "tiny-shop"})
    ready = settle(healthy)["index"]
    broken = make_api(settings, embedder=fake_embedder, scanner=FailingScanner())

    broken.post("/repos", json={"source": "tiny-shop"})
    report = settle(broken)

    assert report["index"]["id"] == ready["id"]
    attempt = report["last_attempt"]
    assert (attempt["status"], attempt["phase"], attempt["error"]) == (
        "failed",
        "scan",
        "gitleaks exited with status 2",
    )


def test_no_report_before_any_ingest(make_api: MakeApi, database_url: str, fake_embedder: Embedder) -> None:
    api = make_api(Settings(database_url=database_url), embedder=fake_embedder)

    response = api.get("/repos/current")

    assert response.status_code == 404
    assert response.json()["detail"] == "no repository has been ingested"


@pytest.mark.parametrize(
    ("source", "message"),
    [
        ("http://example.com/owner/repo", "https://github.com/<owner>/<repo>"),
        ("../outside", "outside the sources root"),
    ],
)
def test_invalid_source_rejected(
    make_api: MakeApi, database_url: str, sources: Path, fake_embedder: Embedder, source: str, message: str
) -> None:
    api = make_api(Settings(database_url=database_url, sources_root=sources), embedder=fake_embedder)
    (sources.parent / "outside").mkdir()

    response = api.post("/repos", json={"source": source})

    assert response.status_code == 400
    assert message in response.json()["detail"]


def test_cli_ingest_prints_report(
    make_api: MakeApi,
    database_url: str,
    sources: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("REPOLENS_DATABASE_URL", database_url)
    monkeypatch.setenv("REPOLENS_SOURCES_ROOT", str(sources))
    monkeypatch.setenv("REPOLENS_EMBEDDER", "BAAI/bge-small-en-v1.5")

    assert main(["ingest", "tiny-shop"]) == 0

    printed = json.loads(capsys.readouterr().out)
    api = make_api(Settings(database_url=database_url, sources_root=sources))
    assert printed == api.get("/repos/current").json()
    assert printed["index"]["embedder"] == "BAAI/bge-small-en-v1.5"
