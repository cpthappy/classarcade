"""Datenbank-Check: ein 503 muss im Log erklärbar sein."""

from __future__ import annotations

import asyncio
import logging

import pytest

from app import db


def test_check_db_loggt_den_fehler(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def broken_engine():
        raise RuntimeError("keine Verbindung")

    monkeypatch.setattr(db, "get_engine", broken_engine)

    with caplog.at_level(logging.ERROR, logger="app.db"):
        assert asyncio.run(db.check_db()) is False

    assert "Datenbank nicht erreichbar" in caplog.text
    assert "keine Verbindung" in caplog.text
