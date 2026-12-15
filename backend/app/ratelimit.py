"""Einfaches In-Memory-Rate-Limit (Sliding Window, eine Stunde).

Reicht für den MVP: ein Prozess, ein Server. Reset beim Neustart und keine
Verteilung über mehrere Instanzen — dokumentiert in ``docs/api.md`` §9.
"""

from __future__ import annotations

import time
from collections import deque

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
