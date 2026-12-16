"""In-Process-Event-Bus für SSE.

Ein Prozess, ein Worker: Abonnenten bekommen Ereignisse direkt aus der
Generierung, statt alle 0,5 s die Datenbank zu fragen. Der Stream behält einen
periodischen Resync als Fallback (z. B. bei verpassten Ereignissen).
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from uuid import UUID


class EventBus:
    def __init__(self, max_queue: int = 100) -> None:
        self._subscribers: dict[UUID, set[asyncio.Queue[dict]]] = defaultdict(set)
        self._max_queue = max_queue

    def subscribe(self, game_id: UUID) -> asyncio.Queue[dict]:
        queue: asyncio.Queue[dict] = asyncio.Queue(maxsize=self._max_queue)
        self._subscribers[game_id].add(queue)
        return queue

    def unsubscribe(self, game_id: UUID, queue: asyncio.Queue[dict]) -> None:
        subscribers = self._subscribers.get(game_id)
        if not subscribers:
            return
        subscribers.discard(queue)
        if not subscribers:
            self._subscribers.pop(game_id, None)

    def publish(self, game_id: UUID, message: dict) -> None:
        for queue in list(self._subscribers.get(game_id, ())):
            try:
                queue.put_nowait(message)
            except asyncio.QueueFull:
                # Langsamer Client: der periodische Resync im Stream holt den Stand.
                pass

    def subscriber_count(self, game_id: UUID) -> int:
        return len(self._subscribers.get(game_id, ()))
