"""Generierung: Prompt, Schema und der eine Retry."""

from __future__ import annotations

import asyncio
import json

import pytest

from app.config import Settings
from app.services import generation
from app.services.generation import (
    GameContext,
    GenerationError,
    build_prompt,
    generate_question,
)
from schemas.game import GeneratedQuestion

CONTEXT = GameContext(
    topic="Photosynthese",
    grade_level="Klasse 7",
    content_language="de",
    question_count=5,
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
    prompt = build_prompt(CONTEXT, 3, reference_prompt="Frage 1?")

    assert "Photosynthese" in prompt
    assert "Klasse 7" in prompt
    assert "de" in prompt
    assert "Frage 3 von 5" in prompt
    assert "Frage 1?" in prompt


def test_generierungsschema_hat_kein_ordinal() -> None:
    schema = GeneratedQuestion.model_json_schema()

    assert "ordinal" not in schema["properties"]
    assert "ordinal" not in schema["required"]


def test_retry_mit_fehlerfeedback(monkeypatch: pytest.MonkeyPatch) -> None:
    responses = iter(["kein json", _valid_json(2)])
    calls: list[list[dict]] = []

    async def fake_call(settings, messages, ordinal):
        calls.append(messages)
        return next(responses)

    monkeypatch.setattr(generation, "call_model", fake_call)

    question, attempts = asyncio.run(
        generate_question(Settings(fireworks_api_key="test"), CONTEXT, 2)
    )

    assert question.ordinal == 2
    assert question.is_correct(1)
    assert attempts == 2
    assert len(calls) == 2
    assert "ungültig" in calls[1][-1]["content"]


def test_zwei_ungueltige_antworten_werfen_fehler(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_call(settings, messages, ordinal):
        return "immer noch kein json"

    monkeypatch.setattr(generation, "call_model", fake_call)

    with pytest.raises(GenerationError):
        asyncio.run(generate_question(Settings(fireworks_api_key="test"), CONTEXT, 1))
