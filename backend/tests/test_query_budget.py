"""Query-Budgets: diese Tests halten die Optimierungen fest."""

from __future__ import annotations

import asyncio
from uuid import uuid4

from sqlalchemy import event

from app.routers.games import _event_stream


def _counter(test_app) -> dict:
    counter = {"n": 0}

    @event.listens_for(test_app.engine.sync_engine, "before_cursor_execute")
    def count(conn, cursor, statement, params, context, executemany) -> None:
        if statement.lstrip().upper().startswith("SELECT"):
            counter["n"] += 1

    return counter


def test_play_ist_eine_query(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=5)
    counter = _counter(test_app)

    assert test_app.client.get(f"/games/{game_id}/play").status_code == 200
    assert counter["n"] == 1


def test_vollansicht_ist_eine_query(test_app) -> None:
    game_id, token = test_app.create_game_row(count=5)
    counter = _counter(test_app)

    response = test_app.client.get(
        f"/games/{game_id}", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert counter["n"] == 1


def test_results_ist_zwei_queries(test_app) -> None:
    game_id, token = test_app.create_game_row(count=5)
    counter = _counter(test_app)

    assert test_app.client.get(f"/results/{token}").status_code == 200
    assert counter["n"] == 2


def test_answers_ist_zwei_queries(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)
    counter = _counter(test_app)

    response = test_app.client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(uuid4()),
            "player_name": "Anna",
            "item_ref": "q1",
            "given": {"index": 0},
        },
    )

    assert response.status_code == 200
    assert counter["n"] == 2


def test_answers_wiederholung_ist_zwei_queries(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)
    player_id = str(uuid4())
    body = {
        "game_id": str(game_id),
        "player_id": player_id,
        "player_name": "Anna",
        "item_ref": "q1",
        "given": {"index": 0},
    }
    test_app.client.post("/answers", json=body)
    counter = _counter(test_app)

    response = test_app.client.post("/answers", json=body)

    assert response.status_code == 200
    assert counter["n"] == 2


def test_sse_snapshot_ist_eine_query(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=3)
    counter = _counter(test_app)

    async def run() -> list[str]:
        return [chunk async for chunk in _event_stream(test_app.factory, game_id, None)]

    chunks = asyncio.run(run())

    assert len(chunks) == 2  # snapshot + done
    assert counter["n"] == 1
