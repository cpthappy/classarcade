"""Einfaches In-Memory-Rate-Limit (Sliding Window, eine Stunde).

Reicht für den MVP: ein Prozess, ein Server. Reset beim Neustart und keine
Verteilung über mehrere Instanzen — dokumentiert in ``docs/api.md`` §9.
"""

from __future__ import annotations

import time
from collections import deque
from datetime import UTC, date, datetime, timedelta

WINDOW_SECONDS = 3600
MAX_TRACKED_KEYS = 4096
PRUNE_INTERVAL_SECONDS = 60.0


class RateLimiter:
    def __init__(self, window_seconds: float = WINDOW_SECONDS) -> None:
        self._window = window_seconds
        self._hits: dict[str, deque[float]] = {}
        self._last_prune = time.monotonic()

    def allow(self, key: str, limit_per_hour: int) -> tuple[bool, int]:
        """Prüft und zählt einen Treffer. Liefert (erlaubt, retry_after_s)."""
        now = time.monotonic()
        if (
            key not in self._hits and len(self._hits) >= MAX_TRACKED_KEYS
        ) or now - self._last_prune >= PRUNE_INTERVAL_SECONDS:
            self._prune(now)
        window_start = now - self._window
        hits = self._hits.setdefault(key, deque())
        while hits and hits[0] <= window_start:
            hits.popleft()

        if len(hits) >= limit_per_hour:
            retry_after = max(1, int(self._window - (now - hits[0])))
            return False, retry_after

        hits.append(now)
        return True, 0

    def _prune(self, now: float) -> None:
        """Entfernt alte Schlüssel und deckelt die Tabelle hart (älteste zuerst)."""
        self._last_prune = now
        cutoff = now - self._window
        stale = [
            key
            for key, hits in self._hits.items()
            if not hits or hits[-1] <= cutoff
        ]
        for key in stale:
            del self._hits[key]
        excess = len(self._hits) - (MAX_TRACKED_KEYS - 1)
        if excess > 0:
            oldest = sorted(self._hits, key=lambda key: self._hits[key][-1])[:excess]
            for key in oldest:
                del self._hits[key]


class StreamLimiter:
    """Begrenzt gleichzeitige SSE-Verbindungen pro IP und global."""

    def __init__(self) -> None:
        self._per_ip: dict[str, int] = {}
        self._total = 0

    def acquire(self, ip: str, per_ip_limit: int, global_limit: int) -> bool:
        if self._total >= global_limit:
            return False
        if self._per_ip.get(ip, 0) >= per_ip_limit:
            return False
        self._total += 1
        self._per_ip[ip] = self._per_ip.get(ip, 0) + 1
        return True

    def release(self, ip: str) -> None:
        remaining = self._per_ip.get(ip, 0) - 1
        if remaining <= 0:
            self._per_ip.pop(ip, None)
        else:
            self._per_ip[ip] = remaining
        self._total = max(0, self._total - 1)

    @property
    def total(self) -> int:
        return self._total

    def active_for(self, ip: str) -> int:
        return self._per_ip.get(ip, 0)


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
