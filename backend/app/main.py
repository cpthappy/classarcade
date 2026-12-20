"""FastAPI-Einstieg. Health-Endpoints (M1), Spiel-API (M2)."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import __version__
from app.config import get_settings
from app.db import check_db, dispose_engine, get_session_factory
from app.errors import (
    ApiError,
    api_error_handler,
    http_error_handler,
    validation_error_handler,
)
from app.middleware import RequestGuardMiddleware
from app.ratelimit import DailyBudget, RateLimiter, StreamLimiter
from app.routers import answers, escape_room, games, players, results, templates
from app.services.cleanup import CleanupService
from app.services.events import EventBus
from app.services.generation import GenerationService


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.settings = settings
    event_bus = EventBus()
    app.state.event_bus = event_bus
    app.state.generator = GenerationService(get_session_factory(), settings, event_bus)
    app.state.rate_limiter = RateLimiter()
    app.state.request_limiter = RateLimiter(window_seconds=60)
    app.state.stream_limiter = StreamLimiter()
    app.state.daily_budget = DailyBudget()
    app.state.daily_answers_budget = DailyBudget()
    cleanup = CleanupService(get_session_factory(), settings)
    cleanup_task = asyncio.create_task(cleanup.run_forever())
    yield
    cleanup_task.cancel()
    await asyncio.gather(cleanup_task, return_exceptions=True)
    await app.state.generator.shutdown()
    await dispose_engine()


app = FastAPI(
    title="Class Arcade API",
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(RequestGuardMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(ApiError, api_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(StarletteHTTPException, http_error_handler)

app.include_router(games.router)
app.include_router(answers.router)
app.include_router(escape_room.router)
app.include_router(players.router)
app.include_router(results.router)
app.include_router(templates.router)


@app.get("/health/live", tags=["health"])
async def live() -> dict[str, str]:
    """Läuft der Prozess? Keine Datenbank nötig."""
    return {"status": "ok", "service": "classarcade-api", "version": __version__}


@app.get("/health/ready", tags=["health"])
async def ready(response: Response) -> dict[str, str]:
    """Kann der Dienst arbeiten? Prüft die Datenbankverbindung."""
    db_up = await check_db()
    if not db_up:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "ok" if db_up else "degraded",
        "db": "up" if db_up else "down",
    }
