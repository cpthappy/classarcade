"""Upload, Quellen, SSE-Ablauf und Regenerate-Randfälle."""

from __future__ import annotations

import asyncio
import io
import json
from uuid import UUID, uuid4

from app.models import Game, GameQuestion
from app.routers.games import _event_stream
from app.services.events import EventBus
from app.services.sources import SourceError, SourceMaterial
from schemas.game import QuizQuestion


def _form(**overrides):
    data = {
        "topic": "Photosynthese",
        "grade_level": "Klasse 7",
        "question_count": "2",
        "content_language": "de",
        "ui_language": "de",
    }
    data.update(overrides)
    return data


def test_upload_docx(test_app) -> None:
    from docx import Document

    document = Document()
    document.add_paragraph("Photosynthese braucht Licht und Wasser.")
    buffer = io.BytesIO()
    document.save(buffer)

    response = test_app.client.post(
        "/games/upload",
        files={"file": ("blatt.docx", buffer.getvalue(), "application/octet-stream")},
        data=_form(),
    )

    assert response.status_code == 201


def test_upload_unbekannter_typ_ist_422(test_app) -> None:
    response = test_app.client.post(
        "/games/upload",
        files={"file": ("bild.png", b"\x89PNG", "image/png")},
        data=_form(),
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "source_unreadable"


def test_upload_kaputtes_pdf_ist_422(test_app) -> None:
    response = test_app.client.post(
        "/games/upload",
        files={"file": ("kaputt.pdf", b"kein pdf", "application/pdf")},
        data=_form(),
    )

    assert response.status_code == 422


def test_quelle_youtube_wird_gespeichert(test_app, monkeypatch) -> None:
    async def fake(url: str) -> SourceMaterial:
        return SourceMaterial("Transkript der Folge.", "youtube")

    monkeypatch.setattr("app.routers.games.extract_youtube", fake)

    response = test_app.client.post(
        "/games",
        json={
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": 1,
            "content_language": "de",
            "ui_language": "de",
            "source": {"type": "youtube", "url": "https://youtu.be/dQw4w9WgXcQ"},
        },
    )

    assert response.status_code == 201

    async def kind() -> str | None:
        async with test_app.factory() as session:
            game = await session.get(Game, UUID(response.json()["game_id"]))
            assert game is not None
            return game.source_kind

    assert asyncio.run(kind()) == "youtube"


def test_quelle_zu_gross_ist_413(test_app, monkeypatch) -> None:
    async def fake(url: str) -> SourceMaterial:
        raise SourceError("zu groß", status_code=413, code="source_too_large")

    monkeypatch.setattr("app.routers.games.extract_url", fake)

    response = test_app.client.post(
        "/games",
        json={
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": 1,
            "content_language": "de",
            "ui_language": "de",
            "source": {"type": "url", "url": "https://example.org/gross"},
        },
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "source_too_large"


def test_vollansicht_partial_mit_luecke(test_app) -> None:
    game_id = uuid4()
    token = f"token-{game_id}"

    async def insert() -> None:
        from datetime import UTC, datetime, timedelta

        now = datetime.now(UTC)
        async with test_app.factory() as session:
            session.add(
                Game(
                    id=game_id,
                    result_token=token,
                    status="partial",
                    type="quiz_race",
                    title="Photosynthese",
                    topic="Photosynthese",
                    grade_level="Klasse 7",
                    content_language="de",
                    ui_language="de",
                    question_count=3,
                    question_types=["single_choice"],
                    created_at=now,
                    expires_at=now + timedelta(days=7),
                )
            )
            session.add(
                GameQuestion(
                    game_id=game_id,
                    ordinal=1,
                    payload={
                        "ordinal": 1,
                        "type": "single_choice",
                        "prompt": "Frage 1?",
                        "options": ["A", "B", "C", "D"],
                        "correct_index": 1,
                        "explanation": "Weil B.",
                    },
                )
            )
            await session.commit()

    asyncio.run(insert())

    response = test_app.client.get(
        f"/games/{game_id}", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["missing_ordinals"] == [2, 3]
    assert [q["ordinal"] for q in body["game"]["questions"]] == [1]


def test_regenerate_409_wenn_schon_laeuft(test_app, monkeypatch) -> None:
    game_id, token = test_app.create_game_row(count=2)
    monkeypatch.setattr(test_app.fake, "regenerate", lambda game_id, ordinal: False)

    response = test_app.client.post(
        f"/games/{game_id}/questions/1/regenerate",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "game_not_ready"


def test_regenerate_braucht_token(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)

    response = test_app.client.post(f"/games/{game_id}/questions/1/regenerate")

    assert response.status_code == 401


def _event_name(raw: str) -> str:
    return raw.splitlines()[0].removeprefix("event: ")


def test_sse_stream_liefert_fragen_status_und_done(test_app) -> None:
    game_id = uuid4()
    token = f"token-{game_id}"

    async def run() -> list[str]:
        from datetime import UTC, datetime, timedelta

        now = datetime.now(UTC)
        async with test_app.factory() as session:
            session.add(
                Game(
                    id=game_id,
                    result_token=token,
                    status="generating",
                    type="quiz_race",
                    title="Photosynthese",
                    topic="Photosynthese",
                    grade_level="Klasse 7",
                    content_language="de",
                    ui_language="de",
                    question_count=2,
                    question_types=["single_choice"],
                    created_at=now,
                    expires_at=now + timedelta(days=7),
                )
            )
            session.add(
                GameQuestion(
                    game_id=game_id,
                    ordinal=1,
                    payload={
                        "ordinal": 1,
                        "prompt": "Frage 1?",
                        "options": ["A", "B", "C", "D"],
                        "correct_index": 1,
                        "explanation": "Weil B.",
                    },
                )
            )
            await session.commit()

        bus = EventBus()
        stream = _event_stream(test_app.factory, game_id, bus)
        names: list[str] = []
        snapshot = await anext(stream)
        names.append(_event_name(snapshot))
        payload = json.loads(snapshot.splitlines()[1].removeprefix("data: "))
        assert payload["status"] == "generating"
        assert len(payload["game"]["questions"]) == 1

        second_payload = {
            "ordinal": 2,
            "prompt": "Frage 2?",
            "options": ["A", "B", "C", "D"],
            "correct_index": 2,
            "explanation": "Weil C.",
        }
        async with test_app.factory() as session:
            session.add(
                GameQuestion(game_id=game_id, ordinal=2, payload=second_payload)
            )
            game = await session.get(Game, game_id)
            assert game is not None
            game.status = "ready"
            await session.commit()

        question = QuizQuestion.model_validate(second_payload)
        bus.publish(
            game_id,
            {"type": "question", "question": question.to_public().model_dump(mode="json")},
        )
        bus.publish(
            game_id,
            {"type": "status", "status": "ready", "expected_question_count": 2},
        )
        bus.publish(
            game_id,
            {"type": "done", "status": "ready", "expected_question_count": 2},
        )

        async for raw in stream:
            names.append(_event_name(raw))
            if names[-1] == "question":
                data_line = next(
                    line for line in raw.splitlines() if line.startswith("data: ")
                )
                data = json.loads(data_line.removeprefix("data: "))
                assert "correct_index" not in data
                assert "explanation" not in data
            if names[-1] == "done":
                break
        return names

    names = asyncio.run(asyncio.wait_for(run(), timeout=5))

    assert names == ["snapshot", "question", "status", "done"]


def test_sse_fallback_resync_ohne_bus(test_app, monkeypatch) -> None:
    monkeypatch.setattr("app.routers.games.RESYNC_SECONDS", 0.05)
    game_id = uuid4()
    token = f"token-{game_id}"

    async def run() -> list[str]:
        from datetime import UTC, datetime, timedelta

        now = datetime.now(UTC)
        async with test_app.factory() as session:
            session.add(
                Game(
                    id=game_id,
                    result_token=token,
                    status="generating",
                    type="quiz_race",
                    title="T",
                    topic="T",
                    grade_level="K",
                    content_language="de",
                    ui_language="de",
                    question_count=2,
                    question_types=["single_choice"],
                    created_at=now,
                    expires_at=now + timedelta(days=7),
                )
            )
            await session.commit()

        stream = _event_stream(test_app.factory, game_id, None)
        names = [_event_name(await anext(stream))]
        async with test_app.factory() as session:
            session.add(
                GameQuestion(
                    game_id=game_id,
                    ordinal=1,
                    payload={
                        "ordinal": 1,
                        "prompt": "Frage?",
                        "options": ["A", "B"],
                        "correct_index": 0,
                        "explanation": "Weil A.",
                    },
                )
            )
            game = await session.get(Game, game_id)
            assert game is not None
            game.status = "ready"
            await session.commit()
        async for raw in stream:
            names.append(_event_name(raw))
            if names[-1] == "done":
                break
        return names

    names = asyncio.run(asyncio.wait_for(run(), timeout=3))

    assert names == ["snapshot", "question", "status", "done"]


def test_sse_meldet_beendetes_spiel_als_fehler(test_app) -> None:
    game_id = uuid4()
    token = f"token-{game_id}"

    async def run() -> list[str]:
        from datetime import UTC, datetime, timedelta

        now = datetime.now(UTC)
        async with test_app.factory() as session:
            session.add(
                Game(
                    id=game_id,
                    result_token=token,
                    status="generating",
                    type="quiz_race",
                    title="T",
                    topic="T",
                    grade_level="K",
                    content_language="de",
                    ui_language="de",
                    question_count=2,
                    question_types=["single_choice"],
                    created_at=now,
                    expires_at=now + timedelta(days=7),
                )
            )
            await session.commit()
        bus = EventBus()
        stream = _event_stream(test_app.factory, game_id, bus)
        names = [_event_name(await anext(stream))]
        bus.publish(
            game_id,
            {"type": "error", "error": {"code": "game_closed", "message": "beendet"}},
        )
        async for raw in stream:
            names.append(_event_name(raw))
        return names

    assert asyncio.run(asyncio.wait_for(run(), timeout=2)) == ["snapshot", "error"]


def test_sse_stream_endet_wenn_spiel_weg_ist(test_app) -> None:
    async def run() -> list[str]:
        stream = _event_stream(test_app.factory, uuid4())
        chunks = [chunk async for chunk in stream]
        assert len(chunks) == 1
        payload = json.loads(
            next(
                line for line in chunks[0].splitlines() if line.startswith("data: ")
            ).removeprefix("data: ")
        )
        assert payload["error"]["code"] == "game_not_found"
        return [_event_name(chunks[0])]

    assert asyncio.run(asyncio.wait_for(run(), timeout=2)) == ["error"]


def test_close_publiziert_game_closed_auf_dem_bus(test_app) -> None:
    game_id, token = test_app.create_game_row(count=1)
    bus = test_app.client.app.state.event_bus
    queue = bus.subscribe(game_id)
    try:
        response = test_app.client.post(
            f"/games/{game_id}/close", headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 200
        message = queue.get_nowait()
    finally:
        bus.unsubscribe(game_id, queue)

    assert message["type"] == "error"
    assert message["error"]["code"] == "game_closed"


def test_sse_resync_meldet_abgelaufenes_spiel(test_app, monkeypatch) -> None:
    monkeypatch.setattr("app.routers.games.RESYNC_SECONDS", 0.05)
    game_id = uuid4()
    token = f"token-{game_id}"

    async def run() -> list[str]:
        from datetime import UTC, datetime, timedelta

        now = datetime.now(UTC)
        async with test_app.factory() as session:
            session.add(
                Game(
                    id=game_id,
                    result_token=token,
                    status="generating",
                    type="quiz_race",
                    title="T",
                    topic="T",
                    grade_level="K",
                    content_language="de",
                    ui_language="de",
                    question_count=2,
                    question_types=["single_choice"],
                    created_at=now,
                    expires_at=now + timedelta(days=1),
                )
            )
            await session.commit()

        stream = _event_stream(test_app.factory, game_id, None)
        names = [_event_name(await anext(stream))]

        async with test_app.factory() as session:
            game = await session.get(Game, game_id)
            assert game is not None
            game.expires_at = now - timedelta(minutes=1)
            await session.commit()

        async for raw in stream:
            names.append(_event_name(raw))
        return names

    assert asyncio.run(asyncio.wait_for(run(), timeout=3)) == ["snapshot", "error"]
