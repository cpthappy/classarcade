"""Fragetypen Kurzantwort (short_answer) und Zahl mit Toleranz (numeric)."""

from __future__ import annotations

import json
from uuid import uuid4

import pytest
from pydantic import ValidationError

from schemas.game import (
    PublicQuizRaceGame,
    QuizQuestion,
    QuizRaceGame,
)


def _answer(client, game_id, given, player_id=None, item="q1"):
    return client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(player_id or uuid4()),
            "player_name": "Anna",
            "item_ref": item,
            "given": given,
        },
    )


def _short_answer(**overrides) -> dict:
    payload = {
        "ordinal": 1,
        "type": "short_answer",
        "prompt": "Welches Wort beschreibt die Lichtreaktion?",
        "accepted_answers": ["Photosynthese", "Fotosynthese"],
        "explanation": "Weil.",
    }
    payload.update(overrides)
    return payload


def _numeric(**overrides) -> dict:
    payload = {
        "ordinal": 1,
        "type": "numeric",
        "prompt": "Berechne 6 mal 7.",
        "correct_value": 42,
        "tolerance": 0.5,
        "explanation": "Weil.",
    }
    payload.update(overrides)
    return payload


def test_short_answer_schema_regeln() -> None:
    question = QuizQuestion.model_validate(_short_answer())
    assert question.type == "short_answer"
    assert question.accepted_answers == ["Photosynthese", "Fotosynthese"]

    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_short_answer(accepted_answers=None))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_short_answer(accepted_answers=[]))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_short_answer(accepted_answers=["Licht", "  "]))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_short_answer(accepted_answers=["Licht", "licht"]))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_short_answer(accepted_answers=["a b", "a  b"]))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_short_answer(accepted_answers=["a b", "A B"]))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_short_answer(accepted_answers=["x" * 61]))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_short_answer(options=["A", "B"]))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_short_answer(correct_index=0))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_short_answer(correct_value=True))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_short_answer(tolerance=0.5))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_short_answer(text="A {{1}}"))


def test_numeric_schema_regeln() -> None:
    question = QuizQuestion.model_validate(_numeric())
    assert question.correct_value == 42
    assert question.tolerance == 0.5

    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_numeric(correct_value=None))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_numeric(correct_value=True))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_numeric(correct_value="42"))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_numeric(correct_value=float("inf")))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_numeric(correct_value=10**400))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_numeric(tolerance=10**400))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_numeric(tolerance=None))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_numeric(tolerance=-0.1))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_numeric(tolerance=True))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_numeric(tolerance=float("nan")))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_numeric(options=["A", "B"]))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_numeric(correct_index=0))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_numeric(accepted_answers=["42"]))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_numeric(text="A {{1}}"))


def test_true_false_braucht_weiterhin_bool() -> None:
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(
            {
                "ordinal": 1,
                "type": "true_false",
                "prompt": "Aussage",
                "correct_value": 1,
                "explanation": "Weil.",
            }
        )
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(
            {
                "ordinal": 1,
                "type": "true_false",
                "prompt": "Aussage",
                "correct_value": True,
                "tolerance": 0,
                "explanation": "Weil.",
            }
        )


def test_short_answer_und_numeric_public_ohne_loesungen() -> None:
    data = {
        "schema_version": 1,
        "game_id": str(uuid4()),
        "type": "quiz_race",
        "title": "Test",
        "content_language": "de",
        "ui_language": "de",
        "grade_level": "Klasse 7",
        "questions": [_short_answer(), _numeric(ordinal=2)],
    }
    game = QuizRaceGame.model_validate(data)
    public = game.to_public().model_dump(mode="json")
    dumped = json.dumps(public)

    for field in ("accepted_answers", "correct_value", "tolerance", "explanation"):
        assert field not in dumped
    assert "Photosynthese" not in dumped
    assert public["questions"][0]["type"] == "short_answer"
    assert public["questions"][0]["options"] == []
    assert public["questions"][1]["type"] == "numeric"
    assert public["questions"][1]["options"] == []

    with pytest.raises(ValidationError):
        PublicQuizRaceGame.model_validate(
            {**public, "questions": [{**public["questions"][0], "accepted_answers": ["x"]}]}
        )

    schema = QuizRaceGame.model_json_schema()
    question_props = schema["$defs"]["QuizQuestion"]["properties"]
    public_props = PublicQuizRaceGame.model_json_schema()["$defs"]["PublicQuestion"][
        "properties"
    ]
    for field in ("accepted_answers", "correct_value", "tolerance"):
        assert field in question_props
        assert field not in public_props


def test_short_answer_bewertung_case_insensitiv() -> None:
    question = QuizQuestion.model_validate(_short_answer())
    assert question.is_correct_given({"text": "photosynthese"})
    assert question.is_correct_given({"text": "FOTOSYNTHESE"})
    assert question.is_correct_given({"text": "  fotosynthese  "})
    assert question.is_correct_given({"text": "fotosynthese"})
    assert not question.is_correct_given({"text": "licht"})
    assert not question.is_correct_given({"text": ""})
    assert not question.is_correct_given({"index": 0})


def test_numeric_bewertung_und_toleranzgrenzen() -> None:
    question = QuizQuestion.model_validate(_numeric())
    assert question.is_correct_given({"value": 42})
    assert question.is_correct_given({"value": 42.0})
    assert question.is_correct_given({"value": 42.5})
    assert question.is_correct_given({"value": 41.5})
    assert not question.is_correct_given({"value": 42.51})
    assert not question.is_correct_given({"value": 41.49})
    assert not question.is_correct_given({"value": True})
    assert not question.is_correct_given({"value": "42"})
    assert not question.is_correct_given({"value": float("nan")})
    assert not question.is_correct_given({"value": 10**400})

    # Dezimalgrenze exakt: 3,14 plus 0,01 ergibt 3,15 ohne Gleitkommafehler.
    precise = QuizQuestion.model_validate(
        _numeric(correct_value=3.14, tolerance=0.01)
    )
    assert precise.is_correct_given({"value": 3.15})
    assert precise.is_correct_given({"value": 3.13})
    assert not precise.is_correct_given({"value": 3.16})

    exact = QuizQuestion.model_validate(_numeric(correct_value=42, tolerance=0))
    assert exact.is_correct_given({"value": 42})
    assert not exact.is_correct_given({"value": 42.0001})


def test_short_answer_api_flow(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["short_answer"])
    play = test_app.client.get(f"/games/{game_id}/play").json()
    question = play["game"]["questions"][0]

    assert question["type"] == "short_answer"
    assert question["options"] == []
    assert "accepted_answers" not in question
    assert "correct_value" not in question
    assert "tolerance" not in question
    assert "Fotosynthese" not in json.dumps(play)

    right = _answer(test_app.client, game_id, {"text": "photosynthese"})
    assert right.status_code == 200
    body = right.json()
    assert body["correct"] is True
    assert body["points"] == 1
    assert body["accepted_answers"] == ["Photosynthese", "Fotosynthese"]
    assert body["correct_value"] is None
    assert body["tolerance"] is None
    assert body["solution"] is None

    assert _answer(test_app.client, game_id, {"text": "FOTOSYNTHESE"}).json()["correct"]
    assert _answer(test_app.client, game_id, {"text": "fotosynthese"}).json()["correct"]
    assert _answer(test_app.client, game_id, {"text": "  photosynthese  "}).json()[
        "correct"
    ]
    assert not _answer(test_app.client, game_id, {"text": "Licht"}).json()["correct"]

    for bad_text in ("", "   "):
        assert _answer(test_app.client, game_id, {"text": bad_text}).status_code == 422
    wrong_shape = _answer(test_app.client, game_id, {"index": 0})
    assert wrong_shape.status_code == 422
    assert wrong_shape.json()["error"]["code"] == "validation_error"


def test_short_answer_idempotenz_ignoriert_schreibweise(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["short_answer"])
    player_id = uuid4()

    first = _answer(
        test_app.client, game_id, {"text": "Photosynthese"}, player_id=player_id
    )
    second = _answer(
        test_app.client, game_id, {"text": "photosynthese"}, player_id=player_id
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json() == first.json()


def test_numeric_api_flow(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["numeric"])
    play = test_app.client.get(f"/games/{game_id}/play").json()
    question = play["game"]["questions"][0]

    assert question["type"] == "numeric"
    assert question["options"] == []
    assert "correct_value" not in question
    assert "tolerance" not in question

    right = _answer(test_app.client, game_id, {"value": 42})
    assert right.status_code == 200
    body = right.json()
    assert body["correct"] is True
    assert body["points"] == 1
    assert body["correct_value"] == 42
    assert body["tolerance"] == 0.5
    assert body["accepted_answers"] is None
    assert body["solution"] is None

    assert _answer(test_app.client, game_id, {"value": 42.5}).json()["correct"]
    assert _answer(test_app.client, game_id, {"value": 41.5}).json()["correct"]
    assert not _answer(test_app.client, game_id, {"value": 42.51}).json()["correct"]
    assert not _answer(test_app.client, game_id, {"value": 41.49}).json()["correct"]

    for bad in ({"value": "42"}, {"value": True}, {"text": "42"}, {"value": None}):
        response = _answer(test_app.client, game_id, bad)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "validation_error"

    huge = _answer(test_app.client, game_id, {"value": 10**400})
    assert huge.status_code == 422
    assert huge.json()["error"]["code"] == "validation_error"


def test_numeric_idempotenz_int_und_float(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["numeric"])
    player_id = uuid4()

    first = _answer(test_app.client, game_id, {"value": 42}, player_id=player_id)
    second = _answer(test_app.client, game_id, {"value": 42.0}, player_id=player_id)

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json() == first.json()


def test_results_mit_short_answer_und_numeric(test_app) -> None:
    game_id, token = test_app.create_game_row(
        count=2, question_types=["short_answer", "numeric"]
    )
    player_id = uuid4()
    first = _answer(
        test_app.client,
        game_id,
        {"text": "FOTOSYNTHESE"},
        player_id=player_id,
        item="q1",
    )
    assert first.status_code == 200
    second = _answer(
        test_app.client, game_id, {"value": 42.5}, player_id=player_id, item="q2"
    )
    assert second.status_code == 200

    response = test_app.client.get(f"/results/{token}")

    assert response.status_code == 200
    body = response.json()
    short_answer, numeric = body["questions"]
    assert short_answer["type"] == "short_answer"
    assert short_answer["accepted_answers"] == ["Photosynthese", "Fotosynthese"]
    assert short_answer["correct_value"] is None
    assert short_answer["tolerance"] is None
    assert short_answer["given_counts"] == []
    assert numeric["type"] == "numeric"
    assert numeric["correct_value"] == 42
    assert numeric["tolerance"] == 0.5
    assert numeric["accepted_answers"] is None
    assert numeric["given_counts"] == []
    answers = body["players"][0]["answers"]
    assert answers[0]["given_text"] == "fotosynthese"
    assert answers[0]["given_number"] is None
    assert answers[1]["given_number"] == 42.5
    assert answers[1]["given_text"] is None
    assert body["players"][0]["score"] == 2


def test_prompt_fordert_short_answer_und_numeric() -> None:
    from app.services.generation import GameContext, build_prompt

    for question_type, needle in [
        ("short_answer", "Fragetyp: short_answer"),
        ("numeric", "Fragetyp: numeric"),
    ]:
        context = GameContext(
            topic="Photosynthese",
            grade_level="Klasse 7",
            content_language="de",
            question_count=2,
            question_types=(question_type,),
        )
        prompt = build_prompt(context, 1)
        assert needle in prompt
        assert "naheliegendste falsche Antwort" not in prompt
        assert "Optionen müssen eindeutig" not in prompt

    short_context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=2,
        question_types=("short_answer",),
    )
    assert "accepted_answers" in build_prompt(short_context, 1)

    numeric_context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=2,
        question_types=("numeric",),
    )
    numeric_prompt = build_prompt(numeric_context, 1)
    assert "correct_value" in numeric_prompt
    assert "tolerance" in numeric_prompt

    compact_context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=2,
        question_types=("short_answer",),
        compact=True,
    )
    assert "Jede akzeptierte Antwort höchstens 30 Zeichen" in build_prompt(
        compact_context, 1
    )
