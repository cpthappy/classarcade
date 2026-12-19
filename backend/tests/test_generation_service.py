"""GenerationService end-to-end gegen SQLite mit gefaktem Modellaufruf."""

from __future__ import annotations

import asyncio
import json
import uuid

import pytest
from sqlalchemy import select

from app.models import Game, GameQuestion
from app.services import generation
from app.services.generation import (
    GameContext,
    GenerationService,
    context_from_game,
    question_type_for,
)


def _valid_json(prompt: str, question_type: str = "single_choice") -> str:
    if question_type == "multi_select":
        return json.dumps(
            {
                "type": "multi_select",
                "prompt": prompt,
                "options": ["A", "B", "C", "D"],
                "correct_indices": [0, 2],
                "explanation": "Weil A und C.",
            }
        )
    return json.dumps(
        {
            "type": "single_choice",
            "prompt": prompt,
            "options": ["A", "B", "C", "D"],
            "correct_index": 1,
            "explanation": "Weil B.",
        }
    )


async def _wait_final(factory, game_id, timeout: float = 3.0) -> Game:
    deadline = asyncio.get_running_loop().time() + timeout
    while True:
        async with factory() as session:
            game = await session.get(Game, game_id)
        assert game is not None
        if game.status != "generating":
            return game
        if asyncio.get_running_loop().time() > deadline:
            raise AssertionError(f"Status blieb {game.status}")
        await asyncio.sleep(0.02)


def test_service_generiert_alle_fragen(test_app, monkeypatch: pytest.MonkeyPatch) -> None:
    game_id, _ = test_app.create_game_row(
        status="generating", count=3, with_questions=False
    )
    prompts: list[str] = []

    async def fake_call(settings, messages, ordinal):
        prompts.append(messages[1]["content"])
        return _valid_json(f"Frage {ordinal}?")

    monkeypatch.setattr(generation, "call_model", fake_call)
    service = GenerationService(test_app.factory, test_app.settings)

    async def run() -> Game:
        service.start(game_id)
        game = await _wait_final(test_app.factory, game_id)
        await service.shutdown()
        return game

    game = asyncio.run(run())

    assert game.status == "ready"

    async def ordinals() -> list[int]:
        async with test_app.factory() as session:
            rows = (
                await session.execute(
                    select(GameQuestion.ordinal).where(GameQuestion.game_id == game_id)
                )
            ).scalars().all()
        return sorted(rows)

    assert asyncio.run(ordinals()) == [1, 2, 3]
    # Fragen 2 und 3 bekommen Frage 1 als Referenz
    assert any("Frage 1?" in prompt for prompt in prompts if "Frage 2 von 3" in prompt)


def test_service_teilweise_bei_einer_kaputten_frage(test_app, monkeypatch) -> None:
    game_id, _ = test_app.create_game_row(
        status="generating", count=3, with_questions=False
    )

    async def fake_call(settings, messages, ordinal):
        if "Frage 2 von 3" in messages[1]["content"]:
            return "kein json"
        return _valid_json(f"Frage {ordinal}?")

    monkeypatch.setattr(generation, "call_model", fake_call)
    service = GenerationService(test_app.factory, test_app.settings)

    async def run() -> Game:
        service.start(game_id)
        game = await _wait_final(test_app.factory, game_id)
        await service.shutdown()
        return game

    game = asyncio.run(run())

    assert game.status == "partial"

    async def ordinals() -> list[int]:
        async with test_app.factory() as session:
            rows = (
                await session.execute(
                    select(GameQuestion.ordinal).where(GameQuestion.game_id == game_id)
                )
            ).scalars().all()
        return sorted(rows)

    assert asyncio.run(ordinals()) == [1, 3]


def test_service_failed_wenn_alle_fragen_kaputt_sind(test_app, monkeypatch) -> None:
    game_id, _ = test_app.create_game_row(
        status="generating", count=2, with_questions=False
    )

    async def fake_call(settings, messages, ordinal):
        return "kein json"

    monkeypatch.setattr(generation, "call_model", fake_call)
    service = GenerationService(test_app.factory, test_app.settings)

    async def run() -> Game:
        service.start(game_id)
        game = await _wait_final(test_app.factory, game_id)
        await service.shutdown()
        return game

    game = asyncio.run(run())

    assert game.status == "failed"


def test_service_bricht_bei_beendetem_spiel_ab(test_app, monkeypatch) -> None:
    game_id, _ = test_app.create_game_row(
        status="generating", count=2, with_questions=False, closed=True
    )
    calls: list[int] = []

    async def fake_call(settings, messages, ordinal):
        calls.append(ordinal)
        return _valid_json(f"Frage {ordinal}?")

    monkeypatch.setattr(generation, "call_model", fake_call)
    service = GenerationService(test_app.factory, test_app.settings)

    async def run() -> Game:
        service.start(game_id)
        await asyncio.sleep(0.05)
        await service.shutdown()
        async with test_app.factory() as session:
            game = await session.get(Game, game_id)
        assert game is not None
        return game

    game = asyncio.run(run())

    assert calls == []
    assert game.status == "generating"
    assert game.closed_at is not None

    async def ordinals() -> list[int]:
        async with test_app.factory() as session:
            rows = (
                await session.execute(
                    select(GameQuestion.ordinal).where(GameQuestion.game_id == game_id)
                )
            ).scalars().all()
        return list(rows)

    assert asyncio.run(ordinals()) == []


def test_service_schreibt_nicht_in_waehrend_generierung_beendetes_spiel(
    test_app, monkeypatch
) -> None:
    from datetime import UTC, datetime

    game_id, _ = test_app.create_game_row(
        status="generating", count=1, with_questions=False
    )

    closed = asyncio.Event()

    async def fake_call(settings, messages, ordinal):
        async with test_app.factory() as session:
            game = await session.get(Game, game_id)
            assert game is not None
            game.closed_at = datetime.now(UTC)
            await session.commit()
        closed.set()
        return _valid_json(f"Frage {ordinal}?")

    monkeypatch.setattr(generation, "call_model", fake_call)
    service = GenerationService(test_app.factory, test_app.settings)

    async def run() -> Game:
        service.start(game_id)
        # Feste Wartezeit war in CI zu knapp: erst beenden, wenn das Schliessen
        # tatsaechlich passiert ist, sonst beendet shutdown das Spiel als failed.
        await asyncio.wait_for(closed.wait(), timeout=5)
        await service.shutdown()
        async with test_app.factory() as session:
            game = await session.get(Game, game_id)
        assert game is not None
        return game

    game = asyncio.run(run())

    assert game.status == "generating"

    async def ordinals() -> list[int]:
        async with test_app.factory() as session:
            rows = (
                await session.execute(
                    select(GameQuestion.ordinal).where(GameQuestion.game_id == game_id)
                )
            ).scalars().all()
        return list(rows)

    assert asyncio.run(ordinals()) == []


def test_service_nutzt_fragetyp_der_position(test_app, monkeypatch) -> None:
    game_id, _ = test_app.create_game_row(
        status="generating",
        count=2,
        with_questions=False,
        question_types=["single_choice", "multi_select"],
    )

    async def fake_call(settings, messages, ordinal):
        prompt = messages[1]["content"]
        question_type = "multi_select" if "Fragetyp: multi_select" in prompt else "single_choice"
        return _valid_json(f"Frage {ordinal}?", question_type)

    monkeypatch.setattr(generation, "call_model", fake_call)
    service = GenerationService(test_app.factory, test_app.settings)

    async def run() -> Game:
        service.start(game_id)
        game = await _wait_final(test_app.factory, game_id)
        await service.shutdown()
        return game

    assert asyncio.run(run()).status == "ready"

    async def second_payload() -> dict:
        async with test_app.factory() as session:
            row = await session.get(GameQuestion, (game_id, 2))
            assert row is not None
            return row.payload

    payload = asyncio.run(second_payload())
    assert payload["type"] == "multi_select"
    assert payload["correct_indices"] == [0, 2]


def test_regenerate_ersetzt_die_frage(test_app, monkeypatch) -> None:
    game_id, _ = test_app.create_game_row(count=2)
    original = asyncio.run(_payload(test_app.factory, game_id, 1))

    async def fake_call(settings, messages, ordinal):
        return _valid_json("Neu erzeugte Frage?")

    monkeypatch.setattr(generation, "call_model", fake_call)
    service = GenerationService(test_app.factory, test_app.settings)

    async def run() -> None:
        async with test_app.factory() as session:
            game = await session.get(Game, game_id)
            assert game is not None
            game.status = "generating"
            await session.commit()
        assert service.regenerate(game_id, 1) is True
        await _wait_final(test_app.factory, game_id)
        await service.shutdown()

    asyncio.run(run())

    updated = asyncio.run(_payload(test_app.factory, game_id, 1))
    assert updated["prompt"] == "Neu erzeugte Frage?"
    assert updated["prompt"] != original["prompt"]


async def _payload(factory, game_id, ordinal) -> dict:
    async with factory() as session:
        row = await session.get(GameQuestion, (game_id, ordinal))
        assert row is not None
        return row.payload


def test_regenerate_verweigert_waehrend_laufender_generierung(test_app, monkeypatch) -> None:
    game_id, _ = test_app.create_game_row(count=1)
    release = asyncio.Event()

    async def fake_call(settings, messages, ordinal):
        await release.wait()
        return _valid_json("Langsame Frage?")

    monkeypatch.setattr(generation, "call_model", fake_call)
    service = GenerationService(test_app.factory, test_app.settings)

    async def run() -> tuple[bool, bool]:
        first = service.regenerate(game_id, 1)
        second = service.regenerate(game_id, 1)
        release.set()
        await asyncio.sleep(0.05)
        await service.shutdown()
        return first, second

    first, second = asyncio.run(run())

    assert first is True
    assert second is False


def test_modellaufrufe_sind_begrenzt(test_app, monkeypatch: pytest.MonkeyPatch) -> None:
    game_id, _ = test_app.create_game_row(
        status="generating", count=3, with_questions=False
    )
    active = 0
    peak = 0

    async def fake_call(settings, messages, ordinal):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.02)
        active -= 1
        return _valid_json(f"Frage {ordinal}?")

    monkeypatch.setattr(generation, "call_model", fake_call)
    settings = test_app.settings.model_copy(update={"model_max_concurrency": 1})
    service = GenerationService(test_app.factory, settings)

    async def run() -> Game:
        service.start(game_id)
        game = await _wait_final(test_app.factory, game_id)
        await service.shutdown()
        return game

    assert asyncio.run(run()).status == "ready"
    assert peak == 1


def test_context_und_fragetyp_helfer() -> None:
    context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=4,
        question_types=("single_choice", "multi_select"),
    )

    assert question_type_for(context, 1) == "single_choice"
    assert question_type_for(context, 2) == "multi_select"
    assert question_type_for(context, 3) == "single_choice"
    assert context_from_game(_fake_game()).difficulty == "hard"


def _fake_game() -> Game:
    from datetime import UTC, datetime, timedelta

    now = datetime.now(UTC)
    return Game(
        id=uuid.uuid4(),
        result_token="token",
        status="generating",
        type="quiz_race",
        title="Photosynthese",
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        ui_language="de",
        question_count=4,
        difficulty="hard",
        question_types=["single_choice", "multi_select"],
        source_text=None,
        created_at=now,
        expires_at=now + timedelta(days=7),
    )
