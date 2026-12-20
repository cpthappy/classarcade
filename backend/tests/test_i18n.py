"""Backend-i18n: Locale aus Accept-Language und ?locale=, Texte de/en."""

from __future__ import annotations

import asyncio
import json
from uuid import UUID, uuid4

from app.i18n import STRINGS, resolve_locale
from app.routers.games import _event_stream, _localized_error
from schemas.game import MatchPair, match_pairs_public_rights

# --- Locale-Auflösung -----------------------------------------------------

def test_ohne_header_ist_deutsch() -> None:
    assert resolve_locale(None) == "de"
    assert resolve_locale("") == "de"


def test_accept_language_wird_nach_iso_aufgeloest() -> None:
    assert resolve_locale("de") == "de"
    assert resolve_locale("en") == "en"
    assert resolve_locale("en-US,en;q=0.9") == "en"
    assert resolve_locale("de-CH") == "de"


def test_unterstuetzte_sprache_nach_gewichtung() -> None:
    assert resolve_locale("de;q=0.4, en;q=0.9") == "en"
    assert resolve_locale("en;q=0.4, de;q=0.9") == "de"
    assert resolve_locale("fr, it;q=0.7") == "de"


def test_query_ueberschreibt_header() -> None:
    assert resolve_locale("de", "en") == "en"
    assert resolve_locale("de", "fr") == "de"  # unbekannte Sprache: Header gilt


def test_alle_keys_haben_de_und_en() -> None:
    for key, table in STRINGS.items():
        assert set(table) == {"de", "en"}, key
        assert table["de"].strip() and table["en"].strip(), key


# --- Fehlerumschlag -------------------------------------------------------

def test_fehlermeldung_ohne_header_deutsch(test_app) -> None:
    response = test_app.client.get(f"/games/{uuid4()}/play")

    assert response.status_code == 404
    assert response.json()["error"]["message"] == "Dieses Spiel gibt es nicht."


def test_fehlermeldung_mit_accept_language_englisch(test_app) -> None:
    response = test_app.client.get(
        f"/games/{uuid4()}/play", headers={"Accept-Language": "en-US,en;q=0.7"}
    )

    assert response.json()["error"]["message"] == "This game does not exist."


def test_unbekannte_sprache_faellt_auf_deutsch_zurueck(test_app) -> None:
    response = test_app.client.get(
        f"/games/{uuid4()}/play", headers={"Accept-Language": "fr-CH, fr;q=0.9"}
    )

    assert response.json()["error"]["message"] == "Dieses Spiel gibt es nicht."


def test_validierungsfehler_in_der_request_sprache(test_app) -> None:
    response = test_app.client.post(
        "/games", json={"type": "quiz_race"}, headers={"Accept-Language": "en"}
    )

    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "validation_error"
    assert body["message"] == "The request is invalid."


def test_sse_404_nutzt_locale_aus_dem_query(test_app) -> None:
    # EventSource kann keine Header senden — ?locale= ist der Fallback.
    response = test_app.client.get(f"/games/{uuid4()}/events?locale=en")

    assert response.status_code == 404
    assert response.json()["error"]["message"] == "This game does not exist."


def test_sse_fehler_im_stream_in_der_stream_sprache(test_app) -> None:
    async def run() -> list[str]:
        return [
            chunk
            async for chunk in _event_stream(test_app.factory, uuid4(), None, locale="en")
        ]

    chunks = asyncio.run(asyncio.wait_for(run(), timeout=2))

    assert len(chunks) == 1
    data = chunks[0].removeprefix("event: error\n").removeprefix("data: ")
    error = json.loads(data)["error"]
    assert error["code"] == "game_not_found"
    assert error["message"] == "This game does not exist."


def test_bus_ereignisse_mit_schluessel_werden_uebersetzt() -> None:
    keyed = _localized_error({"code": "game_closed", "key": "game_closed"}, "en")
    assert keyed["message"] == "This game has been closed."
    # Ereignisse ohne Schlüssel (etwa aus Tests) bleiben unverändert.
    plain = _localized_error({"code": "game_closed", "message": "beendet"}, "en")
    assert plain["message"] == "beendet"


# --- Antworten und Auswertung --------------------------------------------

def _pairs() -> list[MatchPair]:
    return [
        MatchPair.model_validate(pair)
        for pair in [
            {"id": "p1", "left": "Chloroplast", "right": "Ort der Photosynthese"},
            {"id": "p2", "left": "Stomata", "right": "Aufnahme von CO2"},
            {"id": "p3", "left": "Glucose", "right": "Produkt der Photosynthese"},
        ]
    ]


def test_match_feedback_in_englisch(test_app) -> None:
    game_id, _ = test_app.create_game_row(game_type="match_pairs", count=3)
    rights = match_pairs_public_rights(UUID(str(game_id)), _pairs(), ["Zellkern"])
    wrong = next(public_id for public_id, _text, index in rights if index != 0)

    response = test_app.client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(uuid4()),
            "player_name": "Anna",
            "item_ref": "p1",
            "given": {"right_id": wrong},
        },
        headers={"Accept-Language": "en"},
    )

    body = response.json()
    assert body["correct"] is False
    assert body["explanation"] == "Not the right match yet. Try again."


def test_auswertung_csv_in_englisch(test_app) -> None:
    game_id, token = test_app.create_game_row(count=1)
    test_app.client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(uuid4()),
            "player_name": "Anna",
            "item_ref": "q1",
            "given": {"index": 2},
        },
    )

    response = test_app.client.get(
        f"/results/{token}.csv", headers={"Accept-Language": "en"}
    )

    assert response.status_code == 200
    assert response.text.lstrip("﻿").split("\r\n", 1)[0] == (
        "Player;Question;Skill;Task;Answer;Solution;Correct;Points"
    )
    assert 'filename="results-' in response.headers["content-disposition"]
