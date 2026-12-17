"""Auswertung: Aggregation, Sortierung, Token und Verfall."""

from __future__ import annotations

import asyncio
from uuid import uuid4

from app.models import GameQuestion


def _answer(client, game_id, player_id, name, item, index):
    return client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(player_id),
            "player_name": name,
            "item_ref": item,
            "given": {"index": index},
        },
    )


def test_auswertung_aggregiert_pro_person_und_frage(test_app) -> None:
    game_id, token = test_app.create_game_row(count=2)
    anna, ben = uuid4(), uuid4()

    _answer(test_app.client, game_id, anna, "Anna", "q1", 2)
    _answer(test_app.client, game_id, anna, "Anna", "q2", 2)
    _answer(test_app.client, game_id, ben, "Ben", "q1", 0)

    response = test_app.client.get(f"/results/{token}")

    assert response.status_code == 200
    body = response.json()
    assert body["game"]["status"] == "ready"
    assert [p["player_name"] for p in body["players"]] == ["Anna", "Ben"]
    assert body["players"][0]["score"] == 2
    assert body["players"][1]["score"] == 0
    assert body["questions"][0]["answered"] == 2
    assert body["questions"][0]["correct"] == 1
    assert body["questions"][0]["correct_rate"] == 0.5
    assert "correct_index" in body["questions"][0]
    assert body["questions"][0]["format"] == "markdown"


def test_format_plain_wird_in_die_auswertung_uebernommen(test_app) -> None:
    game_id, token = test_app.create_game_row(count=1)

    async def mark_plain() -> None:
        async with test_app.factory() as session:
            row = await session.get(GameQuestion, (game_id, 1))
            assert row is not None
            row.payload = {**row.payload, "format": "plain"}
            await session.commit()

    asyncio.run(mark_plain())

    body = test_app.client.get(f"/results/{token}").json()

    assert body["questions"][0]["format"] == "plain"


def test_auswertung_zeigt_verteilung_und_einzelantworten(test_app) -> None:
    game_id, token = test_app.create_game_row(count=2)
    anna, ben, cem = uuid4(), uuid4(), uuid4()

    _answer(test_app.client, game_id, anna, "Anna", "q1", 2)
    _answer(test_app.client, game_id, ben, "Ben", "q1", 0)
    _answer(test_app.client, game_id, cem, "Cem", "q1", 2)

    body = test_app.client.get(f"/results/{token}").json()
    question = body["questions"][0]

    assert len(question["options"]) >= 3
    assert len(question["given_counts"]) == len(question["options"])
    assert sum(question["given_counts"]) == question["answered"] == 3
    assert question["given_counts"][0] == 1
    assert question["given_counts"][2] == 2

    anna_row = next(p for p in body["players"] if p["player_name"] == "Anna")
    # Nur die beantwortete Frage, in Reihenfolge der Ordinalzahl.
    assert [entry["ordinal"] for entry in anna_row["answers"]] == [1]
    assert anna_row["answers"][0]["given_index"] == 2


def test_unbeantwortete_frage_hat_keine_quote(test_app) -> None:
    game_id, token = test_app.create_game_row(count=2)

    body = test_app.client.get(f"/results/{token}").json()

    assert body["questions"][0]["correct_rate"] is None
    assert body["skills"][0]["correct_rate"] is None
    assert body["players"] == []


def test_unbekannter_token_ist_404(test_app) -> None:
    response = test_app.client.get("/results/gibt-es-nicht")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "game_not_found"


def test_abgelaufene_auswertung_ist_410(test_app) -> None:
    _, token = test_app.create_game_row(expires_days=-1)

    response = test_app.client.get(f"/results/{token}")

    assert response.status_code == 410
    assert response.json()["error"]["code"] == "game_expired"


def test_auswertung_mit_multi_select(test_app) -> None:
    from uuid import uuid4

    game_id, token = test_app.create_game_row(count=1, question_types=["multi_select"])
    anna, ben = uuid4(), uuid4()
    test_app.client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(anna),
            "player_name": "Anna",
            "item_ref": "q1",
            "given": {"indices": [0, 1, 3]},
        },
    )
    test_app.client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(ben),
            "player_name": "Ben",
            "item_ref": "q1",
            "given": {"indices": [0, 2]},
        },
    )

    response = test_app.client.get(f"/results/{token}")

    assert response.status_code == 200
    body = response.json()
    question = body["questions"][0]
    assert question["type"] == "multi_select"
    assert question["correct_index"] is None
    assert question["correct_indices"] == [0, 1, 3]
    assert question["answered"] == 2
    assert question["correct"] == 1
    assert question["given_counts"] == [2, 1, 1, 1]
    anna_entry = next(p for p in body["players"] if p["player_name"] == "Anna")
    assert anna_entry["answers"][0]["given_index"] is None
    assert anna_entry["answers"][0]["given_indices"] == [0, 1, 3]
    ben_entry = next(p for p in body["players"] if p["player_name"] == "Ben")
    assert ben_entry["score"] == 0


def test_auswertung_zeigt_zeitlimit(test_app) -> None:
    game_id, token = test_app.create_game_row(time_limit_seconds=60)

    body = test_app.client.get(f"/results/{token}").json()

    assert body["game"]["time_limit_seconds"] == 60


def test_auswertung_aggregiert_nach_skill(test_app) -> None:
    import asyncio

    from sqlalchemy import select

    from app.models import GameQuestion

    game_id, token = test_app.create_game_row(count=2)

    async def set_skills() -> None:
        async with test_app.factory() as session:
            rows = (
                await session.execute(
                    select(GameQuestion)
                    .where(GameQuestion.game_id == game_id)
                    .order_by(GameQuestion.ordinal)
                )
            ).scalars().all()
            rows[0].payload = {**rows[0].payload, "skill": "recall"}
            rows[1].payload = {**rows[1].payload, "skill": "apply"}
            await session.commit()

    asyncio.run(set_skills())
    player_id = uuid4()
    for item in ["q1", "q2"]:
        test_app.client.post(
            "/answers",
            json={
                "game_id": str(game_id),
                "player_id": str(player_id),
                "player_name": "Anna",
                "item_ref": item,
                "given": {"index": 2},
            },
        )

    body = test_app.client.get(f"/results/{token}").json()

    assert [q["skill"] for q in body["questions"]] == ["recall", "apply"]
    assert [s["skill"] for s in body["skills"]] == ["recall", "apply"]
    assert body["skills"][0]["correct_rate"] == 1.0
    assert body["skills"][0]["questions"] == 1
