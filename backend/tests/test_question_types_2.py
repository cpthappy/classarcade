"""Fragetypen Richtig/Falsch (true_false) und Lückentext (cloze)."""

from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from schemas.game import QuizQuestion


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


def test_true_false_schema_regeln() -> None:
    question = QuizQuestion.model_validate(
        {
            "ordinal": 1,
            "type": "true_false",
            "prompt": "Pflanzen betreiben Photosynthese.",
            "correct_value": False,
            "explanation": "Weil.",
        }
    )
    assert question.correct_value is False

    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(
            {
                "ordinal": 1,
                "type": "true_false",
                "prompt": "Aussage",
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
                "options": ["A", "B"],
                "explanation": "Weil.",
            }
        )


def test_cloze_schema_regeln() -> None:
    question = QuizQuestion.model_validate(
        {
            "ordinal": 1,
            "type": "cloze",
            "prompt": "Ergänze.",
            "text": "A {{1}} B {{2}}",
            "blanks": [
                {"options": ["x", "y"], "correct_index": 0},
                {"options": ["p", "q"], "correct_index": 1},
            ],
            "explanation": "Weil.",
        }
    )
    assert len(question.blanks or []) == 2

    # Platzhalter passen nicht zu blanks
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(
            {
                "ordinal": 1,
                "type": "cloze",
                "prompt": "Ergänze.",
                "text": "A {{1}} B",
                "blanks": [
                    {"options": ["x", "y"], "correct_index": 0},
                    {"options": ["p", "q"], "correct_index": 1},
                ],
                "explanation": "Weil.",
            }
        )
    # options auf cloze verboten
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(
            {
                "ordinal": 1,
                "type": "cloze",
                "prompt": "Ergänze.",
                "text": "A {{1}}",
                "blanks": [{"options": ["x", "y"], "correct_index": 0}],
                "options": ["A", "B"],
                "explanation": "Weil.",
            }
        )


def test_true_false_api_flow(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["true_false"])
    play = test_app.client.get(f"/games/{game_id}/play").json()
    question = play["game"]["questions"][0]
    assert question["type"] == "true_false"
    assert question["options"] == []
    assert "correct_value" not in question

    right = _answer(test_app.client, game_id, {"value": True})
    assert right.status_code == 200
    body = right.json()
    assert body["correct"] is True
    assert body["correct_value"] is True
    assert body["points"] == 1

    wrong = _answer(test_app.client, game_id, {"value": False})
    assert wrong.json()["correct"] is False

    wrong_shape = _answer(test_app.client, game_id, {"index": 0})
    assert wrong_shape.status_code == 422


def test_cloze_api_flow(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["cloze"])
    play = test_app.client.get(f"/games/{game_id}/play").json()
    question = play["game"]["questions"][0]
    assert question["type"] == "cloze"
    assert question["text"] == "Pflanzen brauchen {{1}} und {{2}}."
    assert question["blanks"] == [
        {"options": ["Licht", "Sand"]},
        {"options": ["Wasser", "Stein"]},
    ]
    assert question["options"] == []

    right = _answer(test_app.client, game_id, {"blanks": [0, 0]})
    assert right.status_code == 200
    body = right.json()
    assert body["correct"] is True
    assert body["correct_blanks"] == [0, 0]
    assert body["blank_results"] == [True, True]
    assert body["points"] == 1

    partial = _answer(test_app.client, game_id, {"blanks": [0, 1]})
    partial_body = partial.json()
    assert partial_body["correct"] is False
    assert partial_body["points"] == 0
    assert partial_body["blank_results"] == [True, False]

    too_few = _answer(test_app.client, game_id, {"blanks": [0]})
    assert too_few.status_code == 422
    out_of_range = _answer(test_app.client, game_id, {"blanks": [0, 9]})
    assert out_of_range.status_code == 422
    wrong_shape = _answer(test_app.client, game_id, {"index": 0})
    assert wrong_shape.status_code == 422


def test_cloze_idempotenz(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["cloze"])
    player_id = uuid4()

    first = _answer(test_app.client, game_id, {"blanks": [0, 0]}, player_id=player_id)
    second = _answer(test_app.client, game_id, {"blanks": [0, 0]}, player_id=player_id)

    assert second.status_code == 200
    assert second.json() == first.json()


def test_results_mit_true_false_und_cloze(test_app) -> None:
    game_id, token = test_app.create_game_row(
        count=2, question_types=["true_false", "cloze"]
    )
    player_id = uuid4()
    _answer(test_app.client, game_id, {"value": True}, player_id=player_id, item="q1")
    _answer(test_app.client, game_id, {"blanks": [0, 1]}, player_id=player_id, item="q2")

    response = test_app.client.get(f"/results/{token}")

    assert response.status_code == 200
    body = response.json()
    true_false, cloze = body["questions"]
    assert true_false["type"] == "true_false"
    assert true_false["correct_value"] is True
    assert true_false["given_counts"] == [0, 1]
    assert cloze["type"] == "cloze"
    assert cloze["text"] == "Pflanzen brauchen {{1}} und {{2}}."
    assert cloze["blanks"] == [["Licht", "Sand"], ["Wasser", "Stein"]]
    assert cloze["correct_blanks"] == [0, 0]
    assert cloze["blank_counts"] == [[1, 0], [0, 1]]
    answers = body["players"][0]["answers"]
    assert answers[0]["given_value"] is True
    assert answers[1]["given_blanks"] == [0, 1]


def test_prompt_fordert_true_false_und_cloze() -> None:
    from app.services.generation import GameContext, build_prompt

    for question_type, needle in [
        ("true_false", "Fragetyp: true_false"),
        ("cloze", "Fragetyp: cloze"),
    ]:
        context = GameContext(
            topic="Photosynthese",
            grade_level="Klasse 7",
            content_language="de",
            question_count=2,
            question_types=(question_type,),
        )
        assert needle in build_prompt(context, 1)


def test_prompt_cloze_im_kurzmodus_nennt_laengengrenzen() -> None:
    from app.services.generation import GameContext, build_prompt

    context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=2,
        question_types=("cloze",),
        compact=True,
    )
    prompt = build_prompt(context, 1)

    assert "Lückentext höchstens 160 Zeichen" in prompt
    assert "Optionen je Lücke höchstens 30 Zeichen" in prompt
