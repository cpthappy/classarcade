"""Feedback-Modus end (#78): AnswerAck, Überschreiben, finish, result, Sperre."""

from __future__ import annotations

from uuid import uuid4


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


def test_end_modus_ack_ohne_loesung_und_idempotent(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2, feedback="end")
    player_id = uuid4()

    first = _answer(test_app.client, game_id, player_id, index=2)
    assert first.status_code == 200
    body = first.json()
    assert body == {"accepted": True, "item_ref": "q1", "answered": 1}
    assert "correct" not in body
    assert "explanation" not in body

    again = _answer(test_app.client, game_id, player_id, index=2)
    assert again.status_code == 200
    assert again.json() == {"accepted": True, "item_ref": "q1", "answered": 1}


def test_end_modus_antwort_ueberschreiben_bis_finish(test_app) -> None:
    game_id, token = test_app.create_game_row(count=2, feedback="end")
    player_id = uuid4()

    assert _answer(test_app.client, game_id, player_id, index=0).json()["answered"] == 1
    changed = _answer(test_app.client, game_id, player_id, index=2)
    assert changed.status_code == 200
    assert changed.json() == {"accepted": True, "item_ref": "q1", "answered": 1}

    finished = test_app.client.post(
        f"/games/{game_id}/finish",
        json={"player_id": str(player_id), "player_name": "Anna"},
    )
    assert finished.status_code == 200
    result = finished.json()
    assert result["total_score"] == 1
    assert result["answered"] == 1
    assert result["expected_question_count"] == 2
    assert result["answers"][0]["correct"] is True
    assert result["answers"][0]["given"] == {"index": 2}
    assert result["answers"][0]["correct_index"] == 2
    assert result["answers"][0]["explanation"] == "Erklärung zu Frage 1."

    results = test_app.client.get(f"/results/{token}").json()
    assert results["players"][0]["score"] == 1
    assert results["players"][0]["finished"] is True
    assert results["players"][0]["finished_at"] is not None


def test_end_modus_finish_ist_idempotent_und_sperrt_antworten(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2, feedback="end")
    player_id = uuid4()
    _answer(test_app.client, game_id, player_id, index=2)

    first = test_app.client.post(
        f"/games/{game_id}/finish",
        json={"player_id": str(player_id), "player_name": "Anna"},
    )
    second = test_app.client.post(
        f"/games/{game_id}/finish",
        json={"player_id": str(player_id), "player_name": "Anna"},
    )
    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json() == first.json()

    locked = _answer(test_app.client, game_id, player_id, item="q2", index=0)
    assert locked.status_code == 409
    assert locked.json()["error"]["code"] == "answers_locked"

    changed = _answer(test_app.client, game_id, player_id, item="q1", index=0)
    assert changed.status_code == 409
    assert changed.json()["error"]["code"] == "answers_locked"


def test_end_modus_abgabe_ohne_alle_antworten_erlaubt(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=3, feedback="end")
    player_id = uuid4()
    _answer(test_app.client, game_id, player_id, item="q1", index=2)

    finished = test_app.client.post(
        f"/games/{game_id}/finish",
        json={"player_id": str(player_id), "player_name": "Anna"},
    )
    assert finished.status_code == 200
    body = finished.json()
    assert body["answered"] == 1
    assert body["expected_question_count"] == 3
    assert len(body["answers"]) == 1


def test_end_modus_result_vor_und_nach_finish(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, feedback="end")
    player_id = uuid4()

    before = test_app.client.get(
        f"/games/{game_id}/result", params={"player_id": str(player_id)}
    )
    assert before.status_code == 409
    assert before.json()["error"]["code"] == "not_finished"

    _answer(test_app.client, game_id, player_id, index=2)
    finished = test_app.client.post(
        f"/games/{game_id}/finish",
        json={"player_id": str(player_id), "player_name": "Anna"},
    ).json()

    after = test_app.client.get(
        f"/games/{game_id}/result", params={"player_id": str(player_id)}
    )
    assert after.status_code == 200
    assert after.json() == finished


def test_end_modus_close_finisht_offene_teilnehmer(test_app) -> None:
    game_id, token = test_app.create_game_row(count=2, feedback="end")
    player_id = uuid4()
    _answer(test_app.client, game_id, player_id, index=2)

    closed = test_app.client.post(
        f"/games/{game_id}/close", headers={"Authorization": f"Bearer {token}"}
    )
    assert closed.status_code == 200

    result = test_app.client.get(
        f"/games/{game_id}/result", params={"player_id": str(player_id)}
    )
    assert result.status_code == 200
    assert result.json()["total_score"] == 1
    assert result.json()["finished_at"] is not None

    late_finish = test_app.client.post(
        f"/games/{game_id}/finish",
        json={"player_id": str(player_id), "player_name": "Anna"},
    )
    assert late_finish.status_code == 410
    assert late_finish.json()["error"]["code"] == "game_closed"


def test_end_modus_close_mit_zwei_namen_pro_person(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2, feedback="end")
    player_id = uuid4()
    _answer(test_app.client, game_id, player_id, item="q1", index=0, name="Anna")
    _answer(test_app.client, game_id, player_id, item="q2", index=0, name="Anna B.")

    closed = test_app.client.post(
        f"/games/{game_id}/close",
        headers={"Authorization": f"Bearer token-{game_id}"},
    )
    assert closed.status_code == 200

    result = test_app.client.get(
        f"/games/{game_id}/result", params={"player_id": str(player_id)}
    )
    assert result.status_code == 200
    assert result.json()["player_name"] == "Anna"


def test_end_modus_result_sortiert_numerisch_nach_ordinal(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=10, feedback="end")
    player_id = uuid4()
    for ordinal in (10, 2, 1):
        _answer(
            test_app.client,
            game_id,
            player_id,
            item=f"q{ordinal}",
            index=2,
            name="Anna",
        )
    finished = test_app.client.post(
        f"/games/{game_id}/finish",
        json={"player_id": str(player_id), "player_name": "Anna"},
    )
    assert finished.status_code == 200
    assert [entry["ordinal"] for entry in finished.json()["answers"]] == [1, 2, 10]


def test_end_modus_result_unbekanntes_spiel_ist_404(test_app) -> None:
    response = test_app.client.get(
        f"/games/{uuid4()}/result", params={"player_id": str(uuid4())}
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "game_not_found"


def test_end_modus_result_abgelaufen_ist_410(test_app) -> None:
    game_id, _ = test_app.create_game_row(
        count=1, feedback="end", expires_days=-1
    )
    response = test_app.client.get(
        f"/games/{game_id}/result", params={"player_id": str(uuid4())}
    )
    assert response.status_code == 410
    assert response.json()["error"]["code"] == "game_expired"


def test_finish_nur_fuer_end_modus(test_app) -> None:
    immediate_id, _ = test_app.create_game_row(count=1, feedback="immediate")
    end_id, _ = test_app.create_game_row(count=1, feedback="end")

    response = test_app.client.post(
        f"/games/{immediate_id}/finish",
        json={"player_id": str(uuid4()), "player_name": "Anna"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"

    unknown = test_app.client.post(
        f"/games/{uuid4()}/finish",
        json={"player_id": str(uuid4()), "player_name": "Anna"},
    )
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "game_not_found"

    invalid = test_app.client.post(
        f"/games/{end_id}/finish",
        json={"player_id": "keine-uuid", "player_name": "Anna"},
    )
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "validation_error"


def test_end_modus_leere_abgabe_erscheint_in_auswertung(test_app) -> None:
    game_id, token = test_app.create_game_row(count=2, feedback="end")
    player_id = uuid4()

    finished = test_app.client.post(
        f"/games/{game_id}/finish",
        json={"player_id": str(player_id), "player_name": "Ben"},
    )
    assert finished.status_code == 200
    assert finished.json()["total_score"] == 0
    assert finished.json()["answered"] == 0

    results = test_app.client.get(f"/results/{token}").json()
    assert len(results["players"]) == 1
    player = results["players"][0]
    assert player["player_name"] == "Ben"
    assert player["finished"] is True
    assert player["answered"] == 0
    assert player["answers"] == []


def test_immediate_modus_bleibt_bei_409(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, feedback="immediate")
    player_id = uuid4()
    assert _answer(test_app.client, game_id, player_id, index=2).status_code == 200
    second = _answer(test_app.client, game_id, player_id, index=0)
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "answer_already_submitted"
