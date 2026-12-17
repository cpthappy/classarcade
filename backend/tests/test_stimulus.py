"""Gemeinsamer Stimulus: Passagen, Prompt, API und Auswertung (#63)."""

from __future__ import annotations

import asyncio
import json
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import select

from app.models import Game, GameQuestion
from app.services import generation
from app.services.generation import GameContext, GenerationService, build_prompt
from schemas.game import QuizRaceGame


def _game_payload(passage_id: str | None = "p1") -> dict:
    return {
        "schema_version": 1,
        "game_id": str(uuid4()),
        "type": "quiz_race",
        "title": "Photosynthese",
        "content_language": "de",
        "ui_language": "de",
        "grade_level": "Klasse 7",
        "passages": [
            {
                "id": "p1",
                "title": "Lesetext",
                "text": "Pflanzen brauchen Licht und Wasser für die Photosynthese.",
                "format": "plain",
            }
        ],
        "questions": [
            {
                "ordinal": 1,
                "type": "single_choice",
                "passage_id": passage_id,
                "prompt": "Was brauchen Pflanzen laut Text?",
                "options": ["Licht", "Sand", "Stein", "Eisen"],
                "correct_index": 0,
                "explanation": "Im Text steht Licht und Wasser.",
            }
        ],
    }


def test_stimulus_schema_und_public() -> None:
    game = QuizRaceGame.model_validate(_game_payload())
    public = game.to_public()
    assert public.passages[0].id == "p1"
    assert public.passages[0].text.startswith("Pflanzen brauchen")
    assert public.questions[0].passage_id == "p1"
    dumped = public.model_dump(mode="json")
    assert "correct_index" not in dumped["questions"][0]
    assert "explanation" not in dumped["questions"][0]

    with pytest.raises(ValidationError):
        QuizRaceGame.model_validate(_game_payload(passage_id="p9"))

    duplicate = _game_payload()
    duplicate["passages"].append(dict(duplicate["passages"][0]))
    with pytest.raises(ValidationError):
        QuizRaceGame.model_validate(duplicate)


def test_prompt_enthaelt_gemeinsame_passage() -> None:
    context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=3,
        stimulus=True,
        passage_text="Pflanzen brauchen Licht und Wasser.",
        passage_id="p1",
    )

    prompt = build_prompt(context, 2)

    assert "Gemeinsame Passage" in prompt
    assert "Pflanzen brauchen Licht und Wasser." in prompt
    assert 'passage_id="p1"' in prompt


def test_upload_mit_stimulus_erzeugt_passage_aus_quelle(test_app) -> None:
    response = test_app.client.post(
        "/games/upload",
        files={
            "file": (
                "notizen.txt",
                b"Photosynthese braucht Licht und Wasser und produziert Sauerstoff.",
                "text/plain",
            )
        },
        data={
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": "2",
            "content_language": "de",
            "ui_language": "de",
            "stimulus": "true",
        },
    )

    assert response.status_code == 201
    assert response.json()["stimulus"] is True
    snapshot = test_app.wait_status(response.json()["game_id"])
    assert snapshot["stimulus"] is True
    passages = snapshot["game"]["passages"]
    assert len(passages) == 1
    assert passages[0]["id"] == "p1"
    assert "Photosynthese braucht Licht" in passages[0]["text"]
    assert [q["passage_id"] for q in snapshot["game"]["questions"]] == ["p1", "p1"]

    token = response.json()["result_token"]
    full = test_app.client.get(
        f"/games/{response.json()['game_id']}",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert full["stimulus"] is True
    assert full["game"]["passages"][0]["id"] == "p1"


def test_generation_service_erzeugt_passage_und_frage_gemeinsam(
    test_app, monkeypatch: pytest.MonkeyPatch
) -> None:
    game_id, _ = test_app.create_game_row(
        status="generating",
        count=2,
        with_questions=False,
        stimulus=True,
        passages=[],
    )
    prompts: list[str] = []
    stimulus_calls = 0

    async def fake_call(settings, messages, ordinal, **kwargs):
        nonlocal stimulus_calls
        prompts.append(messages[1]["content"])
        if kwargs.get("schema_name") == "stimulus_question":
            stimulus_calls += 1
            return json.dumps(
                {
                    "passage": {
                        "title": "Photosynthese",
                        "text": (
                            "Pflanzen nutzen Licht und Wasser, um Glucose "
                            "herzustellen und Sauerstoff abzugeben."
                        ),
                        "format": "plain",
                    },
                    "question": {
                        "type": "single_choice",
                        "prompt": "Was nutzen Pflanzen laut Passage?",
                        "options": ["Licht", "Sand", "Stein", "Eisen"],
                        "correct_index": 0,
                        "explanation": "In der Passage steht Licht.",
                        "time_limit_seconds": 20,
                    },
                }
            )
        return json.dumps(
            {
                "type": "single_choice",
                "prompt": f"Frage {ordinal} zur Passage?",
                "options": ["A", "B", "C", "D"],
                "correct_index": 1,
                "explanation": "Weil B.",
                "time_limit_seconds": 20,
            }
        )

    monkeypatch.setattr(generation, "call_model", fake_call)
    service = GenerationService(test_app.factory, test_app.settings)

    async def run() -> Game:
        service.start(game_id)
        deadline = asyncio.get_running_loop().time() + 3
        while True:
            async with test_app.factory() as session:
                game = await session.get(Game, game_id)
            assert game is not None
            if game.status != "generating":
                await service.shutdown()
                return game
            if asyncio.get_running_loop().time() > deadline:
                raise AssertionError(f"Status blieb {game.status}")
            await asyncio.sleep(0.02)

    game = asyncio.run(run())

    assert game.status == "ready"
    assert stimulus_calls == 1
    assert game.passages and game.passages[0]["id"] == "p1"
    assert any("Gemeinsame Passage" in prompt for prompt in prompts)

    async def payloads() -> list[dict]:
        async with test_app.factory() as session:
            rows = (
                await session.execute(
                    select(GameQuestion)
                    .where(GameQuestion.game_id == game_id)
                    .order_by(GameQuestion.ordinal)
                )
            ).scalars().all()
        return [row.payload for row in rows]

    stored = asyncio.run(payloads())
    assert [item["passage_id"] for item in stored] == ["p1", "p1"]


def test_prompt_mit_quellpassage_ohne_materialblock() -> None:
    context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=2,
        source_text="Sehr langes Quellmaterial außerhalb der Passage.",
        stimulus=True,
        passage_text="Pflanzen brauchen Licht und Wasser.",
        passage_id="p1",
    )
    prompt = build_prompt(context, 2)
    assert "Gemeinsame Passage" in prompt
    assert "Grundlage ist ausschließlich dieses Material" not in prompt


def test_langes_topic_bei_stimulus_upload(test_app) -> None:
    topic = "T" * 180
    response = test_app.client.post(
        "/games/upload",
        files={
            "file": (
                "notizen.txt",
                b"Photosynthese braucht Licht und Wasser und produziert Sauerstoff.",
                "text/plain",
            )
        },
        data={
            "topic": topic,
            "grade_level": "Klasse 7",
            "question_count": "1",
            "content_language": "de",
            "ui_language": "de",
            "stimulus": "true",
        },
    )

    assert response.status_code == 201
    snapshot = test_app.wait_status(response.json()["game_id"])
    assert len(snapshot["game"]["passages"][0]["title"]) == 120


def test_gescheiterter_stimulus_wird_durch_regenerate_geheilt(
    test_app, monkeypatch: pytest.MonkeyPatch
) -> None:
    game_id, _ = test_app.create_game_row(
        status="generating",
        count=1,
        with_questions=False,
        stimulus=True,
        passages=[],
    )
    calls = 0

    async def fake_call(settings, messages, ordinal, **kwargs):
        nonlocal calls
        calls += 1
        if calls <= 2:
            return "kein json"
        return json.dumps(
            {
                "passage": {
                    "title": "Photosynthese",
                    "text": "Pflanzen nutzen Licht und Wasser für Glucose und Sauerstoff.",
                    "format": "plain",
                },
                "question": {
                    "type": "single_choice",
                    "prompt": "Was nutzen Pflanzen?",
                    "options": ["Licht", "Sand", "Stein", "Eisen"],
                    "correct_index": 0,
                    "explanation": "Licht steht in der Passage.",
                    "time_limit_seconds": 20,
                },
            }
        )

    monkeypatch.setattr(generation, "call_model", fake_call)
    service = GenerationService(test_app.factory, test_app.settings)

    async def wait_status(expected: str) -> Game:
        deadline = asyncio.get_running_loop().time() + 3
        while True:
            async with test_app.factory() as session:
                game = await session.get(Game, game_id)
            assert game is not None
            if game.status == expected:
                return game
            if asyncio.get_running_loop().time() > deadline:
                raise AssertionError(f"Status blieb {game.status}")
            await asyncio.sleep(0.02)

    async def run() -> Game:
        service.start(game_id)
        failed = await wait_status("failed")
        assert not failed.passages
        assert service.regenerate(game_id, 1) is True
        ready = await wait_status("ready")
        await service.shutdown()
        return ready

    game = asyncio.run(run())
    assert game.passages and game.passages[0]["id"] == "p1"

    async def payload() -> dict:
        async with test_app.factory() as session:
            row = await session.get(GameQuestion, (game_id, 1))
        assert row is not None
        return row.payload

    assert asyncio.run(payload())["passage_id"] == "p1"


def test_results_aggregieren_passage(test_app) -> None:
    game_id, token = test_app.create_game_row(count=2, stimulus=True)
    player = uuid4()
    for item in ("q1", "q2"):
        response = test_app.client.post(
            "/answers",
            json={
                "game_id": str(game_id),
                "player_id": str(player),
                "player_name": "Anna",
                "item_ref": item,
                "given": {"index": 2},
            },
        )
        assert response.status_code == 200

    body = test_app.client.get(f"/results/{token}").json()

    assert body["game"]["stimulus"] is True
    assert body["questions"][0]["passage_id"] == "p1"
    assert body["passages"] == [
        {
            "id": "p1",
            "title": "Photosynthese",
            "questions": 2,
            "answered": 2,
            "correct": 2,
            "correct_rate": 1.0,
        }
    ]
