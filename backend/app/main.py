"""FastAPI-Einstieg. Für M1 nur Health-Endpoints — die Spiel-Endpoints kommen mit M2."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Response, status
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.config import get_settings
from app.db import check_db, dispose_engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await dispose_engine()


app = FastAPI(
    title="Class Arcade API",
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)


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
