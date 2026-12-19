"""Verfalls-Job: löscht Spiele und Antworten nach Ablauf (``docs/api.md`` §5, #15)."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.models import Answer, Game, GamePlayer, GameQuestion

logger = logging.getLogger(__name__)


class CleanupService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings

    async def delete_expired(self, now: datetime | None = None) -> int:
        """Löscht alles, was älter als ``expires_at`` ist. Liefert die Zahl der Zeilen."""
        moment = now or datetime.now(UTC)
        async with self._session_factory() as session:
            expired_games = select(Game.id).where(Game.expires_at < moment)
            answers = await session.execute(
                delete(Answer).where(Answer.game_id.in_(expired_games))
            )
            questions = await session.execute(
                delete(GameQuestion).where(GameQuestion.game_id.in_(expired_games))
            )
            players = await session.execute(
                delete(GamePlayer).where(GamePlayer.game_id.in_(expired_games))
            )
            games = await session.execute(
                delete(Game).where(Game.expires_at < moment)
            )
            await session.commit()
            return (
                (answers.rowcount or 0)
                + (questions.rowcount or 0)
                + (players.rowcount or 0)
                + (games.rowcount or 0)
            )

    async def run_forever(self) -> None:
        while True:
            try:
                deleted = await self.delete_expired()
                if deleted:
                    logger.info("Verfalls-Job: %s Zeilen gelöscht", deleted)
            except Exception:
                logger.exception("Verfalls-Job fehlgeschlagen")
            await asyncio.sleep(self._settings.cleanup_interval_seconds)
