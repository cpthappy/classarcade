"""Spiel beenden: Token, Idempotenz, 410 danach, Auswertung bleibt lesbar."""

from __future__ import annotations

from uuid import uuid4


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_close_setzt_closed_at_und_sperrt_das_spiel(test_app) -> None:
    game_id, token = test_app.create_game_row(count=2)

    response = test_app.client.post(f"/games/{game_id}/close", headers=_auth(token))

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "closed"
    assert body["closed_at"]

    play = test_app.client.get(f"/games/{game_id}/play")
    assert play.status_code == 410
    assert play.json()["error"]["code"] == "game_closed"

    events = test_app.client.get(f"/games/{game_id}/events")
    assert events.status_code == 410

    full = test_app.client.get(f"/games/{game_id}", headers=_auth(token))
    assert full.status_code == 410

    answer = test_app.client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(uuid4()),
            "player_name": "Anna",
            "item_ref": "q1",
            "given": {"index": 0},
        },
    )
    assert answer.status_code == 410
    assert answer.json()["error"]["code"] == "game_closed"


def test_auswertung_bleibt_nach_dem_beenden_lesbar(test_app) -> None:
    game_id, token = test_app.create_game_row(count=1)
    test_app.client.post(f"/games/{game_id}/close", headers=_auth(token))

    response = test_app.client.get(f"/results/{token}")

    assert response.status_code == 200
    assert response.json()["game"]["closed_at"]


def test_close_ist_idempotent(test_app) -> None:
    game_id, token = test_app.create_game_row(count=1)

    first = test_app.client.post(f"/games/{game_id}/close", headers=_auth(token))
    second = test_app.client.post(f"/games/{game_id}/close", headers=_auth(token))

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["closed_at"] == first.json()["closed_at"]


def test_close_braucht_gueltiges_token(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1)

    assert test_app.client.post(f"/games/{game_id}/close").status_code == 401
    wrong = test_app.client.post(
        f"/games/{game_id}/close", headers=_auth("falsch")
    )
    assert wrong.status_code == 401


def test_abgelaufen_geht_vor_beendet(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, expires_days=-1, closed=True)

    response = test_app.client.get(f"/games/{game_id}/play")

    assert response.status_code == 410
    assert response.json()["error"]["code"] == "game_expired"


def test_regenerate_nach_dem_beenden_ist_410(test_app) -> None:
    game_id, token = test_app.create_game_row(count=2)
    test_app.client.post(f"/games/{game_id}/close", headers=_auth(token))

    response = test_app.client.post(
        f"/games/{game_id}/questions/1/regenerate", headers=_auth(token)
    )

    assert response.status_code == 410
    assert response.json()["error"]["code"] == "game_closed"


def test_close_unbekannte_id_ist_404(test_app) -> None:
    response = test_app.client.post(
        f"/games/{uuid4()}/close", headers=_auth("egal")
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "game_not_found"


def test_close_abgelaufenes_spiel_ist_410_expired(test_app) -> None:
    game_id, token = test_app.create_game_row(count=1, expires_days=-1)

    response = test_app.client.post(f"/games/{game_id}/close", headers=_auth(token))

    assert response.status_code == 410
    assert response.json()["error"]["code"] == "game_expired"
