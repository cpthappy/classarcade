"""DoS-Schutz: Request-Limit, Body-Limit, SSE-Limits, Antwort-Budget."""

from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.config import Settings, get_settings
from app.deps import get_daily_answers_budget
from app.models import Game
from app.ratelimit import DailyBudget, RateLimiter, StreamLimiter
from app.routers.games import _event_stream


def _set_state_settings(test_app, **overrides) -> None:
    values = test_app.settings.model_dump()
    values.update(overrides)
    app = test_app.client.app
    settings = Settings(**values)
    app.state.settings = settings
    app.state.request_limiter = RateLimiter(window_seconds=60)
    app.dependency_overrides[get_settings] = lambda: settings


def test_request_limit_pro_ip(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1)
    _set_state_settings(test_app, rate_limit_requests_per_minute=2)
    headers = {"X-Forwarded-For": "203.0.113.10"}

    assert test_app.client.get(f"/games/{game_id}/play", headers=headers).status_code == 200
    assert test_app.client.get(f"/games/{game_id}/play", headers=headers).status_code == 200

    third = test_app.client.get(f"/games/{game_id}/play", headers=headers)
    assert third.status_code == 429
    assert third.json()["error"]["code"] == "rate_limited"
    assert int(third.headers["Retry-After"]) > 0

    other = test_app.client.get(
        f"/games/{game_id}/play", headers={"X-Forwarded-For": "203.0.113.11"}
    )
    assert other.status_code == 200

    # Health ist ausgenommen
    assert test_app.client.get("/health/live", headers=headers).status_code == 200


def test_zu_grosse_anfrage_ist_413(test_app) -> None:
    _set_state_settings(test_app, max_request_bytes=10)

    response = test_app.client.post(
        "/games",
        json={
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": 1,
            "content_language": "de",
            "ui_language": "de",
        },
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "request_too_large"


def test_chunked_body_ueber_limit_ist_413(test_app) -> None:
    _set_state_settings(test_app, max_request_bytes=10)

    def chunks():
        yield b'{"topic":"Photo'
        yield b'synthese"}'

    response = test_app.client.post(
        "/games",
        content=chunks(),
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "request_too_large"


def test_xff_nutzt_letzten_eintrag(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1)
    _set_state_settings(test_app, rate_limit_requests_per_minute=2)

    first = test_app.client.get(
        f"/games/{game_id}/play",
        headers={"X-Forwarded-For": "198.51.100.1, 203.0.113.10"},
    )
    second = test_app.client.get(
        f"/games/{game_id}/play",
        headers={"X-Forwarded-For": "198.51.100.2, 203.0.113.10"},
    )
    third = test_app.client.get(
        f"/games/{game_id}/play",
        headers={"X-Forwarded-For": "198.51.100.3, 203.0.113.10"},
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 429
    assert third.json()["error"]["code"] == "rate_limited"


def test_client_ip_nutzt_letzten_xff_eintrag() -> None:
    from app.clientip import resolve_client_ip

    assert (
        resolve_client_ip("198.51.100.1, 203.0.113.10", "127.0.0.1")
        == "203.0.113.10"
    )
    assert resolve_client_ip(None, "127.0.0.1") == "127.0.0.1"
    assert resolve_client_ip(None, None) == "unknown"


def test_stream_limiter_unit() -> None:
    limiter = StreamLimiter()

    assert limiter.acquire("a", 2, 3) is True
    assert limiter.acquire("a", 2, 3) is True
    assert limiter.acquire("a", 2, 3) is False
    assert limiter.acquire("b", 2, 3) is True
    assert limiter.acquire("c", 2, 3) is False  # global voll
    assert limiter.total == 3

    limiter.release("a")
    assert limiter.active_for("a") == 1
    assert limiter.acquire("c", 2, 3) is True
    limiter.release("a")
    limiter.release("b")
    limiter.release("c")
    assert limiter.total == 0


def test_sse_stream_limit_pro_ip(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1)
    _set_state_settings(
        test_app, rate_limit_sse_streams_per_ip=1, rate_limit_sse_streams_global=10
    )
    limiter = StreamLimiter()
    test_app.client.app.state.stream_limiter = limiter
    assert limiter.acquire("testclient", 1, 10) is True

    blocked = test_app.client.get(f"/games/{game_id}/events")
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"

    limiter.release("testclient")
    with test_app.client.stream("GET", f"/games/{game_id}/events") as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.startswith("event: done"):
                break

    assert limiter.total == 0


def _insert_generating(test_app, count: int = 2):
    game_id = uuid4()
    token = f"token-{game_id}"
    now = datetime.now(UTC)

    async def insert() -> None:
        async with test_app.factory() as session:
            session.add(
                Game(
                    id=game_id,
                    result_token=token,
                    status="generating",
                    type="quiz_race",
                    title="T",
                    topic="T",
                    grade_level="K",
                    content_language="de",
                    ui_language="de",
                    question_count=count,
                    created_at=now,
                    expires_at=now + timedelta(days=1),
                )
            )
            await session.commit()

    asyncio.run(insert())
    return game_id


def test_sse_stream_endet_nach_max_seconds(test_app) -> None:
    game_id = _insert_generating(test_app)

    async def run() -> tuple[list[str], float]:
        started = time.monotonic()
        chunks = [
            chunk
            async for chunk in _event_stream(
                test_app.factory, game_id, None, max_seconds=0.05
            )
        ]
        return chunks, time.monotonic() - started

    chunks, elapsed = asyncio.run(asyncio.wait_for(run(), timeout=2))

    assert len(chunks) == 1
    assert chunks[0].startswith("event: snapshot")
    assert elapsed < 1.0


def test_answers_haben_tagesbudget(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)
    tiny = Settings(
        database_url=test_app.settings.database_url,
        fireworks_api_key="test",
        rate_limit_answers_per_hour=10_000,
        budget_answers_per_day=1,
    )
    budget = DailyBudget()
    test_app.client.app.dependency_overrides[get_settings] = lambda: tiny
    test_app.client.app.dependency_overrides[get_daily_answers_budget] = lambda: budget

    def answer(item: str, given: dict | None = None, player_id=None):
        return test_app.client.post(
            "/answers",
            json={
                "game_id": str(game_id),
                "player_id": str(player_id or uuid4()),
                "player_name": "Anna",
                "item_ref": item,
                "given": given or {"index": 0},
            },
        )

    assert answer("q1").status_code == 200
    blocked = answer("q2")
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"
    assert "Tagesbudget" in blocked.json()["error"]["message"]


def test_antwort_budget_zaehlt_nur_neue_gueltige_antworten(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)
    tiny = Settings(
        database_url=test_app.settings.database_url,
        fireworks_api_key="test",
        rate_limit_answers_per_hour=10_000,
        budget_answers_per_day=2,
    )
    budget = DailyBudget()
    test_app.client.app.dependency_overrides[get_settings] = lambda: tiny
    test_app.client.app.dependency_overrides[get_daily_answers_budget] = lambda: budget
    player_id = uuid4()

    def answer(item: str, given: dict, player=None, game=None):
        return test_app.client.post(
            "/answers",
            json={
                "game_id": str(game or game_id),
                "player_id": str(player or player_id),
                "player_name": "Anna",
                "item_ref": item,
                "given": given,
            },
        )

    # 422, 404, 409 und idempotente Wiederholungen belasten das Budget nicht.
    assert answer("q1", {"index": 99}).status_code == 422
    assert answer("q9", {"index": 0}).status_code == 404
    assert answer("q1", {"index": 0}, game=uuid4()).status_code == 404
    assert answer("q1", {"index": 0}).status_code == 200
    assert answer("q1", {"index": 0}).status_code == 200
    assert answer("q1", {"index": 1}).status_code == 409

    # Zwei neue gültige Antworten passen ins Budget von 2.
    assert answer("q2", {"index": 0}, player=uuid4()).status_code == 200

    blocked = answer("q1", {"index": 0}, player=uuid4())
    assert blocked.status_code == 429
    assert "Tagesbudget" in blocked.json()["error"]["message"]


def test_rate_limiter_kurzes_fenster(monkeypatch) -> None:
    now = [100.0]
    monkeypatch.setattr("app.ratelimit.time.monotonic", lambda: now[0])
    limiter = RateLimiter(window_seconds=1)

    assert limiter.allow("k", 1)[0] is True
    assert limiter.allow("k", 1)[0] is False
    now[0] += 1.1
    assert limiter.allow("k", 1)[0] is True
