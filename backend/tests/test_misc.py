"""Fehlerumschlag, Views, Export, Limits, deps und DB-Helfer."""

from __future__ import annotations

import asyncio
import inspect
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import BaseModel, create_model

from app import db, deps, errors, ratelimit, views
from app.config import Settings
from app.models import Game, GameQuestion
from app.services.events import EventBus
from schemas import api, export
from schemas.game import QuizQuestion


def test_unbekannte_route_liefert_umschlag(test_app) -> None:
    response = test_app.client.get("/gibt-es-nicht")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "game_not_found"


def test_falsche_methode_liefert_umschlag(test_app) -> None:
    response = test_app.client.delete("/games")

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "invalid_request"


def test_utc_normalisiert_naive_und_aware() -> None:
    naive = datetime(2026, 12, 15, 12, 0)
    aware = datetime(2026, 12, 15, 13, 0, tzinfo=UTC)

    assert views.utc(naive).tzinfo == UTC
    assert views.utc(aware).hour == 13


def test_questions_from_rows_sortiert() -> None:
    def row(ordinal: int) -> GameQuestion:
        return GameQuestion(
            game_id=uuid4(),
            ordinal=ordinal,
            payload={
                "ordinal": ordinal,
                "prompt": f"Frage {ordinal}?",
                "options": ["A", "B"],
                "correct_index": 0,
                "explanation": "Weil A.",
            },
        )

    questions = views.questions_from_rows([row(2), row(1)])

    assert [question.ordinal for question in questions] == [1, 2]


def test_snapshot_ohne_fragen_hat_kein_spiel() -> None:
    now = datetime.now(UTC)
    game = Game(
        id=uuid4(),
        result_token="t",
        status="generating",
        type="quiz_race",
        title="T",
        topic="T",
        grade_level="K",
        content_language="de",
        ui_language="de",
        question_count=2,
        created_at=now,
        expires_at=now + timedelta(days=1),
    )

    body = views.snapshot(game, [])

    assert body["game"] is None
    assert body["status"] == "generating"


def test_full_view_mit_luecke() -> None:
    now = datetime.now(UTC)
    game = Game(
        id=uuid4(),
        result_token="t",
        status="partial",
        type="quiz_race",
        title="T",
        topic="T",
        grade_level="K",
        content_language="de",
        ui_language="de",
        question_count=3,
        created_at=now,
        expires_at=now + timedelta(days=1),
    )
    question = QuizQuestion.model_validate(
        {
            "ordinal": 2,
            "prompt": "Frage?",
            "options": ["A", "B"],
            "correct_index": 0,
            "explanation": "Weil A.",
        }
    )

    body = views.full_view(game, [question])

    assert body["missing_ordinals"] == [1, 3]
    assert body["game"]["questions"][0]["ordinal"] == 2


def test_export_schreibt_sechs_schemata(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(export, "SCHEMA_DIR", tmp_path)

    export.main()

    names = sorted(path.name for path in tmp_path.iterdir())
    assert names == [
        "api.v1.json",
        "game.v1.json",
        "game.v1.match_pairs.json",
        "game.v1.match_pairs.public.json",
        "game.v1.public.json",
        "game.v2.escape_room.json",
        "game.v2.escape_room.public.json",
        "question.v1.json",
    ]
    question_schema = json.loads((tmp_path / "question.v1.json").read_text(encoding="utf-8"))
    assert "ordinal" not in question_schema["properties"]
    assert question_schema["required"] == ["prompt", "explanation"]
    assert "diagram_svg" in question_schema["properties"]

    api_schema = json.loads((tmp_path / "api.v1.json").read_text(encoding="utf-8"))
    defs = api_schema["$defs"]
    assert {model.__name__ for model in export.API_MODELS} <= set(defs)
    game_create = defs["GameCreate"]
    assert game_create["additionalProperties"] is False
    assert set(game_create["required"]) == {
        "topic",
        "grade_level",
        "content_language",
        "ui_language",
    }
    assert "question_types" in game_create["properties"]
    given_refs = {entry["$ref"] for entry in defs["AnswerSubmit"]["properties"]["given"]["anyOf"]}
    assert given_refs == {
        "#/$defs/GivenIndex",
        "#/$defs/GivenIndices",
        "#/$defs/GivenOrder",
        "#/$defs/GivenText",
        "#/$defs/GivenValue",
        "#/$defs/GivenNumber",
        "#/$defs/GivenBlanks",
        "#/$defs/GivenRight",
        "#/$defs/GivenPoint",
        "#/$defs/GivenCode",
    }
    assert "correct_index" in defs["ResultQuestion"]["properties"]
    assert "correct_index" not in defs["PublicQuestion"]["properties"]


def test_export_im_repo_ist_aktuell(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    committed = {
        path.name: path.read_text(encoding="utf-8") for path in export.SCHEMA_DIR.glob("*.json")
    }
    monkeypatch.setattr(export, "SCHEMA_DIR", tmp_path)

    export.main()

    fresh = {path.name: path.read_text(encoding="utf-8") for path in tmp_path.glob("*.json")}
    assert fresh == committed


ERWARTETE_API_MODELLE = {
    "AnswerAck",
    "AnswerFeedback",
    "AnswerSubmit",
    "CloseResponse",
    "ErrorBody",
    "ErrorEnvelope",
    "EscapeState",
    "EscapeTeamMember",
    "FinishAnswer",
    "FinishRequest",
    "FinishResult",
    "FullGameView",
    "GameCreate",
    "GameCreated",
    "GameView",
    "GivenBlanks",
    "GivenCode",
    "GivenIndex",
    "GivenIndices",
    "GivenNumber",
    "GivenOrder",
    "GivenPoint",
    "GivenRight",
    "GivenText",
    "GivenValue",
    "LeaderboardEntry",
    "LeaderboardView",
    "PassageSummary",
    "PlaySnapshot",
    "PlayerAnswer",
    "QuestionImageResponse",
    "RegenerateResponse",
    "ReleaseSeat",
    "ResultEscapeClueSet",
    "ResultEscapeMember",
    "ResultEscapePuzzle",
    "ResultEscapeQuestion",
    "ResultEscapeRoom",
    "ResultEscapeTeam",
    "ResultGame",
    "ResultPair",
    "ResultPlayer",
    "ResultQuestion",
    "ResultsView",
    "SkillSummary",
    "SourceInput",
    "TeamCreate",
    "TeamJoin",
    "TeamView",
    "TemplateListResponse",
    "TemplateSummary",
}


def _oeffentliche_api_modelle() -> set[str]:
    return {
        value.__name__
        for value in vars(api).values()
        if inspect.isclass(value)
        and issubclass(value, BaseModel)
        and value is not BaseModel
        and value.__module__ == api.__name__
        and not value.__name__.startswith("_")
    }


def test_api_modelle_werden_abgeleitet(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert _oeffentliche_api_modelle() == ERWARTETE_API_MODELLE
    assert {model.__name__ for model in export.API_MODELS} == ERWARTETE_API_MODELLE
    monkeypatch.setattr(export, "SCHEMA_DIR", tmp_path)

    export.main()

    defs = json.loads((tmp_path / "api.v1.json").read_text(encoding="utf-8"))["$defs"]
    assert ERWARTETE_API_MODELLE <= set(defs)
    assert "_ApiModel" not in defs
    assert "BaseModel" not in defs


def test_api_schema_meldet_defs_kollision(monkeypatch: pytest.MonkeyPatch) -> None:
    shared_a = create_model("Shared", a=(int, ...))
    shared_b = create_model("Shared", b=(str, ...))
    model_a = create_model("ModelA", shared=(shared_a, ...))
    model_b = create_model("ModelB", shared=(shared_b, ...))
    monkeypatch.setattr(export, "API_MODELS", (model_a, model_b))

    with pytest.raises(ValueError, match="Shared"):
        export.api_schema()


def test_rate_limiter_fenster_laeuft_ab(monkeypatch: pytest.MonkeyPatch) -> None:
    limiter = ratelimit.RateLimiter()
    now = [1000.0]
    monkeypatch.setattr(ratelimit.time, "monotonic", lambda: now[0])

    assert limiter.allow("key", 2)[0] is True
    assert limiter.allow("key", 2)[0] is True
    allowed, retry_after = limiter.allow("key", 2)
    assert allowed is False
    assert retry_after > 0

    now[0] += ratelimit.WINDOW_SECONDS + 1
    assert limiter.allow("key", 2)[0] is True


def test_daily_budget_und_reset(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeDatetime:
        current = datetime(2026, 12, 15, 23, 0, tzinfo=UTC)

        @classmethod
        def now(cls, tz=None):
            return cls.current

    monkeypatch.setattr(ratelimit, "datetime", FakeDatetime)
    budget = ratelimit.DailyBudget()

    assert budget.allow(1)[0] is True
    allowed, retry_after = budget.allow(1)
    assert allowed is False
    assert 0 < retry_after <= 3600

    FakeDatetime.current = datetime(2026, 12, 16, 0, 1, tzinfo=UTC)
    assert budget.allow(1)[0] is True


def test_seconds_until_midnight_utc_plausibel() -> None:
    seconds = ratelimit.seconds_until_midnight_utc()

    assert 1 <= seconds <= 86400


def test_bearer_token_varianten() -> None:
    assert deps._bearer_token("Bearer abc") == "abc"
    for invalid in [None, "", "Basic abc", "Bearer ", "Bearer"]:
        with pytest.raises(errors.ApiError):
            deps._bearer_token(invalid)


def test_expired_und_closed_helfer() -> None:
    now = datetime.now(UTC)
    game = Game(
        id=uuid4(),
        result_token="t",
        status="ready",
        type="quiz_race",
        title="T",
        topic="T",
        grade_level="K",
        content_language="de",
        ui_language="de",
        question_count=1,
        created_at=now,
        expires_at=now + timedelta(days=1),
        closed_at=None,
    )

    assert deps.is_expired(game) is False
    assert deps.is_closed(game) is False

    game.closed_at = now
    assert deps.is_closed(game) is True

    naive_expired = Game(
        id=uuid4(),
        result_token="t2",
        status="ready",
        type="quiz_race",
        title="T",
        topic="T",
        grade_level="K",
        content_language="de",
        ui_language="de",
        question_count=1,
        created_at=now,
        expires_at=(now - timedelta(days=1)).replace(tzinfo=None),
    )
    assert deps.is_expired(naive_expired) is True


def test_config_cors_liste() -> None:
    settings = Settings(cors_origins="http://a.test, https://b.test ,")

    assert settings.cors_origin_list == ["http://a.test", "https://b.test"]


def test_db_session_und_dispose() -> None:
    async def run() -> None:
        sessions = []
        try:
            async for session in db.get_session():
                sessions.append(session)
                break
        finally:
            await db.dispose_engine()
        assert sessions

    asyncio.run(run())
    assert db.get_session_factory_dep() is not None


def test_check_db_false_ohne_verbindung(monkeypatch: pytest.MonkeyPatch) -> None:
    class BrokenEngine:
        def connect(self):
            raise RuntimeError("keine DB")

    monkeypatch.setattr(db, "get_engine", lambda: BrokenEngine())

    assert asyncio.run(db.check_db()) is False


def test_rate_limiter_raeumt_alte_schluessel_auf(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [1000.0]
    monkeypatch.setattr(ratelimit.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(ratelimit, "MAX_TRACKED_KEYS", 2)
    monkeypatch.setattr(ratelimit, "PRUNE_INTERVAL_SECONDS", 0.0)
    limiter = ratelimit.RateLimiter()

    limiter.allow("alt-1", 1)
    limiter.allow("alt-2", 1)
    now[0] += ratelimit.WINDOW_SECONDS + 10
    limiter.allow("neu", 1)

    assert set(limiter._hits) == {"neu"}


def test_event_bus_abonnieren_publizieren_abmelden() -> None:
    bus = EventBus()
    game_id = uuid4()
    first = bus.subscribe(game_id)
    second = bus.subscribe(game_id)
    assert bus.subscriber_count(game_id) == 2

    bus.publish(game_id, {"type": "status"})
    assert first.get_nowait() == {"type": "status"}
    assert second.get_nowait() == {"type": "status"}

    bus.unsubscribe(game_id, first)
    assert bus.subscriber_count(game_id) == 1
    bus.unsubscribe(game_id, second)
    assert bus.subscriber_count(game_id) == 0
    bus.publish(game_id, {"type": "egal"})


def test_event_bus_volle_queue_verliert_nichts_gefaehrlich() -> None:
    bus = EventBus(max_queue=1)
    game_id = uuid4()
    queue = bus.subscribe(game_id)

    bus.publish(game_id, {"n": 1})
    bus.publish(game_id, {"n": 2})

    assert queue.get_nowait() == {"n": 1}


def test_rate_limiter_deckelt_hart(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [1000.0]
    monkeypatch.setattr(ratelimit.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(ratelimit, "MAX_TRACKED_KEYS", 2)
    monkeypatch.setattr(ratelimit, "PRUNE_INTERVAL_SECONDS", 0.0)
    limiter = ratelimit.RateLimiter()

    limiter.allow("a", 1)
    limiter.allow("b", 1)
    limiter.allow("c", 1)

    assert len(limiter._hits) <= 2
    assert "a" not in limiter._hits
