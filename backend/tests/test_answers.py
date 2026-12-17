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
        "correct_indices": None,
        "correct_order": None,
        "solution": None,
        "correct_value": None,
        "accepted_answers": None,
        "tolerance": None,
        "correct_blanks": None,
        "blank_results": None,
        "correct_right_id": None,
        "correct_hotspot": None,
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


def _answer_multi(client, game_id, *, player_id=None, item="q1", indices=(0, 1, 3)):
    return client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(player_id or uuid4()),
            "player_name": "Anna",
            "item_ref": item,
            "given": {"indices": list(indices)},
        },
    )


def test_multi_select_richtig_liefert_indices(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["multi_select"])

    response = _answer_multi(test_app.client, game_id, indices=(0, 1, 3))

    assert response.status_code == 200
    body = response.json()
    assert body["correct"] is True
    assert body["points"] == 1
    assert body["correct_indices"] == [0, 1, 3]
    assert body["correct_index"] is None


def test_multi_select_teilweise_falsch_zaehlt_null(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["multi_select"])

    body = _answer_multi(test_app.client, game_id, indices=(0, 1)).json()

    assert body["correct"] is False
    assert body["points"] == 0


def test_multi_select_reihenfolge_egal_bei_idempotenz(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["multi_select"])
    player_id = uuid4()

    first = _answer_multi(test_app.client, game_id, player_id=player_id, indices=(0, 1, 3))
    second = _answer_multi(test_app.client, game_id, player_id=player_id, indices=(3, 0, 1))

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json() == first.json()


def test_multi_select_lehnt_einzelindex_ab(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["multi_select"])

    response = _answer(test_app.client, game_id, index=0)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_single_choice_lehnt_indices_ab(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1)

    response = _answer_multi(test_app.client, game_id, indices=(0, 1))

    assert response.status_code == 422


def test_multi_select_doppelte_indices_422(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["multi_select"])

    response = _answer_multi(test_app.client, game_id, indices=(0, 0))

    assert response.status_code == 422


def test_multi_select_negative_indices_422(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["multi_select"])

    response = _answer_multi(test_app.client, game_id, indices=(-1, 0))

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
