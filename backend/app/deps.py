"""Dependencies: Spiel laden, Token prüfen, Generator holen."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime
from uuid import UUID

from fastapi import Depends, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.errors import ApiError
from app.models import Game
from app.ratelimit import DailyBudget, RateLimiter
from app.services.generation import GenerationService

MESSAGES = {
    "game_not_found": "Dieses Spiel gibt es nicht.",
    "game_expired": "Dieses Spiel ist nicht mehr verfügbar.",
    "invalid_token": "Der Zugang ist ungültig.",
}


def client_ip(request: Request) -> str:
    """Hinter Caddy liegt die echte Adresse in X-Forwarded-For."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def get_rate_limiter(request: Request) -> RateLimiter:
    return request.app.state.rate_limiter


def get_daily_budget(request: Request) -> DailyBudget:
    return request.app.state.daily_budget


def is_expired(game: Game, now: datetime | None = None) -> bool:
    expires_at = game.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    return expires_at <= (now or datetime.now(UTC))


async def load_game(session: AsyncSession, game_id: UUID) -> Game:
    game = await session.get(Game, game_id)
    if game is None:
        raise ApiError(404, "game_not_found", MESSAGES["game_not_found"])
    if is_expired(game):
        raise ApiError(410, "game_expired", MESSAGES["game_expired"])
    return game


def _bearer_token(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise ApiError(401, "invalid_token", MESSAGES["invalid_token"])
    token = authorization[7:].strip()
    if not token:
        raise ApiError(401, "invalid_token", MESSAGES["invalid_token"])
    return token


async def require_result_token(
    game_id: UUID,
    authorization: str | None = Header(default=None),
    session: AsyncSession = Depends(get_session),
) -> Game:
    game = await load_game(session, game_id)
    token = _bearer_token(authorization)
    if not secrets.compare_digest(
        token.encode("utf-8"), game.result_token.encode("utf-8")
    ):
        raise ApiError(401, "invalid_token", MESSAGES["invalid_token"])
    return game


def get_generator(request: Request) -> GenerationService:
    return request.app.state.generator
