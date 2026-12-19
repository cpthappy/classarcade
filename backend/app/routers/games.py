"""Spiel-Endpunkte laut ``docs/api.md`` §4.1–§4.5. Router ohne ``/api``-Präfix."""

from __future__ import annotations

import asyncio
import hashlib
import json
import secrets
import time
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings, get_settings
from app.db import get_session, get_session_factory_dep
from app.deps import (
    client_ip,
    get_daily_budget,
    get_event_bus,
    get_generator,
    get_rate_limiter,
    get_stream_limiter,
    load_game,
    load_game_with_questions,
    require_result_token,
    require_result_token_for_close,
    require_result_token_with_questions,
)
from app.errors import ApiError
from app.models import Answer, Game, GamePlayer, GameQuestion, QuestionImage
from app.ratelimit import DailyBudget, RateLimiter, StreamLimiter
from app.services.events import EventBus
from app.services.generation import PASSAGE_MAX_CHARS, GenerationService
from app.services.images import MAX_IMAGE_BYTES, detect_image_type
from app.services.sources import (
    MAX_UPLOAD_BYTES,
    SourceError,
    SourceMaterial,
    extract_upload,
    extract_url,
    extract_youtube,
)
from app.views import full_view, questions_from_rows, snapshot, utc
from schemas.api import (
    CloseResponse,
    GameCreate,
    GameCreated,
    QuestionImageResponse,
    RegenerateResponse,
)
from schemas.game import Passage, QuizQuestion

router = APIRouter(tags=["games"])

EXPIRY_DAYS = 7
FINAL_STATUSES = {"ready", "partial", "failed"}


@router.post("/games", status_code=201, response_model=GameCreated)
async def create_game(
    payload: GameCreate,
    response: Response,
    request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    generator: GenerationService = Depends(get_generator),
    limiter: RateLimiter = Depends(get_rate_limiter),
    budget: DailyBudget = Depends(get_daily_budget),
) -> GameCreated:
    _check_limits(request, settings, limiter, budget)

    source: SourceMaterial | None = None
    if payload.source is not None:
        try:
            if payload.source.type == "youtube":
                source = await extract_youtube(payload.source.url)
            else:
                source = await extract_url(payload.source.url)
        except SourceError as exc:
            raise ApiError(exc.status_code, exc.code, str(exc)) from exc

    return await _create_game_record(
        payload, source, response, session, generator
    )


@router.post("/games/upload", status_code=201, response_model=GameCreated)
async def create_game_from_upload(
    response: Response,
    request: Request,
    file: UploadFile = File(...),
    type: str = Form("quiz_race"),
    topic: str = Form(..., min_length=3, max_length=200),
    grade_level: str = Form(..., min_length=1, max_length=50),
    question_count: int = Form(5, ge=1, le=10),
    content_language: str = Form("de"),
    ui_language: str = Form("de"),
    difficulty: str = Form("medium"),
    compact: bool = Form(False),
    stimulus: bool = Form(False),
    feedback: str = Form("immediate"),
    time_limit_seconds: int = Form(20, ge=5, le=120),
    question_types: str = Form("single_choice"),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    generator: GenerationService = Depends(get_generator),
    limiter: RateLimiter = Depends(get_rate_limiter),
    budget: DailyBudget = Depends(get_daily_budget),
) -> GameCreated:
    try:
        payload = GameCreate(
            type=type,
            topic=topic,
            grade_level=grade_level,
            question_count=question_count,
            content_language=content_language,
            ui_language=ui_language,
            difficulty=difficulty,
            compact=compact,
            stimulus=stimulus,
            feedback=feedback,
            time_limit_seconds=time_limit_seconds,
            question_types=[
                value.strip() for value in question_types.split(",") if value.strip()
            ],
        )
    except ValidationError as exc:
        raise ApiError(422, "validation_error", "Die Anfrage ist ungültig.") from exc

    _check_limits(request, settings, limiter, budget)

    data = await file.read(MAX_UPLOAD_BYTES + 1)
    try:
        source = extract_upload(file.filename or "", file.content_type or "", data)
    except SourceError as exc:
        raise ApiError(exc.status_code, exc.code, str(exc)) from exc

    return await _create_game_record(
        payload, source, response, session, generator
    )


def _check_limits(
    request: Request,
    settings: Settings,
    limiter: RateLimiter,
    budget: DailyBudget,
) -> None:
    if not settings.fireworks_api_key:
        raise ApiError(
            503,
            "upstream_unavailable",
            "Die Generierung ist noch nicht konfiguriert.",
        )

    allowed, retry_after = limiter.allow(
        f"games:{client_ip(request)}", settings.rate_limit_games_per_hour
    )
    if not allowed:
        raise ApiError(
            429,
            "rate_limited",
            "Zu viele Spiele in kurzer Zeit. Bitte später erneut versuchen.",
            headers={"Retry-After": str(retry_after)},
        )

    allowed, retry_after = budget.allow(settings.budget_games_per_day)
    if not allowed:
        raise ApiError(
            429,
            "rate_limited",
            "Das Tagesbudget für neue Spiele ist erreicht.",
            headers={"Retry-After": str(retry_after)},
        )


async def _create_game_record(
    payload: GameCreate,
    source: SourceMaterial | None,
    response: Response,
    session: AsyncSession,
    generator: GenerationService,
) -> GameCreated:
    now = datetime.now(UTC)
    passages: list[dict] = []
    if payload.stimulus and source is not None:
        passages = [
            Passage(
                id="p1",
                title=payload.topic[:120],
                text=source.text[:PASSAGE_MAX_CHARS],
                format="plain",
            ).model_dump(mode="json")
        ]
    question_count = payload.question_count
    if payload.type == "escape_room" and payload.mode == "team":
        question_count = payload.room_count * (payload.team_size or 2)
    game = Game(
        id=uuid4(),
        result_token=secrets.token_urlsafe(32),
        status="generating",
        type=payload.type,
        title=payload.topic,
        topic=payload.topic,
        grade_level=payload.grade_level,
        content_language=payload.content_language,
        ui_language=payload.ui_language,
        question_count=question_count,
        difficulty=payload.difficulty,
        compact=payload.compact,
        stimulus=payload.stimulus,
        feedback=payload.feedback,
        passages=passages or None,
        time_limit_seconds=payload.time_limit_seconds,
        question_types=(
            list(payload.question_types)
            if payload.type in {"quiz_race", "escape_room"}
            else None
        ),
        escape_mode=payload.mode if payload.type == "escape_room" else None,
        team_size=(
            payload.team_size
            if payload.type == "escape_room" and payload.mode == "team"
            else None
        ),
        room_count=payload.room_count if payload.type == "escape_room" else None,
        source_text=source.text if source else None,
        source_kind=source.kind if source else None,
        created_at=now,
        expires_at=now + timedelta(days=EXPIRY_DAYS),
    )
    session.add(game)
    await session.commit()
    generator.start(game.id)

    response.headers["Location"] = f"/api/games/{game.id}/play"
    return GameCreated(
        game_id=game.id,
        type=game.type,
        status="generating",
        result_token=game.result_token,
        expected_question_count=game.question_count,
        difficulty=game.difficulty or "medium",
        compact=bool(game.compact),
        stimulus=bool(game.stimulus),
        feedback=game.feedback or "immediate",
        time_limit_seconds=game.time_limit_seconds or 20,
        created_at=game.created_at,
        expires_at=game.expires_at,
    )


async def _questions(session: AsyncSession, game_id: UUID) -> list[GameQuestion]:
    rows = (
        await session.execute(
            select(GameQuestion)
            .where(GameQuestion.game_id == game_id)
            .order_by(GameQuestion.ordinal)
        )
    ).scalars().all()
    return list(rows)


@router.post("/games/{game_id}/close", response_model=CloseResponse)
async def close_game(
    game: Game = Depends(require_result_token_for_close),
    session: AsyncSession = Depends(get_session),
    bus: EventBus = Depends(get_event_bus),
) -> CloseResponse:
    if game.closed_at is None:
        game.closed_at = datetime.now(UTC)
        if game.feedback == "end":
            # Offene Probeklausur-Teilnahmen gelten mit dem Schließen als abgegeben.
            await session.execute(
                update(GamePlayer)
                .where(
                    GamePlayer.game_id == game.id,
                    GamePlayer.finished_at.is_(None),
                )
                .values(finished_at=game.closed_at)
            )
            participants = (
                await session.execute(
                    select(Answer.player_id, Answer.player_name)
                    .where(Answer.game_id == game.id)
                    .distinct()
                    .order_by(Answer.player_id, Answer.player_name)
                )
            ).all()
            known = set(
                (
                    await session.execute(
                        select(GamePlayer.player_id).where(GamePlayer.game_id == game.id)
                    )
                ).scalars()
            )
            for player_id, player_name in participants:
                if player_id not in known:
                    known.add(player_id)
                    session.add(
                        GamePlayer(
                            game_id=game.id,
                            player_id=player_id,
                            player_name=player_name,
                            finished_at=game.closed_at,
                        )
                    )
        await session.commit()
        bus.publish(
            game.id,
            {
                "type": "error",
                "error": {
                    "code": "game_closed",
                    "message": "Dieses Spiel wurde beendet.",
                },
            },
        )
    return CloseResponse(
        game_id=game.id,
        status="closed",
        closed_at=utc(game.closed_at),
    )


@router.post(
    "/games/{game_id}/questions/{ordinal}/image",
    response_model=QuestionImageResponse,
)
async def upload_question_image(
    game_id: UUID,
    ordinal: int,
    file: UploadFile = File(...),
    alt_text: str | None = Form(None, max_length=300),
    game: Game = Depends(require_result_token),
    session: AsyncSession = Depends(get_session),
) -> QuestionImageResponse:
    if game.type != "quiz_race":
        raise ApiError(404, "question_not_found", "Diese Frage gibt es nicht.")
    if ordinal < 1 or ordinal > game.question_count:
        raise ApiError(404, "question_not_found", "Diese Frage gibt es nicht.")
    row = await session.get(GameQuestion, (game.id, ordinal))
    if row is None:
        if game.status in FINAL_STATUSES:
            raise ApiError(404, "question_not_found", "Diese Frage gibt es nicht.")
        raise ApiError(
            409, "game_not_ready", "Diese Frage wird noch erzeugt."
        )
    data = await file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise ApiError(
            413, "image_too_large", "Das Bild ist zu groß (maximal 2 MB)."
        )
    content_type = detect_image_type(data)
    if content_type is None:
        raise ApiError(
            422,
            "image_invalid",
            "Nur JPEG, PNG oder WebP werden unterstützt.",
        )
    image_url = f"/api/media/questions/{game.id}/{ordinal}?v={uuid4().hex[:8]}"

    def apply_payload() -> None:
        question = QuizQuestion.model_validate(row.payload)
        row.payload = question.model_copy(
            update={"image_url": image_url, "image_alt": alt_text or None}
        ).model_dump(mode="json")

    def apply_image(image: QuestionImage | None) -> None:
        if image is None:
            session.add(
                QuestionImage(
                    game_id=game.id,
                    ordinal=ordinal,
                    content_type=content_type,
                    data=data,
                    alt_text=alt_text or None,
                )
            )
        else:
            image.content_type = content_type
            image.data = data
            image.alt_text = alt_text or None
            image.updated_at = datetime.now(UTC)

    apply_payload()
    apply_image(await session.get(QuestionImage, (game.id, ordinal)))
    try:
        await session.commit()
    except IntegrityError:
        # Zwei parallele Uploads: der zweite aktualisiert die gewonnene Zeile.
        await session.rollback()
        row = await session.get(GameQuestion, (game.id, ordinal))
        if row is None:
            raise ApiError(404, "question_not_found", "Diese Frage gibt es nicht.") from None
        apply_payload()
        apply_image(await session.get(QuestionImage, (game.id, ordinal)))
        await session.commit()
    return QuestionImageResponse(
        game_id=game.id,
        ordinal=ordinal,
        image_url=image_url,
        content_type=content_type,
        size_bytes=len(data),
        alt_text=alt_text or None,
    )


@router.get("/media/questions/{game_id}/{ordinal}")
async def question_image(
    game_id: UUID,
    ordinal: int,
    session: AsyncSession = Depends(get_session),
) -> Response:
    await load_game(session, game_id)
    image = await session.get(QuestionImage, (game_id, ordinal))
    if image is None:
        raise ApiError(404, "image_not_found", "Dieses Bild gibt es nicht.")
    return Response(
        content=image.data,
        media_type=image.content_type,
        headers={
            "Cache-Control": "private, max-age=3600",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/games/{game_id}/play")
async def play(game_id: UUID, session: AsyncSession = Depends(get_session)) -> Response:
    game = await load_game_with_questions(session, game_id)
    body = snapshot(game, questions_from_rows(list(game.questions)))
    return Response(content=json.dumps(body, ensure_ascii=False), media_type="application/json")


def _sse(event: str, data: str, event_id: int | None = None) -> str:
    lines = [f"event: {event}"]
    if event_id is not None:
        lines.append(f"id: {event_id}")
    lines.append(f"data: {data}")
    return "\n".join(lines) + "\n\n"


RESYNC_SECONDS = 5.0
HEARTBEAT_SECONDS = 15.0


def _hash_public(data: dict) -> str:
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def _fingerprint(question: QuizQuestion, game_id: UUID) -> str:
    """Erkennt auch eine neu erzeugte Frage unter derselben Ordinalzahl."""
    return _hash_public(question.to_public(game_id).model_dump(mode="json"))


def _question_event(question: QuizQuestion, game_id: UUID) -> str:
    return _sse(
        "question",
        question.to_public(game_id).model_dump_json(),
        event_id=question.ordinal,
    )


async def _event_stream(
    session_factory: async_sessionmaker[AsyncSession],
    game_id: UUID,
    bus: EventBus | None = None,
    max_seconds: float = 300.0,
) -> AsyncIterator[str]:
    queue = bus.subscribe(game_id) if bus is not None else None
    deadline = time.monotonic() + max_seconds
    seen: dict[int, str] = {}
    try:
        async with session_factory() as session:
            try:
                game = await load_game_with_questions(session, game_id)
            except ApiError as exc:
                yield _sse(
                    "error",
                    json.dumps(
                        {
                            "error": {
                                "code": exc.code,
                                "message": exc.message,
                            }
                        }
                    ),
                )
                return
            questions = questions_from_rows(list(game.questions))
        yield _sse("snapshot", json.dumps(snapshot(game, questions)))
        seen = {
            question.ordinal: _fingerprint(question, game_id) for question in questions
        }
        last_status: str | None = game.status
        if game.status in FINAL_STATUSES:
            yield _sse("done", json.dumps({"status": game.status}))
            return

        next_resync = time.monotonic() + RESYNC_SECONDS
        heartbeat = time.monotonic()

        while True:
            now = time.monotonic()
            if now >= deadline:
                return
            message: dict | None = None
            if queue is not None:
                wait = max(
                    0.0,
                    min(next_resync, heartbeat + HEARTBEAT_SECONDS, deadline) - now,
                )
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=wait)
                except TimeoutError:
                    message = None
            else:
                wait = max(
                    0.0,
                    min(next_resync, heartbeat + HEARTBEAT_SECONDS, deadline) - now,
                )
                await asyncio.sleep(wait)

            if message is not None:
                kind = message.get("type")
                if kind == "question":
                    data = message["question"]
                    ordinal = int(data["ordinal"])
                    fingerprint = _hash_public(data)
                    if seen.get(ordinal) != fingerprint:
                        seen[ordinal] = fingerprint
                        yield _sse_question(data, ordinal)
                elif kind == "status":
                    status = message["status"]
                    if status != last_status:
                        last_status = status
                        yield _sse(
                            "status",
                            json.dumps(
                                {
                                    "status": status,
                                    "expected_question_count": message.get(
                                        "expected_question_count", 0
                                    ),
                                }
                            ),
                        )
                elif kind == "done":
                    status = message.get("status", last_status)
                    if status != last_status:
                        last_status = status
                        yield _sse(
                            "status",
                            json.dumps(
                                {
                                    "status": status,
                                    "expected_question_count": message.get(
                                        "expected_question_count", 0
                                    ),
                                }
                            ),
                        )
                    yield _sse("done", json.dumps({"status": status}))
                    return
                elif kind == "error":
                    yield _sse("error", json.dumps({"error": message["error"]}))
                    return
                continue

            now = time.monotonic()
            if now >= heartbeat + HEARTBEAT_SECONDS:
                yield ": ping\n\n"
                heartbeat = now

            if now >= next_resync:
                # Fallback: verpasste Ereignisse oder Änderungen aus anderem Kontext.
                async with session_factory() as session:
                    try:
                        game = await load_game_with_questions(session, game_id)
                    except ApiError as exc:
                        yield _sse(
                            "error",
                            json.dumps(
                                {
                                    "error": {
                                        "code": exc.code,
                                        "message": exc.message,
                                    }
                                }
                            ),
                        )
                        return
                    questions = questions_from_rows(list(game.questions))
                for question in questions:
                    fingerprint = _fingerprint(question, game_id)
                    if seen.get(question.ordinal) == fingerprint:
                        continue
                    seen[question.ordinal] = fingerprint
                    yield _question_event(question, game_id)
                if game.status != last_status:
                    last_status = game.status
                    yield _sse(
                        "status",
                        json.dumps(
                            {
                                "status": game.status,
                                "expected_question_count": game.question_count,
                            }
                        ),
                    )
                if game.status in FINAL_STATUSES:
                    yield _sse("done", json.dumps({"status": game.status}))
                    return
                next_resync = time.monotonic() + RESYNC_SECONDS
    finally:
        if bus is not None and queue is not None:
            bus.unsubscribe(game_id, queue)


def _sse_question(data: dict, ordinal: int) -> str:
    return _sse("question", json.dumps(data, ensure_ascii=False), event_id=ordinal)


@router.get("/games/{game_id}/events")
async def events(
    game_id: UUID,
    request: Request,
    session_factory: async_sessionmaker[AsyncSession] = Depends(get_session_factory_dep),
    bus: EventBus = Depends(get_event_bus),
    settings: Settings = Depends(get_settings),
    streams: StreamLimiter = Depends(get_stream_limiter),
) -> StreamingResponse:
    # Kurzlebige Session: sie darf nicht über die ganze Streamdauer offen bleiben.
    async with session_factory() as session:
        await load_game(session, game_id)

    ip = client_ip(request)
    if not streams.acquire(
        ip,
        settings.rate_limit_sse_streams_per_ip,
        settings.rate_limit_sse_streams_global,
    ):
        raise ApiError(
            429,
            "rate_limited",
            "Zu viele offene Streams. Bitte kurz warten.",
            headers={"Retry-After": "5"},
        )

    async def guarded() -> AsyncIterator[str]:
        try:
            async for chunk in _event_stream(
                session_factory, game_id, bus, settings.sse_max_stream_seconds
            ):
                yield chunk
        finally:
            streams.release(ip)

    return StreamingResponse(
        guarded(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/games/{game_id}")
async def full(
    game: Game = Depends(require_result_token_with_questions),
) -> Response:
    body = full_view(game, questions_from_rows(list(game.questions)))
    return Response(content=json.dumps(body, ensure_ascii=False), media_type="application/json")


@router.post(
    "/games/{game_id}/questions/{ordinal}/regenerate",
    status_code=202,
    response_model=RegenerateResponse,
)
async def regenerate(
    game_id: UUID,
    ordinal: int,
    request: Request,
    game: Game = Depends(require_result_token),
    session: AsyncSession = Depends(get_session),
    generator: GenerationService = Depends(get_generator),
    limiter: RateLimiter = Depends(get_rate_limiter),
    settings: Settings = Depends(get_settings),
    bus: EventBus = Depends(get_event_bus),
) -> RegenerateResponse:
    if game.type != "quiz_race":
        raise ApiError(404, "question_not_found", "Diese Frage gibt es nicht.")
    if ordinal < 1 or ordinal > game.question_count:
        raise ApiError(404, "question_not_found", "Diese Frage gibt es nicht.")

    allowed, retry_after = limiter.allow(
        f"regen:{game.result_token}", settings.rate_limit_regenerate_per_hour
    )
    if not allowed:
        raise ApiError(
            429,
            "rate_limited",
            "Zu viele Neuversuche in kurzer Zeit. Bitte später erneut versuchen.",
            headers={"Retry-After": str(retry_after)},
        )

    # Status zuerst festschreiben, dann den Task starten.
    game.status = "generating"
    await session.commit()
    bus.publish(
        game.id,
        {
            "type": "status",
            "status": "generating",
            "expected_question_count": game.question_count,
        },
    )

    if not generator.regenerate(game.id, ordinal):
        raise ApiError(409, "game_not_ready", "Die Frage wird bereits neu erzeugt.")

    return RegenerateResponse(ordinal=ordinal, status="generating")
