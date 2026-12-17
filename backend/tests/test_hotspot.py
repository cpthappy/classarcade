"""Fragetyp Hotspot: Zielbereich auf einem Diagramm (#70)."""

from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from schemas.game import QuizQuestion


def _payload(**overrides) -> dict:
    payload = {
        "ordinal": 1,
        "type": "hotspot",
        "prompt": "Tippe auf das Blatt im Diagramm.",
        "diagram_svg": (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
            '<rect x="10" y="10" width="80" height="80" fill="#9be7a0"/>'
            "</svg>"
        ),
        "alt_text": "Diagramm einer Pflanze",
        "hotspot": {"x": 0.5, "y": 0.5, "radius": 0.1},
        "explanation": "Das Blatt ist in der Mitte.",
    }
    payload.update(overrides)
    return payload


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


def test_hotspot_schema_regeln() -> None:
    question = QuizQuestion.model_validate(_payload())
    assert question.type == "hotspot"
    assert question.hotspot is not None

    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_payload(diagram_svg=None, alt_text=None))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_payload(hotspot=None))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_payload(hotspot={"x": 1.2, "y": 0.5, "radius": 0.1}))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_payload(options=["A", "B"]))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_payload(correct_index=0))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(
            _payload(
                text="A {{1}}",
                blanks=[{"options": ["x", "y"], "correct_index": 0}],
            )
        )
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_payload(correct_value=True))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_payload(hotspot={"x": 0.5, "y": 0.5, "radius": 0.005}))
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(_payload(hotspot={"x": 0.5, "y": 0.5, "radius": 0.6}))


def test_hotspot_bewertung_grenzen() -> None:
    question = QuizQuestion.model_validate(_payload())
    assert question.is_correct_given({"x": 0.5, "y": 0.5})
    assert question.is_correct_given({"x": 0.55, "y": 0.5})
    assert question.is_correct_given({"x": 0.6, "y": 0.5})
    assert not question.is_correct_given({"x": 0.61, "y": 0.5})
    assert not question.is_correct_given({"x": True, "y": 0.5})
    assert not question.is_correct_given({"x": "0.5", "y": 0.5})


def test_hotspot_api_flow(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["hotspot"])
    play = test_app.client.get(f"/games/{game_id}/play").json()
    question = play["game"]["questions"][0]
    assert question["type"] == "hotspot"
    assert question["options"] == []
    assert "hotspot" not in question
    assert "diagram_svg" in question and question["alt_text"] == "Diagramm einer Pflanze"

    right = _answer(test_app.client, game_id, {"x": 0.52, "y": 0.5})
    assert right.status_code == 200
    body = right.json()
    assert body["correct"] is True
    assert body["points"] == 1
    assert body["correct_hotspot"] == {"x": 0.5, "y": 0.5, "radius": 0.1}

    wrong = _answer(test_app.client, game_id, {"x": 0.9, "y": 0.9})
    assert wrong.json()["correct"] is False
    assert wrong.json()["points"] == 0

    for bad in (
        {"x": 1.2, "y": 0.5},
        {"x": -0.1, "y": 0.5},
        {"x": None, "y": 0.5},
        {"x": True, "y": 0.5},
        {"index": 0},
    ):
        assert _answer(test_app.client, game_id, bad).status_code == 422


def test_results_mit_hotspot(test_app) -> None:
    game_id, token = test_app.create_game_row(count=1, question_types=["hotspot"])
    player = uuid4()
    _answer(test_app.client, game_id, {"x": 0.52, "y": 0.5}, player_id=player)

    body = test_app.client.get(f"/results/{token}").json()
    question = body["questions"][0]
    assert question["type"] == "hotspot"
    assert question["hotspot"] == {"x": 0.5, "y": 0.5, "radius": 0.1}
    assert question["given_counts"] == []
    answer = body["players"][0]["answers"][0]
    assert answer["given_x"] == 0.52
    assert answer["given_y"] == 0.5


def test_sieben_fragetypen_erlaubt(test_app) -> None:
    types = [
        "single_choice",
        "multi_select",
        "ordering",
        "anagram",
        "true_false",
        "cloze",
        "hotspot",
    ]
    response = test_app.client.post(
        "/games",
        json={
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": 7,
            "content_language": "de",
            "ui_language": "de",
            "question_types": types,
        },
    )
    assert response.status_code == 201

    too_many = test_app.client.post(
        "/games",
        json={
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": 7,
            "content_language": "de",
            "ui_language": "de",
            "question_types": [*types, "single_choice"],
        },
    )
    assert too_many.status_code == 422


def test_prompt_fordert_hotspot_an() -> None:
    from app.services.generation import GameContext, build_prompt

    context = GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=2,
        question_types=("hotspot",),
    )
    prompt = build_prompt(context, 1)
    assert "Fragetyp: hotspot" in prompt
    assert "diagram_svg" in prompt
    assert "Optionen müssen eindeutig" not in prompt
    assert "naheliegendste falsche Antwort" not in prompt

    compact_prompt = build_prompt(
        GameContext(
            topic="Photosynthese",
            grade_level="Klasse 7",
            content_language="de",
            question_count=2,
            question_types=("hotspot",),
            compact=True,
        ),
        1,
    )
    assert "warum die Lösung stimmt" in compact_prompt
    assert "Fragetyp: hotspot" in compact_prompt
