"""The answer ledger only ever grows: a trigger refuses every change (spec: answering)."""

import psycopg
import pytest

ROW = (
    "INSERT INTO answers (repo_id, question, history_turns, mode, outcome, citations, dropped, retrieved,"
    " tools) VALUES (1, 'How are passwords hashed?', 0, 'agent', 'answered', '[]', '[]', '[]', '[]')"
    " RETURNING id"
)


@pytest.mark.parametrize(
    "change", ["UPDATE answers SET question = 'changed'", "DELETE FROM answers", "TRUNCATE answers"]
)
def test_rows_cannot_change(database_url: str, change: str) -> None:
    with psycopg.connect(database_url, autocommit=True) as conn:
        (answer_id,) = conn.execute(ROW).fetchone() or (None,)
        with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
            conn.execute(change)

        assert conn.execute("SELECT question FROM answers WHERE id = %s", (answer_id,)).fetchone() == (
            "How are passwords hashed?",
        )
