"""SSE: Snapshot, Done, keine Lösungen im Stream."""

from __future__ import annotations

import json
from uuid import uuid4

from app.routers.games import _fingerprint
from schemas.game import QuizQuestion
from tests.conftest import question_payload


def _events(client, game_id, limit: int = 20) -> list[str]:
    lines: list[str] = []
    with client.stream("GET", f"/games/{game_id}/events") as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        for line in response.iter_lines():
            lines.append(line)
            if line.startswith("event: done") or len(lines) >= limit:
                break
    return lines


def test_fertiges_spiel_liefert_snapshot_und_done(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)

    lines = _events(test_app.client, game_id)
    text = "\n".join(lines)

    assert "event: snapshot" in text
    assert "event: done" in text
    snapshot_line = next(
        line for line in lines if line.startswith("data: ") and "schema_version" in line
    )
    snapshot = json.loads(snapshot_line.removeprefix("data: "))
    assert snapshot["status"] == "ready"
    assert "correct_index" not in json.dumps(snapshot)
    assert "explanation" not in json.dumps(snapshot)


def test_unbekanntes_spiel_ist_404(test_app) -> None:
    response = test_app.client.get(f"/games/{uuid4()}/events")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "game_not_found"


def test_fingerprint_erkennt_neue_frage_unter_derselben_ordinalzahl() -> None:
    old = QuizQuestion.model_validate(question_payload(1))
    new = QuizQuestion.model_validate({**question_payload(1), "prompt": "Neu?"})

    assert _fingerprint(old, uuid4()) != _fingerprint(new, uuid4())
