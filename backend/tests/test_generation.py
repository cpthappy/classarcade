"""Generierung: Prompt, Schema und der eine Retry."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.config import Settings
from app.models import Game
from app.services.generation import GenerationError, GenerationService, build_prompt
from schemas.game import GeneratedQuestion


def _game() -> Game:
    now = datetime.now(UTC)
    return Game(
        id=uuid4(),
        result_token="token",
        status="generating",
        type="quiz_race",
        title="Photosynthese",
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        ui_language="de",
        question_count=5,
        created_at=now,
        expires_at=now,
    )


def _valid_json(ordinal: int) -> str:
    return json.dumps(
        {
            "prompt": f"Frage {ordinal}?",
            "options": ["A", "B", "C", "D"],
            "correct_index": 1,
            "explanation": "Weil B.",
            "time_limit_seconds": 20,
        }
    )


def test_prompt_enthaelt_thema_sprache_und_bezug() -> None:
    prompt = build_prompt(_game(), 3, reference_prompt="Frage 1?")

    assert "Photosynthese" in prompt
    assert "Klasse 7" in prompt
    assert "de" in prompt
    assert "Frage 3 von 5" in prompt
    assert "Frage 1?" in prompt


def test_generierungsschema_hat_kein_ordinal() -> None:
    schema = GeneratedQuestion.model_json_schema()

    assert "ordinal" not in schema["properties"]
    assert "ordinal" not in schema["required"]


def test_retry_mit_fehlerfeedback() -> None:
    service = GenerationService(None, Settings(fireworks_api_key="test"))
    responses = iter(["kein json", _valid_json(2)])
    calls: list[list[dict]] = []

    async def fake_call(messages, ordinal):
        calls.append(messages)
        return next(responses)

    service._call_model = fake_call  # type: ignore[method-assign]

    import asyncio

    question = asyncio.run(service._request_question("prompt", 2))

    assert question.ordinal == 2
    assert question.is_correct(1)
    assert len(calls) == 2
    assert "ungültig" in calls[1][-1]["content"]


def test_zwei_ungueltige_antworten_werfen_fehler() -> None:
    service = GenerationService(None, Settings(fireworks_api_key="test"))

    async def fake_call(messages, ordinal):
        return "immer noch kein json"

    service._call_model = fake_call  # type: ignore[method-assign]

    import asyncio

    with pytest.raises(GenerationError):
        asyncio.run(service._request_question("prompt", 1))
