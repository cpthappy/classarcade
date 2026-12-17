"""Zuordnungsspiel match_pairs: Schema, Generierung, Bewertung, Auswertung (#82)."""

from __future__ import annotations

import asyncio
import json
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from app.config import Settings, get_settings
from app.deps import get_daily_answers_budget
from app.models import Answer, Game
from app.ratelimit import DailyBudget
from app.routers.answers import _locked_answer
from app.services import generation
from app.services.generation import GameContext, GenerationService
from schemas.game import (
    GeneratedMatchPairs,
    MatchPair,
    MatchPairsGame,
    match_pairs_public_rights,
)


def _pairs() -> list[dict]:
    return [
        {"id": "p1", "left": "Chloroplast", "right": "Ort der Photosynthese"},
        {"id": "p2", "left": "Stomata", "right": "Aufnahme von CO2"},
        {"id": "p3", "left": "Glucose", "right": "Produkt der Photosynthese"},
    ]


def _game(game_id: UUID) -> MatchPairsGame:
    return MatchPairsGame.model_validate(
        {
            "schema_version": 1,
            "game_id": str(game_id),
            "type": "match_pairs",
            "title": "Photosynthese",
            "content_language": "de",
            "ui_language": "de",
            "grade_level": "Klasse 7",
            "pairs": _pairs(),
            "extra_right": ["Zellkern"],
            "time_limit_seconds": 120,
        }
    )


def _correct_right(game_id: UUID, pair_index: int) -> str:
    pairs = [MatchPair.model_validate(pair) for pair in _pairs()]
    rights = match_pairs_public_rights(game_id, pairs, ["Zellkern"])
    return next(public_id for public_id, _text, index in rights if index == pair_index)


def test_match_pairs_schema_und_public_ohne_leak() -> None:
    game_id = uuid4()
    game = _game(game_id)
    public = game.to_public()
    assert public.type == "match_pairs"
    assert [left.id for left in public.left] == ["p1", "p2", "p3"]
    assert [right.id for right in public.right] == ["r1", "r2", "r3", "r4"]
    assert sorted(right.text for right in public.right) == sorted(
        [pair["right"] for pair in _pairs()] + ["Zellkern"]
    )
    dumped = public.model_dump(mode="json")
    assert "correct" not in json.dumps(dumped)

    with pytest.raises(ValidationError):
        GeneratedMatchPairs.model_validate(
            {"pairs": [{"id": "p2", "left": "A", "right": "B"}] * 3}
        )
    with pytest.raises(ValidationError):
        MatchPairsGame.model_validate(
            {**game.model_dump(mode="json"), "extra_right": ["Ort der Photosynthese"]}
        )


def test_match_pairs_generation_service(test_app, monkeypatch: pytest.MonkeyPatch) -> None:
    game_id, _ = test_app.create_game_row(
        status="generating",
        game_type="match_pairs",
        count=3,
        with_questions=False,
        pairs=[],
        extra_right=[],
    )
    prompts: list[str] = []

    async def fake_call(settings, messages, ordinal, **kwargs):
        prompts.append(messages[1]["content"])
        assert kwargs.get("schema_name") == "match_pairs"
        return json.dumps({"pairs": _pairs(), "extra_right": ["Zellkern"]})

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
    assert len(game.pairs or []) == 3
    assert game.extra_right == ["Zellkern"]
    assert "Zuordnungsspiel" in prompts[0]


def test_match_pairs_api_flow_und_auswertung(test_app) -> None:
    response = test_app.client.post(
        "/games",
        json={
            "type": "match_pairs",
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": 3,
            "content_language": "de",
            "ui_language": "de",
        },
    )

    assert response.status_code == 201
    assert response.json()["type"] == "match_pairs"
    game_id = response.json()["game_id"]
    snapshot = test_app.wait_status(game_id)
    game = snapshot["game"]
    assert game["type"] == "match_pairs"
    assert len(game["left"]) == 3
    assert len(game["right"]) == 4
    assert snapshot["time_limit_seconds"] == 20

    uid = UUID(game_id)
    player = uuid4()

    def answer(item: str, right_id: str, player_id=None):
        return test_app.client.post(
            "/answers",
            json={
                "game_id": game_id,
                "player_id": str(player_id or player),
                "player_name": "Anna",
                "item_ref": item,
                "given": {"right_id": right_id},
            },
        )

    correct_p1 = _correct_right(uid, 0)
    correct_p2 = _correct_right(uid, 1)
    wrong_p2 = next(
        right["id"] for right in game["right"] if right["id"] != correct_p2
    )
    wrong_p1 = next(
        right["id"] for right in game["right"] if right["id"] != correct_p1
    )

    first = answer("p1", correct_p1)
    assert first.status_code == 200
    assert first.json()["correct"] is True
    assert first.json()["points"] == 1
    assert first.json()["correct_right_id"] == correct_p1
    assert first.json()["total_score"] == 1

    wrong = answer("p2", wrong_p2)
    assert wrong.status_code == 200
    assert wrong.json()["correct"] is False
    assert wrong.json()["points"] == 0
    assert wrong.json()["correct_right_id"] is None

    retry = answer("p2", correct_p2)
    assert retry.status_code == 200
    assert retry.json()["correct"] is True
    assert retry.json()["total_score"] == 2

    assert answer("p2", correct_p2).json() == retry.json()
    assert answer("p1", wrong_p1).status_code == 409
    assert answer("p9", correct_p1).status_code == 404
    assert answer("p1", "r99").status_code == 422
    assert test_app.client.post(
        "/answers",
        json={
            "game_id": game_id,
            "player_id": str(player),
            "player_name": "Anna",
            "item_ref": "p1",
            "given": {"index": 0},
        },
    ).status_code == 422

    token = response.json()["result_token"]
    body = test_app.client.get(f"/results/{token}").json()
    assert body["game"]["type"] == "match_pairs"
    assert body["questions"] == []
    assert len(body["pairs"]) == 3
    p1, p2, p3 = body["pairs"]
    assert p1["id"] == "p1"
    assert p1["answered"] == 1
    assert p1["correct"] == 1
    assert p1["attempts"] == 1
    assert p2["answered"] == 1
    assert p2["correct"] == 1
    assert p2["attempts"] == 2
    assert p3["answered"] == 0
    assert len(p1["rights"]) == 4
    player_row = body["players"][0]
    assert player_row["score"] == 2
    answers = {entry["pair_id"]: entry for entry in player_row["answers"]}
    assert answers["p2"]["attempts"] == 2
    assert answers["p2"]["given_right_id"] == correct_p2


def test_match_pairs_braucht_drei_bis_sechs_paare(test_app) -> None:
    response = test_app.client.post(
        "/games",
        json={
            "type": "match_pairs",
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": 2,
            "content_language": "de",
            "ui_language": "de",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_match_pairs_regenerate_und_validierung(test_app) -> None:
    game_id, token = test_app.create_game_row(count=3, game_type="match_pairs")
    response = test_app.client.post(
        f"/games/{game_id}/questions/1/regenerate",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "question_not_found"

    stimulus = test_app.client.post(
        "/games",
        json={
            "type": "match_pairs",
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": 3,
            "content_language": "de",
            "ui_language": "de",
            "stimulus": True,
        },
    )
    assert stimulus.status_code == 422
    assert stimulus.json()["error"]["code"] == "validation_error"


def test_match_pairs_retry_hat_tagesbudget(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=3, game_type="match_pairs")
    tiny = Settings(
        database_url=test_app.settings.database_url,
        fireworks_api_key="test",
        rate_limit_answers_per_hour=10_000,
        budget_answers_per_day=1,
    )
    budget = DailyBudget()
    test_app.client.app.dependency_overrides[get_settings] = lambda: tiny
    test_app.client.app.dependency_overrides[get_daily_answers_budget] = lambda: budget
    player = uuid4()

    def answer(right_id: str):
        return test_app.client.post(
            "/answers",
            json={
                "game_id": str(game_id),
                "player_id": str(player),
                "player_name": "Anna",
                "item_ref": "p1",
                "given": {"right_id": right_id},
            },
        )

    correct = _correct_right(game_id, 0)
    pairs = [MatchPair.model_validate(pair) for pair in _pairs()]
    rights = match_pairs_public_rights(game_id, pairs, ["Zellkern"])
    wrong_ids = [public_id for public_id, _text, _index in rights if public_id != correct]

    first = answer(wrong_ids[0])
    assert first.status_code == 200
    assert first.json()["correct"] is False
    # Gleiche Zuordnung nochmal ist idempotent und kostet kein Budget.
    assert answer(wrong_ids[0]).status_code == 200
    blocked = answer(wrong_ids[1])
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"
    assert "Tagesbudget" in blocked.json()["error"]["message"]


def test_locked_answer_liest_aktuelle_werte_nach_dem_lock(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=3, game_type="match_pairs")
    player_id = uuid4()
    answer_id = uuid4()

    async def run() -> None:
        async with test_app.factory() as reader:
            reader.add(
                Answer(
                    id=answer_id,
                    game_id=game_id,
                    player_id=player_id,
                    player_name="Anna",
                    item_ref="p1",
                    given={"right_id": "r1"},
                    correct=False,
                    points=0,
                    attempts=1,
                )
            )
            await reader.commit()
            cached = await reader.get(Answer, answer_id)
            assert cached is not None
            assert cached.points == 0

            async with test_app.factory() as writer:
                row = await writer.get(Answer, answer_id)
                assert row is not None
                row.given = {"right_id": "r2"}
                row.correct = True
                row.points = 1
                row.attempts = 2
                await writer.commit()

            # Die Identity Map hält noch die alten Werte.
            assert cached.points == 0
            locked = await _locked_answer(reader, game_id, player_id, "p1")
            assert locked is cached
            assert locked.given == {"right_id": "r2"}
            assert locked.correct is True
            assert locked.points == 1
            assert locked.attempts == 2
            await reader.rollback()

    asyncio.run(run())


def test_match_pairs_generating_ist_409_und_langer_item_ref_422(test_app) -> None:
    game_id, _ = test_app.create_game_row(
        status="generating",
        game_type="match_pairs",
        count=3,
        with_questions=False,
        pairs=[],
        extra_right=[],
    )
    answer = test_app.client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(uuid4()),
            "player_name": "Anna",
            "item_ref": "p1",
            "given": {"right_id": "r1"},
        },
    )
    assert answer.status_code == 409
    assert answer.json()["error"]["code"] == "game_not_ready"

    ready_id, _ = test_app.create_game_row(count=3, game_type="match_pairs")
    long_ref = test_app.client.post(
        "/answers",
        json={
            "game_id": str(ready_id),
            "player_id": str(uuid4()),
            "player_name": "Anna",
            "item_ref": "p" + "1" * 40,
            "given": {"right_id": "r1"},
        },
    )
    assert long_ref.status_code == 422


def test_match_pairs_generation_failed(test_app, monkeypatch: pytest.MonkeyPatch) -> None:
    game_id, _ = test_app.create_game_row(
        status="generating",
        game_type="match_pairs",
        count=3,
        with_questions=False,
        pairs=[],
        extra_right=[],
    )

    async def fake_call(settings, messages, ordinal, **kwargs):
        return "kein json"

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
    assert game.status == "failed"
    assert not game.pairs


def test_prompt_fuer_match_pairs() -> None:
    context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=3,
        game_type="match_pairs",
    )
    prompt = generation.build_match_pairs_prompt(context)
    assert "Zuordnungsspiel" in prompt
    assert "p1" in prompt
    assert "extra_right" in prompt
