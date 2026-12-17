"""Feedback-Modus (#41): Feld durch den Vertrag und Prompt, Default immediate."""

from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.services.generation import GameContext, build_prompt
from schemas.game import PublicQuizRaceGame, QuizRaceGame


def _create(client, **overrides):
    payload = {
        "topic": "Photosynthese",
        "grade_level": "Klasse 7",
        "question_count": 2,
        "content_language": "de",
        "ui_language": "de",
    }
    payload.update(overrides)
    return client.post("/games", json=payload)


def test_feedback_schema_default_und_public() -> None:
    data = {
        "schema_version": 1,
        "game_id": str(uuid4()),
        "type": "quiz_race",
        "title": "Photosynthese",
        "content_language": "de",
        "ui_language": "de",
        "grade_level": "Klasse 7",
        "questions": [
            {
                "ordinal": 1,
                "prompt": "Frage?",
                "options": ["A", "B"],
                "correct_index": 0,
                "explanation": "Weil A.",
            }
        ],
    }
    game = QuizRaceGame.model_validate(data)
    assert game.feedback == "immediate"
    assert game.to_public().feedback == "immediate"

    end = QuizRaceGame.model_validate({**data, "feedback": "end"})
    public = end.to_public()
    assert isinstance(public, PublicQuizRaceGame)
    assert public.feedback == "end"

    from schemas.game import MatchPairsGame

    pairs = MatchPairsGame.model_validate(
        {
            "schema_version": 1,
            "game_id": str(uuid4()),
            "type": "match_pairs",
            "title": "Paare",
            "content_language": "de",
            "ui_language": "de",
            "grade_level": "Klasse 7",
            "feedback": "end",
            "pairs": [
                {"id": "p1", "left": "A", "right": "B"},
                {"id": "p2", "left": "C", "right": "D"},
                {"id": "p3", "left": "E", "right": "F"},
            ],
        }
    )
    assert pairs.to_public().feedback == "end"

    with pytest.raises(ValidationError):
        QuizRaceGame.model_validate({**data, "feedback": "später"})


def test_feedback_api_durchreichen_und_default(test_app) -> None:
    default = _create(test_app.client)
    assert default.status_code == 201
    assert default.json()["feedback"] == "immediate"
    default_id = default.json()["game_id"]
    snapshot = test_app.wait_status(default_id)
    assert snapshot["feedback"] == "immediate"
    assert snapshot["game"]["feedback"] == "immediate"

    end = _create(test_app.client, feedback="end")
    assert end.status_code == 201
    assert end.json()["feedback"] == "end"
    game_id = end.json()["game_id"]
    snapshot = test_app.wait_status(game_id)
    assert snapshot["feedback"] == "end"
    assert snapshot["game"]["feedback"] == "end"
    token = end.json()["result_token"]
    full = test_app.client.get(
        f"/games/{game_id}", headers={"Authorization": f"Bearer {token}"}
    ).json()
    assert full["feedback"] == "end"
    assert full["game"]["feedback"] == "end"
    results = test_app.client.get(f"/results/{token}").json()
    assert results["game"]["feedback"] == "end"

    invalid = _create(test_app.client, feedback="später")
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "validation_error"


def test_feedback_upload_formular(test_app) -> None:
    response = test_app.client.post(
        "/games/upload",
        files={"file": ("notizen.txt", b"Photosynthese braucht Licht.", "text/plain")},
        data={
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": "1",
            "content_language": "de",
            "ui_language": "de",
            "feedback": "end",
        },
    )
    assert response.status_code == 201
    assert response.json()["feedback"] == "end"

    invalid = test_app.client.post(
        "/games/upload",
        files={"file": ("notizen.txt", b"Photosynthese braucht Licht.", "text/plain")},
        data={
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": "1",
            "content_language": "de",
            "ui_language": "de",
            "feedback": "später",
        },
    )
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "validation_error"


def test_feedback_prompt_block() -> None:
    context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=2,
        feedback="end",
    )
    prompt = build_prompt(context, 1)
    assert "Kontext: Probeklausur" in prompt
    assert "Rückmeldung erst nach der Abgabe" in prompt
    assert "Zeitlimit: Setze time_limit_seconds" not in prompt

    immediate = build_prompt(
        GameContext(
            topic="Photosynthese",
            grade_level="Klasse 7",
            content_language="de",
            question_count=2,
        ),
        1,
    )
    assert "Kontext: Probeklausur" not in immediate
    assert "Zeitlimit: Setze time_limit_seconds" in immediate

    compact_end = build_prompt(
        GameContext(
            topic="Photosynthese",
            grade_level="Klasse 7",
            content_language="de",
            question_count=2,
            compact=True,
            feedback="end",
        ),
        1,
    )
    assert "Kontext: Probeklausur" in compact_end
    assert "time_limit_seconds 10–15" not in compact_end
    assert "2 bis 3 Sätzen" not in compact_end
