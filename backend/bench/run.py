"""Backend-Benchmark (ohne Modellaufrufe): API-Latenz und SSE-Fanout.

Standard: SQLite in einer temporären Datei. Mit ``BENCH_DATABASE_URL`` läuft
derselbe Benchmark gegen Postgres (z. B. eine Wegwerf-Datenbank).

Aufruf aus ``backend/``:

    python -m bench.run
"""

from __future__ import annotations

import asyncio
import os
import statistics
import tempfile
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import Settings, get_settings
from app.db import get_session, get_session_factory_dep
from app.deps import get_daily_budget, get_generator, get_rate_limiter
from app.main import app
from app.models import Answer, Base, Game, GameQuestion
from app.ratelimit import DailyBudget, RateLimiter
from app.routers.games import _event_stream
from app.services.events import EventBus
from schemas.game import QuizQuestion


class NoopGenerator:
    def start(self, game_id) -> None:
        return None

    def regenerate(self, game_id, ordinal) -> bool:
        return True


def _payload(ordinal: int) -> dict:
    return {
        "ordinal": ordinal,
        "type": "single_choice",
        "prompt": f"Frage {ordinal}: Was ist $x_{ordinal}$?",
        "options": ["A", "B", "C", "D"],
        "correct_index": 1,
        "explanation": f"Erklärung {ordinal}.",
    }


async def _seed(factory, *, questions: int = 10, players: int = 40, answers: int = 5):
    game_id = uuid4()
    token = f"token-{game_id}"
    now = datetime.now(UTC)
    async with factory() as session:
        session.add(
            Game(
                id=game_id,
                result_token=token,
                status="ready",
                type="quiz_race",
                title="Photosynthese",
                topic="Photosynthese",
                grade_level="Klasse 7",
                content_language="de",
                ui_language="de",
                question_count=questions,
                question_types=["single_choice"],
                difficulty="medium",
                created_at=now,
                expires_at=now + timedelta(days=7),
            )
        )
        for ordinal in range(1, questions + 1):
            session.add(
                GameQuestion(game_id=game_id, ordinal=ordinal, payload=_payload(ordinal))
            )
        # Postgres prüft FKs sofort; ohne Flush landen die Answers sonst vor dem Spiel.
        await session.flush()
        for _ in range(players):
            player_id = uuid4()
            for ordinal in range(1, answers + 1):
                session.add(
                    Answer(
                        game_id=game_id,
                        player_id=player_id,
                        player_name="Anna",
                        item_ref=f"q{ordinal}",
                        given={"index": 1},
                        correct=True,
                        points=1,
                    )
                )
        await session.commit()
    return game_id, token


async def _time(label: str, calls: int, fn, select_count: dict):
    await fn()  # warmup
    samples: list[float] = []
    selects = 0
    for _ in range(calls):
        select_count["n"] = 0
        started = time.perf_counter()
        await fn()
        samples.append((time.perf_counter() - started) * 1000)
        selects = select_count["n"]
    return label, statistics.median(samples), max(samples), selects


async def _sse_fanout(clients: int = 30, questions: int = 5) -> tuple[int, float]:
    with tempfile.TemporaryDirectory() as directory:
        engine = create_async_engine(f"sqlite+aiosqlite:///{directory}/bench.db")
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        selects = 0

        @event.listens_for(engine.sync_engine, "before_cursor_execute")
        def count(conn, cursor, statement, params, context, executemany) -> None:
            nonlocal selects
            if statement.lstrip().upper().startswith("SELECT"):
                selects += 1

        game_id = uuid4()
        now = datetime.now(UTC)
        async with factory() as session:
            session.add(
                Game(
                    id=game_id,
                    result_token="t",
                    status="generating",
                    type="quiz_race",
                    title="T",
                    topic="T",
                    grade_level="K",
                    content_language="de",
                    ui_language="de",
                    question_count=questions,
                    created_at=now,
                    expires_at=now + timedelta(days=1),
                )
            )
            session.add(GameQuestion(game_id=game_id, ordinal=1, payload=_payload(1)))
            await session.commit()

        bus = EventBus()

        async def consume() -> None:
            async for _ in _event_stream(factory, game_id, bus):
                pass

        tasks = [asyncio.create_task(consume()) for _ in range(clients)]
        await asyncio.sleep(0.05)

        started = time.perf_counter()
        async with factory() as session:
            for ordinal in range(2, questions + 1):
                payload = _payload(ordinal)
                session.add(GameQuestion(game_id=game_id, ordinal=ordinal, payload=payload))
                bus.publish(
                    game_id,
                    {
                        "type": "question",
                        "question": QuizQuestion.model_validate(payload)
                        .to_public()
                        .model_dump(mode="json"),
                    },
                )
            game = await session.get(Game, game_id)
            assert game is not None
            game.status = "ready"
            await session.commit()
        bus.publish(
            game_id,
            {"type": "status", "status": "ready", "expected_question_count": questions},
        )
        bus.publish(
            game_id,
            {"type": "done", "status": "ready", "expected_question_count": questions},
        )
        await asyncio.gather(*tasks)
        elapsed = time.perf_counter() - started
        await engine.dispose()
        return selects, elapsed


async def _run(db_url: str) -> list[tuple[str, float, float, int]]:
    engine = create_async_engine(db_url)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    game_id, token = await _seed(factory)

    settings = Settings(
        database_url=db_url,
        fireworks_api_key="bench",
        rate_limit_games_per_hour=100_000,
        rate_limit_regenerate_per_hour=100_000,
        rate_limit_answers_per_hour=1_000_000,
        rate_limit_requests_per_minute=1_000_000,
        rate_limit_sse_streams_per_ip=1_000,
        rate_limit_sse_streams_global=10_000,
        budget_games_per_day=1_000_000,
        budget_answers_per_day=1_000_000,
    )

    async def override_session():
        async with factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_session_factory_dep] = lambda: factory
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_generator] = NoopGenerator
    app.dependency_overrides[get_rate_limiter] = RateLimiter
    app.dependency_overrides[get_daily_budget] = DailyBudget

    os.environ["DATABASE_URL"] = db_url
    get_settings.cache_clear()

    select_count = {"n": 0}

    @event.listens_for(engine.sync_engine, "before_cursor_execute")
    def count(conn, cursor, statement, params, context, executemany) -> None:
        if statement.lstrip().upper().startswith("SELECT"):
            select_count["n"] += 1

    auth = {"Authorization": f"Bearer {token}"}
    answer_body = {
        "game_id": str(game_id),
        "player_id": str(uuid4()),
        "player_name": "Ben",
        "item_ref": "q1",
        "given": {"index": 1},
    }

    transport = httpx.ASGITransport(app=app)
    async with app.router.lifespan_context(app):
        app.state.settings = settings
        async with httpx.AsyncClient(transport=transport, base_url="http://bench") as client:
            rows = [
                await _time(
                    "GET /play (10 Fragen)",
                    200,
                    lambda: client.get(f"/games/{game_id}/play"),
                    select_count,
                ),
                await _time(
                    "GET /games/{id} voll (10 Fragen)",
                    200,
                    lambda: client.get(f"/games/{game_id}", headers=auth),
                    select_count,
                ),
                await _time(
                    "GET /results (40 Spieler)",
                    100,
                    lambda: client.get(f"/results/{token}"),
                    select_count,
                ),
                await _time(
                    "POST /answers (neu)",
                    200,
                    lambda: client.post(
                        "/answers",
                        json={**answer_body, "player_id": str(uuid4())},
                    ),
                    select_count,
                ),
                await _time(
                    "POST /games (ohne Generierung)",
                    50,
                    lambda: client.post(
                        "/games",
                        json={
                            "topic": "Photosynthese",
                            "grade_level": "Klasse 7",
                            "question_count": 5,
                            "content_language": "de",
                            "ui_language": "de",
                        },
                    ),
                    select_count,
                ),
            ]

    app.dependency_overrides.clear()
    await engine.dispose()
    return rows


def main() -> None:
    tmp_dir: tempfile.TemporaryDirectory | None = None
    db_url = os.environ.get("BENCH_DATABASE_URL")
    if not db_url:
        tmp_dir = tempfile.TemporaryDirectory()
        db_url = f"sqlite+aiosqlite:///{tmp_dir.name}/bench.db"

    rows = asyncio.run(_run(db_url))
    print(f"Benchmark gegen: {'Postgres' if db_url.startswith('postgres') else 'SQLite'}")
    print(f"{'Benchmark':36} {'Median':>10} {'Max':>10} {'SELECTs':>8}")
    print("-" * 70)
    for label, median, maximum, selects in rows:
        print(f"{label:36} {median:8.1f} ms {maximum:8.1f} ms {selects:>8}")

    if tmp_dir is not None:
        tmp_dir.cleanup()

    selects, elapsed = asyncio.run(_sse_fanout())
    print(
        f"\nSSE-Fanout (30 Clients, 5 Fragen): {selects} SELECTs, "
        f"{elapsed * 1000:.0f} ms bis alle fertig"
    )


if __name__ == "__main__":
    main()
