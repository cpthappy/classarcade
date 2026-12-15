"""Verfalls-Job: löscht nur, was abgelaufen ist (#15)."""

from __future__ import annotations

import asyncio
from uuid import uuid4

from app.config import Settings
from app.models import Answer
from app.services.cleanup import CleanupService


def _add_answer(factory, game_id) -> None:
    async def insert() -> None:
        async with factory() as session:
            session.add(
                Answer(
                    game_id=game_id,
                    player_id=uuid4(),
                    player_name="Anna",
                    item_ref="q1",
                    given={"index": 0},
                    correct=True,
                    points=1,
                )
            )
            await session.commit()

    asyncio.run(insert())


def test_cleanup_loescht_nur_abgelaufene(test_app) -> None:
    expired_id, expired_token = test_app.create_game_row(expires_days=-1, count=1)
    active_id, active_token = test_app.create_game_row(expires_days=7, count=1)
    _add_answer(test_app.factory, expired_id)
    _add_answer(test_app.factory, active_id)

    service = CleanupService(
        test_app.factory, Settings(cleanup_interval_seconds=3600)
    )
    deleted = asyncio.run(service.delete_expired())

    # 1 Antwort + 1 Frage + 1 Spiel
    assert deleted == 3

    assert test_app.client.get(f"/games/{expired_id}/play").status_code == 404
    assert test_app.client.get(f"/results/{expired_token}").status_code == 404

    assert test_app.client.get(f"/games/{active_id}/play").status_code == 200
    active_results = test_app.client.get(f"/results/{active_token}")
    assert active_results.status_code == 200
    assert active_results.json()["players"][0]["answered"] == 1


def test_cleanup_ist_idempotent(test_app) -> None:
    test_app.create_game_row(expires_days=-1, count=1)
    service = CleanupService(
        test_app.factory, Settings(cleanup_interval_seconds=3600)
    )

    assert asyncio.run(service.delete_expired()) > 0
    assert asyncio.run(service.delete_expired()) == 0
