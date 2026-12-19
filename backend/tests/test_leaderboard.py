"""Rangliste am Spielende (#110): Freigabe, Sortierung, Gleichstand, Fehlerfälle."""

from __future__ import annotations

from uuid import uuid4

from schemas.game import MatchPair, match_pairs_public_rights


def _answer(client, game_id, player_id, *, item="q1", index=2, name="Anna"):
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


def _board(client, game_id, player_id=None):
    params = {"player_id": str(player_id)} if player_id else None
    return client.get(f"/games/{game_id}/leaderboard", params=params)


def test_quiz_rangliste_erst_frei_wenn_anfragende_person_fertig(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)
    anna, ben = uuid4(), uuid4()

    assert _board(test_app.client, game_id).status_code == 409
    assert _board(test_app.client, game_id, anna).status_code == 409

    _answer(test_app.client, game_id, anna, item="q1", index=2, name="Anna")
    _answer(test_app.client, game_id, anna, item="q2", index=2, name="Anna")
    _answer(test_app.client, game_id, ben, item="q1", index=2, name="Ben")

    # Anna ist fertig und sieht die Klasse, Ben noch nicht.
    anna_view = _board(test_app.client, game_id, anna)
    assert anna_view.status_code == 200
    assert _board(test_app.client, game_id, ben).status_code == 409

    body = anna_view.json()
    assert body["game_id"] == str(game_id)
    assert body["closed_at"] is None
    assert [(row["rank"], row["player_name"], row["score"]) for row in body["players"]] == [
        (1, "Anna", 2),
        (2, "Ben", 1),
    ]
    assert body["players"][0]["answered"] == 2
    assert body["players"][1]["answered"] == 1


def test_rangliste_gleichstand_und_sortierung(test_app) -> None:
    game_id, token = test_app.create_game_row(count=1)
    anna, ben, cara = uuid4(), uuid4(), uuid4()
    _answer(test_app.client, game_id, anna, index=2, name="Anna")
    _answer(test_app.client, game_id, ben, index=2, name="Ben")
    _answer(test_app.client, game_id, cara, index=0, name="Cara")
    test_app.client.post(
        f"/games/{game_id}/close", headers={"Authorization": f"Bearer {token}"}
    )

    body = _board(test_app.client, game_id).json()
    assert [(row["rank"], row["player_name"], row["score"]) for row in body["players"]] == [
        (1, "Anna", 1),
        (1, "Ben", 1),
        (3, "Cara", 0),
    ]
    assert body["closed_at"] is not None


def test_end_modus_rangliste_nach_abgabe_und_zero_answer(test_app) -> None:
    game_id, token = test_app.create_game_row(count=2, feedback="end")
    anna, ben = uuid4(), uuid4()
    _answer(test_app.client, game_id, anna, item="q1", index=2, name="Anna")
    _answer(test_app.client, game_id, anna, item="q2", index=2, name="Anna")
    _answer(test_app.client, game_id, ben, item="q1", index=0, name="Ben")

    assert _board(test_app.client, game_id, anna).status_code == 409
    test_app.client.post(
        f"/games/{game_id}/finish",
        json={"player_id": str(anna), "player_name": "Anna"},
    )
    test_app.client.post(
        f"/games/{game_id}/finish",
        json={"player_id": str(ben), "player_name": "Ben"},
    )

    body = _board(test_app.client, game_id, anna).json()
    assert [(row["player_name"], row["score"]) for row in body["players"]] == [
        ("Anna", 2),
        ("Ben", 0),
    ]

    # Lehrkraft beendet das Spiel: Rangliste ohne player_id für alle frei.
    test_app.client.post(
        f"/games/{game_id}/close", headers={"Authorization": f"Bearer {token}"}
    )
    assert _board(test_app.client, game_id).status_code == 200


def test_match_pairs_rangliste_nach_letztem_richtigen_paar(test_app) -> None:
    game_id, token = test_app.create_game_row(count=3, game_type="match_pairs")
    pairs = [
        MatchPair.model_validate(pair)
        for pair in [
            {"id": "p1", "left": "Chloroplast", "right": "Ort der Photosynthese"},
            {"id": "p2", "left": "Stomata", "right": "Aufnahme von CO2"},
            {"id": "p3", "left": "Glucose", "right": "Produkt der Photosynthese"},
        ]
    ]
    rights = match_pairs_public_rights(game_id, pairs, ["Zellkern"])
    correct_by_pair = {
        index: public_id for public_id, _text, index in rights if index is not None
    }
    player_id = uuid4()

    def answer(item: str, right_id: str):
        return test_app.client.post(
            "/answers",
            json={
                "game_id": str(game_id),
                "player_id": str(player_id),
                "player_name": "Anna",
                "item_ref": item,
                "given": {"right_id": right_id},
            },
        )

    for offset, item in enumerate(("p1", "p2")):
        assert answer(item, correct_by_pair[offset]).status_code == 200
    assert _board(test_app.client, game_id, player_id).status_code == 409

    assert answer("p3", correct_by_pair[2]).status_code == 200
    board = _board(test_app.client, game_id, player_id)
    assert board.status_code == 200
    assert board.json()["players"][0]["score"] == 3
    assert board.json()["players"][0]["answered"] == 3

    test_app.client.post(
        f"/games/{game_id}/close", headers={"Authorization": f"Bearer {token}"}
    )
    assert _board(test_app.client, game_id).status_code == 200


def test_rangliste_fehlerfaelle(test_app) -> None:
    unknown = _board(test_app.client, uuid4())
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "game_not_found"

    expired_id, _ = test_app.create_game_row(count=1, expires_days=-1)
    expired = _board(test_app.client, expired_id)
    assert expired.status_code == 410
    assert expired.json()["error"]["code"] == "game_expired"

    game_id, _ = test_app.create_game_row(count=1)
    not_ready = _board(test_app.client, game_id, uuid4())
    assert not_ready.status_code == 409
    assert not_ready.json()["error"]["code"] == "leaderboard_not_available"
