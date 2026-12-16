"""Neue Fragetypen: Sortieren (ordering) und Anagramm (anagram)."""

from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from schemas.game import (
    QuizQuestion,
    correct_public_order,
    ordering_public_indices,
    scramble_letters,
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


def test_ordering_mischung_ist_deterministisch_und_nicht_loesung() -> None:
    game_id = uuid4()
    order = ordering_public_indices(game_id, 1, 4)

    assert sorted(order) == [0, 1, 2, 3]
    assert order != [0, 1, 2, 3]
    assert order == ordering_public_indices(game_id, 1, 4)

    inverse = correct_public_order(game_id, 1, 4)
    assert inverse == [order.index(index) for index in range(4)]


def test_anagram_mischung_ist_deterministisch_und_anders() -> None:
    game_id = uuid4()
    scrambled = scramble_letters(game_id, 1, "Photosynthese")

    assert sorted(scrambled) == sorted("Photosynthese")
    assert scrambled.casefold() != "photosynthese"
    assert scrambled == scramble_letters(game_id, 1, "Photosynthese")


def test_ordering_und_anagram_schema_regeln() -> None:
    ordering = QuizQuestion.model_validate(
        {
            "ordinal": 1,
            "type": "ordering",
            "prompt": "Sortiere",
            "options": ["A", "B", "C"],
            "explanation": "Weil.",
        }
    )
    assert ordering.type == "ordering"

    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(
            {
                "ordinal": 1,
                "type": "ordering",
                "prompt": "Sortiere",
                "options": ["A", "B"],
                "explanation": "Weil.",
            }
        )

    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(
            {
                "ordinal": 1,
                "type": "ordering",
                "prompt": "Sortiere",
                "options": ["A", "B", "C"],
                "correct_index": 0,
                "explanation": "Weil.",
            }
        )

    anagram = QuizQuestion.model_validate(
        {
            "ordinal": 1,
            "type": "anagram",
            "prompt": "Welches Wort?",
            "solution": "Licht",
            "explanation": "Weil.",
        }
    )
    assert anagram.solution == "Licht"

    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(
            {
                "ordinal": 1,
                "type": "anagram",
                "prompt": "Welches Wort?",
                "solution": "Licht",
                "options": ["A", "B"],
                "explanation": "Weil.",
            }
        )

    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(
            {
                "ordinal": 1,
                "type": "anagram",
                "prompt": "Welches Wort?",
                "solution": "zwei worte",
                "explanation": "Weil.",
            }
        )

    for same in ("aa", "eee"):
        with pytest.raises(ValidationError):
            QuizQuestion.model_validate(
                {
                    "ordinal": 1,
                    "type": "anagram",
                    "prompt": "Welches Wort?",
                    "solution": same,
                    "explanation": "Weil.",
                }
            )
        assert scramble_letters(uuid4(), 1, same) == same


def test_ordering_api_flow(test_app) -> None:
    game_id, token = test_app.create_game_row(count=1, question_types=["ordering"])
    play = test_app.client.get(f"/games/{game_id}/play").json()
    question = play["game"]["questions"][0]

    assert question["type"] == "ordering"
    assert sorted(question["options"]) == sorted(["Licht", "Wasser", "Glucose"])
    assert question["options"] != ["Licht", "Wasser", "Glucose"]

    shuffled = ordering_public_indices(game_id, 1, 3)
    correct_order = [shuffled.index(index) for index in range(3)]

    right = _answer(test_app.client, game_id, {"order": correct_order})
    assert right.status_code == 200
    body = right.json()
    assert body["correct"] is True
    assert body["points"] == 1
    assert body["correct_order"] == correct_order
    assert body["correct_index"] is None

    wrong = _answer(test_app.client, game_id, {"order": list(reversed(correct_order))})
    assert wrong.json()["correct"] is False

    for bad in ([0, 0, 1], [-1, 0, 1], [0, 1, 5], [], [0, 1]):
        assert _answer(test_app.client, game_id, {"order": bad}).status_code == 422

    wrong_shape = _answer(test_app.client, game_id, {"index": 0})
    assert wrong_shape.status_code == 422


def test_anagram_api_flow(test_app) -> None:
    game_id, token = test_app.create_game_row(count=1, question_types=["anagram"])
    play = test_app.client.get(f"/games/{game_id}/play").json()
    question = play["game"]["questions"][0]

    assert question["type"] == "anagram"
    assert question["options"] == []
    assert sorted(question["scrambled"]) == sorted("Photosynthese")
    assert "solution" not in question

    right = _answer(test_app.client, game_id, {"text": "photosynthese"})
    assert right.status_code == 200
    body = right.json()
    assert body["correct"] is True
    assert body["solution"] == "Photosynthese"
    assert body["correct_order"] is None

    wrong = _answer(test_app.client, game_id, {"text": "falsch"})
    assert wrong.json()["correct"] is False

    for bad_text in ("", "   "):
        assert _answer(test_app.client, game_id, {"text": bad_text}).status_code == 422

    wrong_shape = _answer(test_app.client, game_id, {"index": 0})
    assert wrong_shape.status_code == 422


def test_anagram_idempotenz_ignoriert_grossschreibung(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["anagram"])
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


def test_results_mit_ordering_und_anagram(test_app) -> None:
    game_id, token = test_app.create_game_row(
        count=2, question_types=["ordering", "anagram"]
    )
    shuffled = ordering_public_indices(game_id, 1, 3)
    correct_order = [shuffled.index(index) for index in range(3)]
    player_id = uuid4()
    first = _answer(
        test_app.client, game_id, {"order": correct_order}, player_id=player_id, item="q1"
    )
    assert first.status_code == 200, first.json()
    _answer(
        test_app.client,
        game_id,
        {"text": "Photosynthese"},
        player_id=player_id,
        item="q2",
    )

    response = test_app.client.get(f"/results/{token}")

    assert response.status_code == 200
    body = response.json()
    ordering, anagram = body["questions"]
    assert ordering["type"] == "ordering"
    assert ordering["options"] == ["Licht", "Wasser", "Glucose"]
    assert ordering["correct_order"] == [0, 1, 2]
    assert ordering["given_counts"] == [1, 1, 1]
    assert anagram["type"] == "anagram"
    assert anagram["options"] == []
    assert anagram["solution"] == "Photosynthese"
    assert anagram["given_counts"] == []
    answers = body["players"][0]["answers"]
    assert answers[0]["given_order"] is not None
    assert answers[1]["given_text"] == "photosynthese"
