"""Bild-Upload für Fragen und tokenfreie Media-Route (#56)."""

from __future__ import annotations

import asyncio
import json
from uuid import uuid4

import pytest

from app.services import generation
from app.services.events import EventBus
from app.services.generation import GenerationService

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
WEBP = b"RIFF" + b"\x00\x00\x00\x00" + b"WEBP" + b"\x00" * 20
SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _upload(client, game_id, token, data=PNG, filename="bild.png", alt="Ein Blatt"):
    return client.post(
        f"/games/{game_id}/questions/1/image",
        headers=_auth(token),
        files={"file": (filename, data, "image/png")},
        data={"alt_text": alt},
    )


def test_bild_hochladen_und_ausliefern(test_app) -> None:
    game_id, token = test_app.create_game_row(count=1)

    response = _upload(test_app.client, game_id, token)

    assert response.status_code == 200
    body = response.json()
    assert body["image_url"].startswith(f"/api/media/questions/{game_id}/1?v=")
    assert body["content_type"] == "image/png"
    assert body["size_bytes"] == len(PNG)
    assert body["alt_text"] == "Ein Blatt"

    play = test_app.client.get(f"/games/{game_id}/play").json()
    question = play["game"]["questions"][0]
    assert question["image_url"] == body["image_url"]
    assert question["image_alt"] == "Ein Blatt"

    full = test_app.client.get(
        f"/games/{game_id}", headers=_auth(token)
    ).json()
    assert full["game"]["questions"][0]["image_url"] == body["image_url"]

    media = test_app.client.get(f"/media/questions/{game_id}/1")
    assert media.status_code == 200
    assert media.content == PNG
    assert media.headers["content-type"] == "image/png"
    assert "private" in media.headers["cache-control"]
    assert media.headers["x-content-type-options"] == "nosniff"

    replaced = _upload(test_app.client, game_id, token, JPEG, "neu.jpg", "Neu")
    assert replaced.status_code == 200
    assert replaced.json()["image_url"] != body["image_url"]
    assert test_app.client.get(f"/media/questions/{game_id}/1").content == JPEG


def test_bild_typ_und_groesse_pruefen(test_app) -> None:
    game_id, token = test_app.create_game_row(count=1)

    svg = _upload(test_app.client, game_id, token, SVG, "bild.svg")
    assert svg.status_code == 422
    assert svg.json()["error"]["code"] == "image_invalid"

    too_big = _upload(
        test_app.client,
        game_id,
        token,
        PNG + b"\x00" * (2 * 1024 * 1024),
        "gross.png",
    )
    assert too_big.status_code == 413
    assert too_big.json()["error"]["code"] == "image_too_large"

    jpeg = _upload(test_app.client, game_id, token, JPEG, "bild.jpg")
    assert jpeg.status_code == 200
    assert jpeg.json()["content_type"] == "image/jpeg"

    webp = _upload(test_app.client, game_id, token, WEBP, "bild.webp")
    assert webp.status_code == 200
    assert webp.json()["content_type"] == "image/webp"
    assert test_app.client.get(f"/media/questions/{game_id}/1").content == WEBP


def test_bild_fehlerfaelle(test_app) -> None:
    game_id, token = test_app.create_game_row(count=1)

    assert _upload(test_app.client, game_id, "falsch", PNG).status_code == 401
    assert _upload(test_app.client, uuid4(), token, PNG).status_code == 404
    assert test_app.client.post(
        f"/games/{game_id}/questions/9/image",
        headers=_auth(token),
        files={"file": ("bild.png", PNG, "image/png")},
    ).status_code == 404
    missing = test_app.client.get(f"/media/questions/{game_id}/1")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "image_not_found"
    assert test_app.client.get(f"/media/questions/{uuid4()}/1").status_code == 404
    long_alt = _upload(test_app.client, game_id, token, PNG, alt="x" * 301)
    assert long_alt.status_code == 422

    generating_id, generating_token = test_app.create_game_row(
        status="generating", count=1, with_questions=False
    )
    not_ready = _upload(
        test_app.client, generating_id, generating_token, PNG
    )
    assert not_ready.status_code == 409
    assert not_ready.json()["error"]["code"] == "game_not_ready"

    failed_id, failed_token = test_app.create_game_row(
        status="failed", count=1, with_questions=False
    )
    assert _upload(test_app.client, failed_id, failed_token, PNG).status_code == 404

    pair_id, pair_token = test_app.create_game_row(
        count=3, game_type="match_pairs"
    )
    assert _upload(test_app.client, pair_id, pair_token, PNG).status_code == 404


def test_bild_bei_beendetem_spiel_gesperrt(test_app) -> None:
    game_id, token = test_app.create_game_row(count=1)
    assert _upload(test_app.client, game_id, token).status_code == 200
    test_app.client.post(f"/games/{game_id}/close", headers=_auth(token))

    assert _upload(test_app.client, game_id, token).status_code == 410
    media = test_app.client.get(f"/media/questions/{game_id}/1")
    assert media.status_code == 410
    assert media.json()["error"]["code"] == "game_closed"


def test_regenerate_behaelt_bild_im_payload_und_sse_event(
    test_app, monkeypatch: pytest.MonkeyPatch
) -> None:
    game_id, token = test_app.create_game_row(count=1)
    uploaded = _upload(test_app.client, game_id, token).json()
    image_url = uploaded["image_url"]

    async def fake_call(settings, messages, ordinal, **kwargs):
        return json.dumps(
            {
                "type": "single_choice",
                "prompt": "Neue Frage?",
                "options": ["A", "B", "C", "D"],
                "correct_index": 1,
                "explanation": "Weil B.",
                "time_limit_seconds": 20,
            }
        )

    monkeypatch.setattr(generation, "call_model", fake_call)
    bus = EventBus()
    service = GenerationService(test_app.factory, test_app.settings, bus)

    async def run() -> tuple[dict, dict]:
        queue = bus.subscribe(game_id)
        try:
            assert service.regenerate(game_id, 1) is True
            event = None
            while event is None or event.get("type") != "question":
                event = await asyncio.wait_for(queue.get(), timeout=2)
            assert event is not None
            await service.shutdown()
        finally:
            bus.unsubscribe(game_id, queue)
        play = test_app.client.get(f"/games/{game_id}/play").json()
        return event["question"], play["game"]["questions"][0]

    event_question, snapshot_question = asyncio.run(run())

    assert event_question["image_url"] == image_url
    assert snapshot_question["image_url"] == image_url
    assert event_question["prompt"] == "Neue Frage?"
