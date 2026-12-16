"""Dependencies: Spiel laden, Token prüfen, Generator holen."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime
from uuid import UUID

from fastapi import Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.clientip import resolve_client_ip
from app.db import get_session
from app.errors import ApiError
from app.models import Game
from app.ratelimit import DailyBudget, RateLimiter, StreamLimiter
from app.services.events import EventBus
from app.services.generation import GenerationService

MESSAGES = {
    "game_not_found": "Dieses Spiel gibt es nicht.",
    "game_expired": "Dieses Spiel ist nicht mehr verfügbar.",
    "game_closed": "Dieses Spiel wurde beendet.",
    "invalid_token": "Der Zugang ist ungültig.",
}


def client_ip(request: Request) -> str:
    """Hinter Caddy liegt die echte Adresse im letzten X-Forwarded-For-Eintrag."""
    return resolve_client_ip(
        request.headers.get("x-forwarded-for"),
        request.client.host if request.client else None,
    )


def get_rate_limiter(request: Request) -> RateLimiter:
    return request.app.state.rate_limiter


def get_daily_budget(request: Request) -> DailyBudget:
    return request.app.state.daily_budget


def get_daily_answers_budget(request: Request) -> DailyBudget:
    return request.app.state.daily_answers_budget


def get_stream_limiter(request: Request) -> StreamLimiter:
    return request.app.state.stream_limiter


def get_event_bus(request: Request) -> EventBus:
    return request.app.state.event_bus


def is_expired(game: Game, now: datetime | None = None) -> bool:
    expires_at = game.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    return expires_at <= (now or datetime.now(UTC))


def is_closed(game: Game) -> bool:
    return game.closed_at is not None


def _ensure_usable(game: Game) -> None:
    if is_expired(game):
        raise ApiError(410, "game_expired", MESSAGES["game_expired"])
    if is_closed(game):
        raise ApiError(410, "game_closed", MESSAGES["game_closed"])


async def load_game(session: AsyncSession, game_id: UUID, *, allow_closed: bool = False) -> Game:
    game = await session.get(Game, game_id)
    if game is None:
        raise ApiError(404, "game_not_found", MESSAGES["game_not_found"])
    if allow_closed:
        if is_expired(game):
            raise ApiError(410, "game_expired", MESSAGES["game_expired"])
    else:
        _ensure_usable(game)
    return game


async def load_game_with_questions(
    session: AsyncSession, game_id: UUID, *, allow_closed: bool = False
) -> Game:
    """Spiel samt Fragen in einer Query (JOIN) — für Snapshot, Vollansicht, SSE."""
    result = await session.execute(
        select(Game)
        .options(joinedload(Game.questions))
        .where(Game.id == game_id)
    )
    game = result.unique().scalar_one_or_none()
    if game is None:
        raise ApiError(404, "game_not_found", MESSAGES["game_not_found"])
    if allow_closed:
        if is_expired(game):
            raise ApiError(410, "game_expired", MESSAGES["game_expired"])
    else:
        _ensure_usable(game)
    return game


def _bearer_token(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise ApiError(401, "invalid_token", MESSAGES["invalid_token"])
    token = authorization[7:].strip()
    if not token:
        raise ApiError(401, "invalid_token", MESSAGES["invalid_token"])
    return token


async def _require_token(
    game_id: UUID,
    authorization: str | None,
    session: AsyncSession,
    *,
    allow_closed: bool = False,
    with_questions: bool = False,
) -> Game:
    if with_questions:
        game = await load_game_with_questions(session, game_id, allow_closed=allow_closed)
    else:
        game = await load_game(session, game_id, allow_closed=allow_closed)
    token = _bearer_token(authorization)
    if not secrets.compare_digest(
        token.encode("utf-8"), game.result_token.encode("utf-8")
    ):
        raise ApiError(401, "invalid_token", MESSAGES["invalid_token"])
    return game


async def require_result_token(
    game_id: UUID,
    authorization: str | None = Header(default=None),
    session: AsyncSession = Depends(get_session),
) -> Game:
    return await _require_token(game_id, authorization, session)


async def require_result_token_for_close(
    game_id: UUID,
    authorization: str | None = Header(default=None),
    session: AsyncSession = Depends(get_session),
) -> Game:
    return await _require_token(game_id, authorization, session, allow_closed=True)


async def require_result_token_with_questions(
    game_id: UUID,
    authorization: str | None = Header(default=None),
    session: AsyncSession = Depends(get_session),
) -> Game:
    return await _require_token(game_id, authorization, session, with_questions=True)


def get_generator(request: Request) -> GenerationService:
    return request.app.state.generator
