"""Spiel-Endpunkte: Anlegen, Snapshot, Vollansicht, Regenerate."""

from __future__ import annotations

import asyncio
from uuid import UUID, uuid4

from app.config import Settings
from app.models import Game
from app.services.sources import SourceError, SourceMaterial


def _create(client, **overrides):
    payload = {
        "topic": "Photosynthese",
        "grade_level": "Klasse 7",
        "question_count": 3,
        "content_language": "de",
        "ui_language": "de",
    }
    payload.update(overrides)
    return client.post("/games", json=payload)


def test_create_game_liefert_token_und_startet_generierung(test_app) -> None:
    response = _create(test_app.client)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "generating"
    assert body["expected_question_count"] == 3
    assert len(body["result_token"]) >= 32
    assert response.headers["Location"].endswith(f"/games/{body['game_id']}/play")
    assert test_app.fake.started

    snapshot = test_app.wait_status(body["game_id"])
    assert snapshot["status"] == "ready"
    assert snapshot["game"]["title"] == "Photosynthese"
    assert [q["ordinal"] for q in snapshot["game"]["questions"]] == [1, 2, 3]


def test_ohne_api_key_kein_spiel(test_app) -> None:
    from app.config import get_settings

    test_app.client.app.dependency_overrides[get_settings] = lambda: Settings(
        fireworks_api_key=""
    )

    response = _create(test_app.client)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "upstream_unavailable"


def test_play_unbekannt_ist_404_mit_umschlag(test_app) -> None:
    response = test_app.client.get(f"/games/{uuid4()}/play")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "game_not_found"


def test_play_abgelaufen_ist_410(test_app) -> None:
    game_id, _ = test_app.create_game_row(expires_days=-1)

    response = test_app.client.get(f"/games/{game_id}/play")

    assert response.status_code == 410
    assert response.json()["error"]["code"] == "game_expired"


def test_play_enthaelt_keine_loesungen(test_app) -> None:
    game_id, _ = test_app.create_game_row()

    body = test_app.client.get(f"/games/{game_id}/play").json()

    question = body["game"]["questions"][0]
    assert "correct_index" not in question
    assert "explanation" not in question


def test_vollansicht_braucht_token(test_app) -> None:
    game_id, token = test_app.create_game_row()

    assert test_app.client.get(f"/games/{game_id}").status_code == 401
    wrong = test_app.client.get(
        f"/games/{game_id}", headers={"Authorization": "Bearer falsch"}
    )
    assert wrong.status_code == 401
    assert wrong.json()["error"]["code"] == "invalid_token"

    response = test_app.client.get(
        f"/games/{game_id}", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["game"]["questions"][0]["correct_index"] == 2
    assert body["game"]["topic"] == "Photosynthese"
    assert body["missing_ordinals"] == []


def test_vollansicht_zeigt_fehlende_fragen(test_app) -> None:
    game_id, token = test_app.create_game_row(status="partial", count=3, with_questions=False)

    response = test_app.client.get(
        f"/games/{game_id}", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    assert response.json()["missing_ordinals"] == [1, 2, 3]
    assert response.json()["game"] is None


def test_regenerate_startet_neue_frage(test_app) -> None:
    game_id, token = test_app.create_game_row()

    response = test_app.client.post(
        f"/games/{game_id}/questions/2/regenerate",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 202
    assert response.json() == {"ordinal": 2, "status": "generating"}
    assert test_app.fake.regenerated == [(game_id, 2)]


def test_regenerate_ausserhalb_ist_404(test_app) -> None:
    game_id, token = test_app.create_game_row(count=2)

    response = test_app.client.post(
        f"/games/{game_id}/questions/9/regenerate",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "question_not_found"


def test_nicht_ascii_token_ist_401(test_app) -> None:
    game_id, _ = test_app.create_game_row()

    # Header sind latin-1; ein Nicht-ASCII-Wert darf keinen 500er auslösen.
    response = test_app.client.get(
        f"/games/{game_id}", headers={"Authorization": b"Bearer t\xf6ken"}
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_token"


def test_nicht_ascii_token_in_auswertung_ist_404(test_app) -> None:
    response = test_app.client.get("/results/töken")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "game_not_found"


def test_gemischt_fragetypen_werden_verteilt(test_app) -> None:
    response = _create(
        test_app.client,
        question_count=3,
        question_types=["single_choice", "multi_select"],
    )

    assert response.status_code == 201
    body = response.json()
    snapshot = test_app.wait_status(body["game_id"])
    types = [question["type"] for question in snapshot["game"]["questions"]]
    assert types == ["single_choice", "multi_select", "single_choice"]

    multi = snapshot["game"]["questions"][1]
    assert "correct_indices" not in multi
    assert "correct_index" not in multi

    full = test_app.client.get(
        f"/games/{body['game_id']}",
        headers={"Authorization": f"Bearer {body['result_token']}"},
    ).json()
    assert full["game"]["questions"][1]["correct_indices"] == [0, 1, 3]
    assert full["game"]["questions"][1]["correct_index"] is None


def test_unbekannter_fragetyp_wird_abgelehnt(test_app) -> None:
    response = _create(test_app.client, question_types=["single_choice", "free_text"])

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_schwierigkeit_wird_gespeichert(test_app) -> None:
    response = _create(test_app.client, difficulty="hard")

    assert response.status_code == 201
    assert response.json()["difficulty"] == "hard"
    game = _stored_game(test_app, response.json()["game_id"])
    assert game is not None
    assert game.difficulty == "hard"


def test_unbekannte_schwierigkeit_wird_abgelehnt(test_app) -> None:
    response = _create(test_app.client, difficulty="extrem")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_zusatzfelder_werden_abgelehnt(test_app) -> None:
    response = _create(test_app.client, title="extra")

    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "validation_error"
    assert body["details"]


def _stored_game(test_app, game_id: str) -> Game | None:
    async def read() -> Game | None:
        async with test_app.factory() as session:
            return await session.get(Game, UUID(game_id))

    return asyncio.run(read())


def test_spiel_mit_quelle_speichert_material(test_app, monkeypatch) -> None:
    async def fake_extract(url: str) -> SourceMaterial:
        return SourceMaterial("Photosynthese braucht Licht und Wasser.", "url")

    monkeypatch.setattr("app.routers.games.extract_url", fake_extract)

    response = _create(
        test_app.client,
        source={"type": "url", "url": "https://example.org/photosynthese"},
    )

    assert response.status_code == 201
    game = _stored_game(test_app, response.json()["game_id"])
    assert game is not None
    assert game.source_kind == "url"
    assert game.source_text == "Photosynthese braucht Licht und Wasser."


def test_unlesbare_quelle_ist_422(test_app, monkeypatch) -> None:
    async def fake_extract(url: str) -> SourceMaterial:
        raise SourceError("Auf der Seite wurde kein Text gefunden.")

    monkeypatch.setattr("app.routers.games.extract_url", fake_extract)

    response = _create(
        test_app.client,
        source={"type": "url", "url": "https://example.org/leer"},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "source_unreadable"


def test_upload_textdatei(test_app) -> None:
    response = test_app.client.post(
        "/games/upload",
        files={"file": ("notizen.txt", b"Photosynthese braucht Licht.", "text/plain")},
        data={
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": "2",
            "content_language": "de",
            "ui_language": "de",
        },
    )

    assert response.status_code == 201
    game = _stored_game(test_app, response.json()["game_id"])
    assert game is not None
    assert game.source_kind == "text"
    assert "Photosynthese" in (game.source_text or "")


def test_upload_zu_gross_ist_413(test_app) -> None:
    from app.services.sources import MAX_UPLOAD_BYTES

    response = test_app.client.post(
        "/games/upload",
        files={"file": ("gross.txt", b"x" * (MAX_UPLOAD_BYTES + 1), "text/plain")},
        data={
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": "1",
            "content_language": "de",
            "ui_language": "de",
        },
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "source_too_large"


def test_upload_mit_fragetypen(test_app) -> None:
    response = test_app.client.post(
        "/games/upload",
        files={"file": ("notizen.txt", b"Photosynthese braucht Licht.", "text/plain")},
        data={
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": "1",
            "content_language": "de",
            "ui_language": "de",
            "question_types": "multi_select",
        },
    )

    assert response.status_code == 201
    snapshot = test_app.wait_status(response.json()["game_id"])
    assert snapshot["game"]["questions"][0]["type"] == "multi_select"


def test_upload_unbekannter_fragetyp_422(test_app) -> None:
    response = test_app.client.post(
        "/games/upload",
        files={"file": ("notizen.txt", b"Photosynthese braucht Licht.", "text/plain")},
        data={
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": "1",
            "content_language": "de",
            "ui_language": "de",
            "question_types": "foo",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_upload_unbekannte_schwierigkeit_422(test_app) -> None:
    response = test_app.client.post(
        "/games/upload",
        files={"file": ("notizen.txt", b"Photosynthese braucht Licht.", "text/plain")},
        data={
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": "1",
            "content_language": "de",
            "ui_language": "de",
            "difficulty": "extrem",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_kurzmodus_wird_gespeichert(test_app) -> None:
    response = _create(test_app.client, compact=True)

    assert response.status_code == 201
    assert response.json()["compact"] is True
    game = _stored_game(test_app, response.json()["game_id"])
    assert game is not None
    assert game.compact is True


def test_unbekannter_kurzmodus_wird_abgelehnt(test_app) -> None:
    response = _create(test_app.client, compact="vielleicht")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_upload_kurzmodus_wird_gespeichert(test_app) -> None:
    response = test_app.client.post(
        "/games/upload",
        files={"file": ("notizen.txt", b"Photosynthese braucht Licht.", "text/plain")},
        data={
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": "1",
            "content_language": "de",
            "ui_language": "de",
            "compact": "true",
        },
    )

    assert response.status_code == 201
    assert response.json()["compact"] is True
    game = _stored_game(test_app, response.json()["game_id"])
    assert game is not None
    assert game.compact is True


def test_upload_unbekannter_kurzmodus_422(test_app) -> None:
    response = test_app.client.post(
        "/games/upload",
        files={"file": ("notizen.txt", b"Photosynthese braucht Licht.", "text/plain")},
        data={
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": "1",
            "content_language": "de",
            "ui_language": "de",
            "compact": "vielleicht",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_zeitlimit_wird_gespeichert(test_app) -> None:
    response = _create(test_app.client, time_limit_seconds=45)

    assert response.status_code == 201
    assert response.json()["time_limit_seconds"] == 45
    game = _stored_game(test_app, response.json()["game_id"])
    assert game is not None
    assert game.time_limit_seconds == 45

    snapshot = test_app.wait_status(response.json()["game_id"])
    assert snapshot["time_limit_seconds"] == 45


def test_zeitlimit_default_ist_20(test_app) -> None:
    response = _create(test_app.client)

    assert response.status_code == 201
    assert response.json()["time_limit_seconds"] == 20
    game = _stored_game(test_app, response.json()["game_id"])
    assert game is not None
    assert game.time_limit_seconds == 20


def test_ungueltiges_zeitlimit_wird_abgelehnt(test_app) -> None:
    for value in (4, 121, "zwanzig"):
        response = _create(test_app.client, time_limit_seconds=value)

        assert response.status_code == 422
        assert response.json()["error"]["code"] == "validation_error"


def test_upload_zeitlimit_wird_gespeichert(test_app) -> None:
    response = test_app.client.post(
        "/games/upload",
        files={"file": ("notizen.txt", b"Photosynthese braucht Licht.", "text/plain")},
        data={
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": "1",
            "content_language": "de",
            "ui_language": "de",
            "time_limit_seconds": "90",
        },
    )

    assert response.status_code == 201
    assert response.json()["time_limit_seconds"] == 90
    game = _stored_game(test_app, response.json()["game_id"])
    assert game is not None
    assert game.time_limit_seconds == 90


def test_upload_ungueltiges_zeitlimit_422(test_app) -> None:
    response = test_app.client.post(
        "/games/upload",
        files={"file": ("notizen.txt", b"Photosynthese braucht Licht.", "text/plain")},
        data={
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": "1",
            "content_language": "de",
            "ui_language": "de",
            "time_limit_seconds": "3",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_vollansicht_zeigt_zeitlimit(test_app) -> None:
    game_id, token = test_app.create_game_row(time_limit_seconds=60)

    body = test_app.client.get(
        f"/games/{game_id}", headers={"Authorization": f"Bearer {token}"}
    ).json()

    assert body["time_limit_seconds"] == 60


def test_ordering_und_anagram_ueber_die_api(test_app) -> None:
    response = _create(
        test_app.client,
        question_count=2,
        question_types=["ordering", "anagram"],
    )

    assert response.status_code == 201
    snapshot = test_app.wait_status(response.json()["game_id"])
    types = [question["type"] for question in snapshot["game"]["questions"]]
    assert types == ["ordering", "anagram"]
