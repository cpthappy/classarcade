"""Einfaches In-Memory-Rate-Limit (Sliding Window, eine Stunde).

Reicht für den MVP: ein Prozess, ein Server. Reset beim Neustart und keine
Verteilung über mehrere Instanzen — dokumentiert in ``docs/api.md`` §9.
"""

from __future__ import annotations

import time
from collections import deque
from datetime import UTC, date, datetime, timedelta

WINDOW_SECONDS = 3600


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}

    def allow(self, key: str, limit_per_hour: int) -> tuple[bool, int]:
        """Prüft und zählt einen Treffer. Liefert (erlaubt, retry_after_s)."""
        now = time.monotonic()
        window_start = now - WINDOW_SECONDS
        hits = self._hits.setdefault(key, deque())
        while hits and hits[0] <= window_start:
            hits.popleft()

        if len(hits) >= limit_per_hour:
            retry_after = max(1, int(WINDOW_SECONDS - (now - hits[0])))
            return False, retry_after

        hits.append(now)
        return True, 0


def seconds_until_midnight_utc() -> int:
    now = datetime.now(UTC)
    midnight = (now + timedelta(days=1)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    return max(1, int((midnight - now).total_seconds()))


class DailyBudget:
    """Globales Tagesbudget — schützt vor verteilten Angriffen (siehe #32)."""

    def __init__(self) -> None:
        self._day: date | None = None
        self._used = 0

    def allow(self, limit: int) -> tuple[bool, int]:
        # Gleiche Zeitzone wie der Retry-After: UTC, nicht die lokale des Containers.
        today = datetime.now(UTC).date()
        if self._day != today:
            self._day, self._used = today, 0
        if self._used >= limit:
            return False, seconds_until_midnight_utc()
        self._used += 1
        return True, 0
