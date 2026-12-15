"""Antworten: Bewertung, Idempotenz, Fehlerfälle."""

from __future__ import annotations

from uuid import uuid4


def _answer(client, game_id, *, player_id=None, item="q1", index=2, name="Anna"):
    return client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(player_id or uuid4()),
            "player_name": name,
            "item_ref": item,
            "given": {"index": index},
        },
    )


def test_richtige_antwort_liefert_feedback(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)

    response = _answer(test_app.client, game_id, index=2)

    assert response.status_code == 200
    assert response.json() == {
        "correct": True,
        "correct_index": 2,
        "explanation": "Erklärung zu Frage 1.",
        "points": 1,
        "total_score": 1,
    }


def test_falsche_antwort_zaehlt_null(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)

    body = _answer(test_app.client, game_id, index=0).json()

    assert body["correct"] is False
    assert body["points"] == 0
    assert body["total_score"] == 0


def test_gleicher_body_ist_idempotent(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)
    player_id = uuid4()

    first = _answer(test_app.client, game_id, player_id=player_id, index=2)
    second = _answer(test_app.client, game_id, player_id=player_id, index=2)

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json() == first.json()


def test_andere_antwort_ist_409(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)
    player_id = uuid4()

    _answer(test_app.client, game_id, player_id=player_id, index=2)
    response = _answer(test_app.client, game_id, player_id=player_id, index=0)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "answer_already_submitted"


def test_punkte_summieren_sich(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)
    player_id = uuid4()

    _answer(test_app.client, game_id, player_id=player_id, item="q1", index=2)
    second = _answer(test_app.client, game_id, player_id=player_id, item="q2", index=2)

    assert second.json()["total_score"] == 2


def test_abgelaufen_ist_410(test_app) -> None:
    game_id, _ = test_app.create_game_row(expires_days=-1)

    response = _answer(test_app.client, game_id)

    assert response.status_code == 410
    assert response.json()["error"]["code"] == "game_expired"


def test_unbekanntes_spiel_ist_404(test_app) -> None:
    response = _answer(test_app.client, uuid4())

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "game_not_found"


def test_ordinal_ausserhalb_ist_404(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)

    response = _answer(test_app.client, game_id, item="q9")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "question_not_found"


def test_frage_noch_nicht_da_ist_409(test_app) -> None:
    game_id, _ = test_app.create_game_row(status="generating", count=2, with_questions=False)

    response = _answer(test_app.client, game_id)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "game_not_ready"


def test_index_ausserhalb_ist_422(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)

    response = _answer(test_app.client, game_id, index=9)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
