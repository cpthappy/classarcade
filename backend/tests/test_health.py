"""Health-Endpoints — der kleinste Test, der Deploy-Fehler früh zeigt."""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

from app.main import app


def test_live_ohne_datenbank() -> None:
    with TestClient(app) as client:
        response = client.get("/health/live")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "classarcade-api"


def test_ready_meldet_ausfall_wenn_db_fehlt(monkeypatch: pytest.MonkeyPatch) -> None:
    async def db_down() -> bool:
        return False

    monkeypatch.setattr("app.main.check_db", db_down)

    with TestClient(app) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "db": "down"}


@pytest.mark.skipif(
    not os.getenv("DATABASE_URL"),
    reason="keine DATABASE_URL gesetzt — DB-Test läuft in CI und in Compose",
)
def test_ready_mit_datenbank() -> None:
    with TestClient(app) as client:
        response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "up"}
