"""Auswertung: Aggregation, Sortierung, Token und Verfall."""

from __future__ import annotations

from uuid import uuid4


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


def test_unbeantwortete_frage_hat_keine_quote(test_app) -> None:
    game_id, token = test_app.create_game_row(count=2)

    body = test_app.client.get(f"/results/{token}").json()

    assert body["questions"][0]["correct_rate"] is None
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
