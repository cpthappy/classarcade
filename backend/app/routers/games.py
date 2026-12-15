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
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings, get_settings
from app.db import get_session, get_session_factory_dep
from app.deps import (
    client_ip,
    get_daily_budget,
    get_generator,
    get_rate_limiter,
    load_game,
    require_result_token,
    require_result_token_for_close,
)
from app.errors import ApiError
from app.models import Game, GameQuestion
from app.ratelimit import DailyBudget, RateLimiter
from app.services.generation import GenerationService
from app.services.sources import (
    MAX_UPLOAD_BYTES,
    SourceError,
    SourceMaterial,
    extract_upload,
    extract_url,
    extract_youtube,
)
from app.views import full_view, questions_from_rows, snapshot, utc
from schemas.api import CloseResponse, GameCreate, GameCreated, RegenerateResponse
from schemas.game import QuizQuestion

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
    topic: str = Form(..., min_length=3, max_length=200),
    grade_level: str = Form(..., min_length=1, max_length=50),
    question_count: int = Form(5, ge=1, le=10),
    content_language: str = Form("de"),
    ui_language: str = Form("de"),
    difficulty: str = Form("medium"),
    question_types: str = Form("single_choice"),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    generator: GenerationService = Depends(get_generator),
    limiter: RateLimiter = Depends(get_rate_limiter),
    budget: DailyBudget = Depends(get_daily_budget),
) -> GameCreated:
    try:
        payload = GameCreate(
            topic=topic,
            grade_level=grade_level,
            question_count=question_count,
            content_language=content_language,
            ui_language=ui_language,
            difficulty=difficulty,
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
    game = Game(
        id=uuid4(),
        result_token=secrets.token_urlsafe(32),
        status="generating",
        type="quiz_race",
        title=payload.topic,
        topic=payload.topic,
        grade_level=payload.grade_level,
        content_language=payload.content_language,
        ui_language=payload.ui_language,
        question_count=payload.question_count,
        difficulty=payload.difficulty,
        question_types=list(payload.question_types),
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
        status="generating",
        result_token=game.result_token,
        expected_question_count=game.question_count,
        difficulty=game.difficulty or "medium",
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
) -> CloseResponse:
    if game.closed_at is None:
        game.closed_at = datetime.now(UTC)
        await session.commit()
    return CloseResponse(
        game_id=game.id,
        status="closed",
        closed_at=utc(game.closed_at),
    )


@router.get("/games/{game_id}/play")
async def play(game_id: UUID, session: AsyncSession = Depends(get_session)) -> dict:
    game = await load_game(session, game_id)
    return snapshot(game, questions_from_rows(await _questions(session, game.id)))


def _sse(event: str, data: str, event_id: int | None = None) -> str:
    lines = [f"event: {event}"]
    if event_id is not None:
        lines.append(f"id: {event_id}")
    lines.append(f"data: {data}")
    return "\n".join(lines) + "\n\n"


def _fingerprint(question: QuizQuestion) -> str:
    """Erkennt auch eine neu erzeugte Frage unter derselben Ordinalzahl."""
    payload = question.model_dump(mode="json", exclude={"ordinal"})
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


async def _event_stream(
    session_factory: async_sessionmaker[AsyncSession],
    game_id: UUID,
) -> AsyncIterator[str]:
    seen: dict[int, str] = {}
    first = True
    last_status: str | None = None
    heartbeat = time.monotonic()

    while True:
        async with session_factory() as session:
            game = await session.get(Game, game_id)
            if game is None:
                return
            rows = await _questions(session, game_id)
        questions = questions_from_rows(rows)

        if first:
            yield _sse("snapshot", json.dumps(snapshot(game, questions)))
            seen = {question.ordinal: _fingerprint(question) for question in questions}
            first = False
        else:
            for question in questions:
                fingerprint = _fingerprint(question)
                if seen.get(question.ordinal) == fingerprint:
                    continue
                yield _sse(
                    "question",
                    question.to_public().model_dump_json(),
                    event_id=question.ordinal,
                )
                seen[question.ordinal] = fingerprint

        if game.status != last_status:
            if last_status is not None:
                yield _sse(
                    "status",
                    json.dumps(
                        {
                            "status": game.status,
                            "expected_question_count": game.question_count,
                        }
                    ),
                )
            last_status = game.status

        if game.status in FINAL_STATUSES:
            yield _sse("done", json.dumps({"status": game.status}))
            return

        if time.monotonic() - heartbeat >= 15:
            yield ": ping\n\n"
            heartbeat = time.monotonic()

        await asyncio.sleep(0.5)


@router.get("/games/{game_id}/events")
async def events(
    game_id: UUID,
    session_factory: async_sessionmaker[AsyncSession] = Depends(get_session_factory_dep),
) -> StreamingResponse:
    # Kurzlebige Session: sie darf nicht über die ganze Streamdauer offen bleiben.
    async with session_factory() as session:
        await load_game(session, game_id)
    return StreamingResponse(
        _event_stream(session_factory, game_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/games/{game_id}")
async def full(
    game: Game = Depends(require_result_token),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return full_view(game, questions_from_rows(await _questions(session, game.id)))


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
) -> RegenerateResponse:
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

    if not generator.regenerate(game.id, ordinal):
        raise ApiError(409, "game_not_ready", "Die Frage wird bereits neu erzeugt.")

    return RegenerateResponse(ordinal=ordinal, status="generating")
