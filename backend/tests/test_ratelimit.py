"""Rate-Limit: teure Endpunkte sind pro IP bzw. Token begrenzt."""

from __future__ import annotations

from app.config import Settings, get_settings
from app.deps import get_rate_limiter
from app.ratelimit import RateLimiter

PAYLOAD = {
    "topic": "Photosynthese",
    "grade_level": "Klasse 7",
    "question_count": 1,
    "content_language": "de",
    "ui_language": "de",
}


def _limit(test_app, **limits: int) -> None:
    settings = Settings(fireworks_api_key="test-key", **limits)
    limiter = RateLimiter()
    test_app.client.app.dependency_overrides[get_settings] = lambda: settings
    test_app.client.app.dependency_overrides[get_rate_limiter] = lambda: limiter


def test_drittes_spiel_in_kurzer_zeit_ist_429(test_app) -> None:
    _limit(test_app, rate_limit_games_per_hour=2, rate_limit_answers_per_hour=10_000)
    headers = {"X-Forwarded-For": "203.0.113.50"}

    assert test_app.client.post("/games", json=PAYLOAD, headers=headers).status_code == 201
    assert test_app.client.post("/games", json=PAYLOAD, headers=headers).status_code == 201

    response = test_app.client.post("/games", json=PAYLOAD, headers=headers)

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "rate_limited"
    assert int(response.headers["Retry-After"]) > 0


def test_andere_ip_ist_nicht_betroffen(test_app) -> None:
    _limit(test_app, rate_limit_games_per_hour=1, rate_limit_answers_per_hour=10_000)

    first = test_app.client.post(
        "/games", json=PAYLOAD, headers={"X-Forwarded-For": "203.0.113.50"}
    )
    second = test_app.client.post(
        "/games", json=PAYLOAD, headers={"X-Forwarded-For": "203.0.113.51"}
    )

    assert first.status_code == 201
    assert second.status_code == 201


def test_regenerate_ist_pro_token_begrenzt(test_app) -> None:
    _limit(
        test_app,
        rate_limit_games_per_hour=10_000,
        rate_limit_regenerate_per_hour=1,
        rate_limit_answers_per_hour=10_000,
    )
    game_id, token = test_app.create_game_row(count=2)
    headers = {"Authorization": f"Bearer {token}"}

    first = test_app.client.post(f"/games/{game_id}/questions/1/regenerate", headers=headers)
    second = test_app.client.post(f"/games/{game_id}/questions/2/regenerate", headers=headers)

    assert first.status_code == 202
    assert second.status_code == 429
    assert second.json()["error"]["code"] == "rate_limited"


def test_globales_tagesbudget(test_app) -> None:
    from app.deps import get_daily_budget
    from app.ratelimit import DailyBudget

    _limit(
        test_app,
        rate_limit_games_per_hour=10_000,
        rate_limit_answers_per_hour=10_000,
        budget_games_per_day=2,
    )
    budget = DailyBudget()
    test_app.client.app.dependency_overrides[get_daily_budget] = lambda: budget

    for i in range(2):
        response = test_app.client.post(
            "/games", json=PAYLOAD, headers={"X-Forwarded-For": f"203.0.113.{60 + i}"}
        )
        assert response.status_code == 201

    third = test_app.client.post(
        "/games", json=PAYLOAD, headers={"X-Forwarded-For": "203.0.113.99"}
    )

    assert third.status_code == 429
    assert third.json()["error"]["code"] == "rate_limited"
    assert int(third.headers["Retry-After"]) > 0
    assert "Tagesbudget" in third.json()["error"]["message"]


def test_antworten_haben_eigenes_limit(test_app) -> None:
    _limit(test_app, rate_limit_games_per_hour=10_000, rate_limit_answers_per_hour=2)
    game_id, _ = test_app.create_game_row(count=2)
    player_id = "11111111-1111-4111-8111-111111111111"

    def answer(item: str):
        return test_app.client.post(
            "/answers",
            json={
                "game_id": str(game_id),
                "player_id": player_id,
                "player_name": "Anna",
                "item_ref": item,
                "given": {"index": 0},
            },
            headers={"X-Forwarded-For": "203.0.113.77"},
        )

    assert answer("q1").status_code == 200
    assert answer("q2").status_code == 200
    third = answer("q1")
    assert third.status_code == 429
    assert third.json()["error"]["code"] == "rate_limited"


def test_xff_rotation_umgeht_antwortlimit_nicht(test_app) -> None:
    _limit(test_app, rate_limit_games_per_hour=10_000, rate_limit_answers_per_hour=1)
    game_id, _ = test_app.create_game_row(count=2)
    player_id = "11111111-1111-4111-8111-111111111111"

    def answer(item: str, forwarded: str):
        return test_app.client.post(
            "/answers",
            json={
                "game_id": str(game_id),
                "player_id": player_id,
                "player_name": "Anna",
                "item_ref": item,
                "given": {"index": 0},
            },
            headers={"X-Forwarded-For": forwarded},
        )

    first = answer("q1", "198.51.100.1, 203.0.113.77")
    second = answer("q2", "198.51.100.2, 203.0.113.77")

    assert first.status_code == 200
    assert second.status_code == 429
    assert second.json()["error"]["code"] == "rate_limited"
