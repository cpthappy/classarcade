"""Migrationen: Kette kompiliert offline zu Postgres SQL und enthält 0014."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config


def test_migration_0014_erzeugt_escape_room_tabellen(capsys) -> None:
    backend = Path(__file__).resolve().parents[1]
    config = Config()
    config.set_main_option("script_location", str(backend / "migrations"))

    command.upgrade(config, "head", sql=True)

    sql = capsys.readouterr().out
    assert "CREATE TABLE teams" in sql
    assert "CREATE TABLE team_progress" in sql
    assert "CREATE TABLE player_state" in sql
    assert "ADD COLUMN escape_mode VARCHAR(10)" in sql
    assert "ADD COLUMN team_size INTEGER" in sql
    assert "ADD COLUMN room_count INTEGER" in sql
    assert "ADD COLUMN rooms JSONB" in sql
    assert "ADD COLUMN escape_exit JSONB" in sql
    assert "room_attempts" in sql
    assert "secret VARCHAR(64)" in sql
    assert "uq_player_state_seat" in sql
    assert "version_num='0014'" in sql


def test_migration_0014_laesst_sich_zurueckrollen(capsys) -> None:
    backend = Path(__file__).resolve().parents[1]
    config = Config()
    config.set_main_option("script_location", str(backend / "migrations"))

    command.downgrade(config, "0014:0013", sql=True)

    sql = capsys.readouterr().out
    assert "DROP TABLE player_state" in sql
    assert "DROP TABLE team_progress" in sql
    assert "DROP TABLE teams" in sql
    assert "DROP COLUMN escape_exit" in sql
    assert "DROP COLUMN rooms" in sql
