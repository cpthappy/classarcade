"""Generierung: Prompt, Schema und der eine Retry."""

from __future__ import annotations

import asyncio
import json

import pytest

from app.config import Settings
from app.services import generation
from app.services.generation import (
    GameContext,
    GenerationError,
    build_prompt,
    call_model,
    generate_question,
)
from schemas.game import GeneratedQuestion

CONTEXT = GameContext(
    topic="Photosynthese",
    grade_level="Klasse 7",
    content_language="de",
    question_count=5,
)


def _valid_json(ordinal: int) -> str:
    return json.dumps(
        {
            "prompt": f"Frage {ordinal}?",
            "options": ["A", "B", "C", "D"],
            "correct_index": 1,
            "explanation": "Weil B.",
            "time_limit_seconds": 20,
        }
    )


def test_prompt_enthaelt_thema_sprache_und_bezug() -> None:
    prompt = build_prompt(CONTEXT, 3, reference_prompt="Frage 1?")

    assert "Photosynthese" in prompt
    assert "Klasse 7" in prompt
    assert "de" in prompt
    assert "Frage 3 von 5" in prompt
    assert "Frage 1?" in prompt


def test_prompt_enthaelt_markdown_und_diagramm_hinweis() -> None:
    prompt = build_prompt(CONTEXT, 1)

    assert "Markdown" in prompt
    assert "$...$" in prompt
    assert "diagram_svg" in prompt


def test_prompt_enthaelt_schwierigkeit() -> None:
    context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=3,
        difficulty="hard",
    )

    prompt = build_prompt(context, 1)

    assert "schwer" in prompt
    assert "Transfer" in prompt


def test_prompt_fordert_multi_select_an() -> None:
    context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=4,
        question_types=("single_choice", "multi_select"),
    )

    prompt = build_prompt(context, 2)

    assert "multi_select" in prompt
    assert "correct_indices" in prompt


def test_falscher_fragetyp_loest_retry_aus(monkeypatch: pytest.MonkeyPatch) -> None:
    single = json.dumps(
        {
            "type": "single_choice",
            "prompt": "Nur eine richtig?",
            "options": ["A", "B", "C", "D"],
            "correct_index": 1,
            "explanation": "Weil B.",
        }
    )
    multi = json.dumps(
        {
            "type": "multi_select",
            "prompt": "Mehrere richtig?",
            "options": ["A", "B", "C", "D"],
            "correct_indices": [0, 2],
            "explanation": "Weil A und C.",
        }
    )
    responses = iter([single, multi])

    async def fake_call(settings, messages, ordinal):
        return next(responses)

    monkeypatch.setattr(generation, "call_model", fake_call)
    context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=2,
        question_types=("multi_select",),
    )

    question, attempts = asyncio.run(
        generate_question(Settings(fireworks_api_key="test"), context, 1)
    )

    assert question.type == "multi_select"
    assert attempts == 2


def test_prompt_enthaelt_quelle() -> None:
    context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=3,
        source_text="Photosynthese braucht Licht und Wasser.",
    )

    prompt = build_prompt(context, 1)

    assert "Grundlage ist ausschließlich dieses Material" in prompt
    assert "Photosynthese braucht Licht und Wasser." in prompt


def test_generierungsschema_hat_kein_ordinal() -> None:
    schema = GeneratedQuestion.model_json_schema()

    assert "ordinal" not in schema["properties"]
    assert "ordinal" not in schema["required"]


def test_retry_mit_fehlerfeedback(monkeypatch: pytest.MonkeyPatch) -> None:
    responses = iter(["kein json", _valid_json(2)])
    calls: list[list[dict]] = []

    async def fake_call(settings, messages, ordinal):
        calls.append(messages)
        return next(responses)

    monkeypatch.setattr(generation, "call_model", fake_call)

    question, attempts = asyncio.run(
        generate_question(Settings(fireworks_api_key="test"), CONTEXT, 2)
    )

    assert question.ordinal == 2
    assert question.is_correct(1)
    assert attempts == 2
    assert len(calls) == 2
    assert "ungültig" in calls[1][-1]["content"]


def test_zwei_ungueltige_antworten_werfen_fehler(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_call(settings, messages, ordinal):
        return "immer noch kein json"

    monkeypatch.setattr(generation, "call_model", fake_call)

    with pytest.raises(GenerationError):
        asyncio.run(generate_question(Settings(fireworks_api_key="test"), CONTEXT, 1))


class _FakeResponse:
    def __init__(
        self,
        status_code: int,
        payload=None,
        invalid_json: bool = False,
        headers: dict | None = None,
    ) -> None:
        self.status_code = status_code
        self._payload = payload
        self._invalid_json = invalid_json
        self.headers = headers or {}

    def json(self):
        if self._invalid_json:
            raise ValueError("kein JSON")
        return self._payload


class _FakeClient:
    def __init__(self, response: _FakeResponse) -> None:
        self._response = response

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def post(self, *args, **kwargs):
        return self._response


def _patch_client(monkeypatch: pytest.MonkeyPatch, response: _FakeResponse) -> None:
    monkeypatch.setattr(
        generation.httpx, "AsyncClient", lambda **kwargs: _FakeClient(response)
    )


def test_call_model_meldet_http_fehler(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_client(monkeypatch, _FakeResponse(403))

    with pytest.raises(GenerationError, match="403"):
        asyncio.run(call_model(Settings(fireworks_api_key="test"), [], 1))


def test_call_model_meldet_kaputtes_json(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_client(monkeypatch, _FakeResponse(200, invalid_json=True))

    with pytest.raises(GenerationError, match="kein JSON"):
        asyncio.run(call_model(Settings(fireworks_api_key="test"), [], 1))


def test_call_model_meldet_fehlenden_inhalt(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_client(monkeypatch, _FakeResponse(200, {"choices": []}))

    with pytest.raises(GenerationError, match="ohne Inhalt"):
        asyncio.run(call_model(Settings(fireworks_api_key="test"), [], 1))


def test_prompt_typabhaengige_antwortregel() -> None:
    single = build_prompt(CONTEXT, 1)
    multi_context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=2,
        question_types=("multi_select",),
    )
    multi = build_prompt(multi_context, 1)

    assert "genau eine ist richtig" in single
    assert "mindestens zwei sind" in multi
    assert "genau eine" not in multi

class _CaptureClient:
    def __init__(self, response: _FakeResponse, captured: dict) -> None:
        self._response = response
        self._captured = captured

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def post(self, url, json=None, headers=None):
        self._captured["payload"] = json
        self._captured["headers"] = headers
        self._captured["url"] = url
        return self._response


def test_call_model_payload_und_timeouts(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict = {}
    response = _FakeResponse(200, {"choices": [{"message": {"content": "{}"}}]})

    def factory(**kwargs):
        captured["client_kwargs"] = kwargs
        return _CaptureClient(response, captured)

    monkeypatch.setattr(generation.httpx, "AsyncClient", factory)
    settings = Settings(
        fireworks_api_key="key",
        model_first="modell-eins",
        model_questions="modell-rest",
        model_temperature=0.3,
        model_max_tokens=123,
        model_timeout_first_seconds=11,
        model_timeout_seconds=22,
    )

    asyncio.run(call_model(settings, [{"role": "user", "content": "x"}], 1))

    payload = captured["payload"]
    assert payload["model"] == "modell-eins"
    assert payload["temperature"] == 0.3
    assert payload["max_tokens"] == 123
    assert payload["reasoning_effort"] == "none"
    assert payload["response_format"]["type"] == "json_schema"
    assert payload["response_format"]["json_schema"]["name"] == "quiz_question"
    assert "prompt" in payload["response_format"]["json_schema"]["schema"]["properties"]
    assert captured["headers"]["Authorization"] == "Bearer key"
    assert captured["url"] == "/chat/completions"
    assert captured["client_kwargs"]["timeout"] == 11

    asyncio.run(call_model(settings, [], 2))
    assert captured["payload"]["model"] == "modell-rest"
    assert captured["client_kwargs"]["timeout"] == 22


def test_call_model_meldet_netzwerkfehler(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0

    class BrokenClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            nonlocal calls
            calls += 1
            raise generation.httpx.ConnectError("kaputt")

    async def no_sleep(seconds: float) -> None:
        return None

    monkeypatch.setattr(generation.asyncio, "sleep", no_sleep)
    monkeypatch.setattr(
        generation.httpx, "AsyncClient", lambda **kwargs: BrokenClient()
    )

    with pytest.raises(GenerationError, match="nicht erreichbar"):
        asyncio.run(call_model(Settings(fireworks_api_key="test"), [], 1))
    assert calls == 3


def test_call_model_wiederholt_voruebergehende_http_fehler(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    responses = iter(
        [
            _FakeResponse(429, headers={"retry-after": "0"}),
            _FakeResponse(503),
            _FakeResponse(200, {"choices": [{"message": {"content": "{}"}}]}),
        ]
    )

    class RetryClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            return next(responses)

    async def no_sleep(seconds: float) -> None:
        return None

    monkeypatch.setattr(generation.asyncio, "sleep", no_sleep)
    monkeypatch.setattr(
        generation.httpx, "AsyncClient", lambda **kwargs: RetryClient()
    )

    result = asyncio.run(call_model(Settings(fireworks_api_key="test"), [], 1))

    assert result == "{}"


def test_call_model_wiederholt_nicht_bei_dauerhaften_fehler(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    class ForbiddenClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            nonlocal calls
            calls += 1
            return _FakeResponse(403)

    monkeypatch.setattr(
        generation.httpx, "AsyncClient", lambda **kwargs: ForbiddenClient()
    )

    with pytest.raises(GenerationError, match="403"):
        asyncio.run(call_model(Settings(fireworks_api_key="test"), [], 1))
    assert calls == 1


def test_retry_delay_nutzt_retry_after() -> None:
    settings = Settings(fireworks_api_key="test", model_retry_backoff_seconds=0.5)
    response = _FakeResponse(429, headers={"retry-after": "2"})

    assert generation.retry_delay(settings, 1, response) == 2.0
    assert generation.retry_delay(settings, 1) == 0.5
    assert generation.retry_delay(settings, 2) == 1.0


def test_call_model_wiederholt_abgeschnittene_antwort(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    responses = iter(
        [
            _FakeResponse(
                200,
                {
                    "choices": [
                        {
                            "message": {"content": '{"prompt": "kap'},
                            "finish_reason": "length",
                        }
                    ]
                },
            ),
            _FakeResponse(
                200,
                {"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}]},
            ),
        ]
    )

    class TruncatedClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            return next(responses)

    async def no_sleep(seconds: float) -> None:
        return None

    monkeypatch.setattr(generation.asyncio, "sleep", no_sleep)
    monkeypatch.setattr(
        generation.httpx, "AsyncClient", lambda **kwargs: TruncatedClient()
    )

    assert asyncio.run(call_model(Settings(fireworks_api_key="test"), [], 1)) == "{}"


def test_call_model_wiederholt_leere_antwort(monkeypatch: pytest.MonkeyPatch) -> None:
    responses = iter(
        [
            _FakeResponse(
                200,
                {"choices": [{"message": {"content": ""}, "finish_reason": "stop"}]},
            ),
            _FakeResponse(
                200,
                {"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}]},
            ),
        ]
    )

    class EmptyClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            return next(responses)

    async def no_sleep(seconds: float) -> None:
        return None

    monkeypatch.setattr(generation.asyncio, "sleep", no_sleep)
    monkeypatch.setattr(generation.httpx, "AsyncClient", lambda **kwargs: EmptyClient())

    assert asyncio.run(call_model(Settings(fireworks_api_key="test"), [], 1)) == "{}"


def test_call_model_wiederholt_alle_5xx(monkeypatch: pytest.MonkeyPatch) -> None:
    responses = iter(
        [
            _FakeResponse(501),
            _FakeResponse(200, {"choices": [{"message": {"content": "{}"}}]}),
        ]
    )

    class RetryClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            return next(responses)

    async def no_sleep(seconds: float) -> None:
        return None

    monkeypatch.setattr(generation.asyncio, "sleep", no_sleep)
    monkeypatch.setattr(
        generation.httpx, "AsyncClient", lambda **kwargs: RetryClient()
    )

    assert asyncio.run(call_model(Settings(fireworks_api_key="test"), [], 1)) == "{}"


def test_call_model_wiederholt_ohne_reasoning_effort_bei_400(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payloads: list[dict] = []
    responses = iter(
        [
            _FakeResponse(400),
            _FakeResponse(200, {"choices": [{"message": {"content": "{}"}}]}),
        ]
    )

    class RejectingClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, json=None, headers=None):
            payloads.append(json)
            return next(responses)

    monkeypatch.setattr(
        generation.httpx, "AsyncClient", lambda **kwargs: RejectingClient()
    )
    settings = Settings(fireworks_api_key="test", model_reasoning_effort="none")

    result = asyncio.run(call_model(settings, [], 1))

    assert result == "{}"
    assert payloads[0]["reasoning_effort"] == "none"
    assert "reasoning_effort" not in payloads[1]


def test_call_model_behandelt_null_inhalt_als_leer(monkeypatch: pytest.MonkeyPatch) -> None:
    responses = iter(
        [
            _FakeResponse(
                200,
                {"choices": [{"message": {"content": None}, "finish_reason": "stop"}]},
            ),
            _FakeResponse(
                200,
                {"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}]},
            ),
        ]
    )

    class NullClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            return next(responses)

    async def no_sleep(seconds: float) -> None:
        return None

    monkeypatch.setattr(generation.asyncio, "sleep", no_sleep)
    monkeypatch.setattr(generation.httpx, "AsyncClient", lambda **kwargs: NullClient())

    assert asyncio.run(call_model(Settings(fireworks_api_key="test"), [], 1)) == "{}"


def test_prompt_fordert_skill_und_tiefe_erklaerung() -> None:
    prompt = build_prompt(CONTEXT, 1)

    assert "Kognitive Stufe (skill)" in prompt
    assert "recall" in prompt and "analyze" in prompt
    assert "2–3 Sätze" in prompt


def test_prompt_nutzt_spiel_zeitlimit_als_vorgabe() -> None:
    context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=3,
        time_limit_seconds=45,
    )

    prompt = build_prompt(context, 1)

    assert "time_limit_seconds auf 45 Sekunden" in prompt


def test_fehlendes_zeitlimit_nimmt_spiel_vorgabe(monkeypatch: pytest.MonkeyPatch) -> None:
    without_limit = json.dumps(
        {
            "prompt": "Welcher Teil fängt Licht ein?",
            "options": ["A", "B", "C", "D"],
            "correct_index": 1,
            "explanation": "Weil B.",
        }
    )

    async def fake_call(settings, messages, ordinal):
        return without_limit

    monkeypatch.setattr(generation, "call_model", fake_call)
    context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=1,
        time_limit_seconds=45,
    )

    question, _ = asyncio.run(
        generate_question(Settings(fireworks_api_key="test"), context, 1)
    )

    assert question.time_limit_seconds == 45


def test_modell_darf_zeitlimit_abweichen(monkeypatch: pytest.MonkeyPatch) -> None:
    custom_limit = json.dumps(
        {
            "prompt": "Rechne aus: 2 + 2?",
            "options": ["3", "4", "5", "6"],
            "correct_index": 1,
            "explanation": "Weil 2 + 2 = 4.",
            "time_limit_seconds": 70,
        }
    )

    async def fake_call(settings, messages, ordinal):
        return custom_limit

    monkeypatch.setattr(generation, "call_model", fake_call)
    context = GameContext(
        topic="Mathe",
        grade_level="Klasse 5",
        content_language="de",
        question_count=1,
        time_limit_seconds=30,
    )

    question, _ = asyncio.run(
        generate_question(Settings(fireworks_api_key="test"), context, 1)
    )

    assert question.time_limit_seconds == 70


def test_prompt_enthaelt_kurzmodus() -> None:
    context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=3,
        compact=True,
    )

    prompt = build_prompt(context, 1)

    assert "Kurzmodus" in prompt
    assert "90 Zeichen" in prompt
    assert "time_limit_seconds 10–15" in prompt
    assert "2–3 Sätze" not in prompt
    assert "160 Zeichen" in prompt


def test_kurzmodus_erzwingt_kurze_antworten(monkeypatch: pytest.MonkeyPatch) -> None:
    long_question = json.dumps(
        {
            "prompt": "x" * 120,
            "options": ["A", "B", "C", "D"],
            "correct_index": 1,
            "explanation": "Weil B.",
        }
    )
    short_question = json.dumps(
        {
            "prompt": "Kurz?",
            "options": ["A", "B", "C", "D"],
            "correct_index": 1,
            "explanation": "Weil B.",
            "time_limit_seconds": 12,
        }
    )
    responses = iter([long_question, short_question])

    async def fake_call(settings, messages, ordinal):
        return next(responses)

    monkeypatch.setattr(generation, "call_model", fake_call)
    context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=2,
        compact=True,
    )

    question, attempts = asyncio.run(
        generate_question(Settings(fireworks_api_key="test"), context, 1)
    )

    assert attempts == 2
    assert len(question.prompt) <= 90


def test_kurzmodus_erzwingt_kurzes_zeitlimit(monkeypatch: pytest.MonkeyPatch) -> None:
    slow_question = json.dumps(
        {
            "prompt": "Kurz?",
            "options": ["A", "B", "C", "D"],
            "correct_index": 1,
            "explanation": "Weil B.",
            "time_limit_seconds": 20,
        }
    )
    fast_question = json.dumps(
        {
            "prompt": "Kurz?",
            "options": ["A", "B", "C", "D"],
            "correct_index": 1,
            "explanation": "Weil B.",
            "time_limit_seconds": 12,
        }
    )
    responses = iter([slow_question, fast_question])

    async def fake_call(settings, messages, ordinal):
        return next(responses)

    monkeypatch.setattr(generation, "call_model", fake_call)
    context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=2,
        compact=True,
    )

    question, attempts = asyncio.run(
        generate_question(Settings(fireworks_api_key="test"), context, 1)
    )

    assert attempts == 2
    assert question.time_limit_seconds == 12


def test_prompt_fordert_ordering_und_anagram_an() -> None:
    ordering_context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=2,
        question_types=("ordering",),
    )
    anagram_context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=2,
        question_types=("anagram",),
    )

    ordering_prompt = build_prompt(ordering_context, 1)
    anagram_prompt = build_prompt(anagram_context, 1)
    assert "Fragetyp: ordering" in ordering_prompt
    assert "Optionen müssen eindeutig" in ordering_prompt
    assert "Fragetyp: anagram" in anagram_prompt
    assert "solution" in anagram_prompt
    assert "2–30 Zeichen" in anagram_prompt
    assert "Optionen müssen eindeutig" not in anagram_prompt
    assert "naheliegendste falsche Antwort" not in ordering_prompt
    assert "naheliegendste falsche Antwort" not in anagram_prompt
