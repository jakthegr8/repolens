"""This month's spend from the answer ledger, and the operator's limit (spec: service-health, "The API reports
this month's spend")."""

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb
from pydantic import ValidationError

from repolens.config import Settings
from repolens.main import create_app


def answer(database_url: str, usage: object, when: str = "now()") -> None:
    """One ledger row with the given usage, made `when` (an SQL expression)."""
    with psycopg.connect(database_url) as conn:
        columns = "created_at, repo_id, question, history_turns, mode, outcome, citations, dropped, retrieved"
        values = f"{when}, 1, 'q', 0, 'agent', 'answered', '[]', '[]', '[]', '[]', %s"
        conn.execute(
            f"INSERT INTO answers ({columns}, tools, usage) VALUES ({values})",  # noqa: S608
            (None if usage is None else Jsonb(usage),),
        )


def spend(settings: Settings) -> dict[str, object]:
    with TestClient(create_app(settings), base_url="http://localhost") as client:
        response = client.get("/spend")
    assert response.status_code == 200
    body: dict[str, object] = response.json()
    return body


def test_spend_sums_this_month(database_url: str) -> None:
    answer(database_url, {"cost_usd": 0.25})
    answer(database_url, {"cost_usd": 0.17})
    # Not counted: last month's answer, a run that called no model, and one whose cost is unknown.
    answer(database_url, {"cost_usd": 5.0}, "now() - interval '40 days'")
    answer(database_url, None)
    answer(database_url, {"cost_usd": None})

    body = spend(Settings(database_url=database_url, spend_limit_usd=20))

    assert body["month_usd"] == pytest.approx(0.42)
    assert body["limit_usd"] == 20


def test_blank_limit_is_no_limit(database_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REPOLENS_SPEND_LIMIT_USD", "  ")

    assert spend(Settings(database_url=database_url)) == {"month_usd": 0, "limit_usd": None}


def test_spend_needs_the_database(client_without_db: TestClient) -> None:
    assert client_without_db.get("/spend").status_code == 503


@pytest.mark.parametrize("limit", ["inf", "nan", "-1", "twenty"])
def test_a_limit_that_is_not_a_finite_amount_is_refused(limit: str, monkeypatch: pytest.MonkeyPatch) -> None:
    # Refused at start-up, as other settings are; infinity would make /spend fail to encode its answer.
    monkeypatch.setenv("REPOLENS_SPEND_LIMIT_USD", limit)

    with pytest.raises(ValidationError):
        Settings()
