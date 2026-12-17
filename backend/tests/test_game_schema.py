"""Tests für Spiel-JSON v1 — der Vertrag zwischen Stream A und B."""

from __future__ import annotations

import json
import uuid

import pytest
from pydantic import ValidationError

from schemas.game import (
    SCHEMA_VERSION,
    GeneratedQuestion,
    PublicQuizRaceGame,
    QuizQuestion,
    QuizRaceGame,
)


def payload() -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "game_id": str(uuid.uuid4()),
        "type": "quiz_race",
        "title": "Photosynthese-Quiz",
        "content_language": "de",
        "ui_language": "de",
        "grade_level": "Klasse 7",
        "questions": [
            {
                "ordinal": 1,
                "prompt": "Welcher Teil der Pflanze fängt Licht ein?",
                "options": ["Wurzel", "Stängel", "Blatt", "Blüte"],
                "correct_index": 2,
                "explanation": "Das Blatt enthält Chloroplasten.",
            },
            {
                "ordinal": 2,
                "prompt": "Was nimmt die Pflanze aus der Luft auf?",
                "options": ["Sauerstoff", "CO2", "Stickstoff"],
                "correct_index": 1,
                "explanation": "CO2 wird für die Photosynthese gebraucht.",
                "time_limit_seconds": 30,
            },
        ],
    }


def test_valid_game_baut_und_roundtrip() -> None:
    game = QuizRaceGame.model_validate(payload())

    assert game.type == "quiz_race"
    assert game.questions[1].time_limit_seconds == 30
    assert game.questions[0].time_limit_seconds == 20  # Default

    wieder = QuizRaceGame.model_validate_json(game.model_dump_json())
    assert wieder == game


def test_correct_index_ausserhalb_wird_abgelehnt() -> None:
    data = payload()
    data["questions"][0]["correct_index"] = 4

    with pytest.raises(ValidationError, match="correct_index"):
        QuizRaceGame.model_validate(data)


def test_doppelte_optionen_werden_abgelehnt() -> None:
    data = payload()
    data["questions"][0]["options"] = ["Blatt", "Blatt", "Wurzel"]

    with pytest.raises(ValidationError, match="eindeutig"):
        QuizRaceGame.model_validate(data)


def test_ordinal_muss_lueckenlos_sein() -> None:
    data = payload()
    data["questions"][1]["ordinal"] = 3

    with pytest.raises(ValidationError, match="lückenlos"):
        QuizRaceGame.model_validate(data)


def test_zusatzfelder_werden_abgelehnt() -> None:
    data = payload()
    data["questions"][0]["hint"] = "steht so nicht im Schema"

    with pytest.raises(ValidationError):
        QuizRaceGame.model_validate(data)


def test_diagramm_braucht_alt_text() -> None:
    data = payload()
    data["questions"][0]["diagram_svg"] = (
        '<svg xmlns="http://www.w3.org/2000/svg"><rect width="10" height="10"/></svg>'
    )

    with pytest.raises(ValidationError, match="alt_text"):
        QuizRaceGame.model_validate(data)


def test_diagramm_wird_bereinigt_und_ausgeliefert() -> None:
    data = payload()
    data["questions"][0]["diagram_svg"] = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
        '<rect width="10" height="10" onload="alert(1)"/></svg>'
    )
    data["questions"][0]["alt_text"] = "Ein Quadrat"

    game = QuizRaceGame.model_validate(data)
    public = game.to_public().model_dump(mode="json")

    assert game.questions[0].format == "markdown"
    assert "onload" not in (game.questions[0].diagram_svg or "")
    assert public["questions"][0]["diagram_svg"]
    assert public["questions"][0]["alt_text"] == "Ein Quadrat"


def test_unsicheres_diagramm_wird_abgelehnt() -> None:
    data = payload()
    data["questions"][0]["diagram_svg"] = (
        '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    )
    data["questions"][0]["alt_text"] = "Böses Diagramm"

    with pytest.raises(ValidationError, match="diagram_svg"):
        QuizRaceGame.model_validate(data)


def test_multi_select_braucht_zwei_indices() -> None:
    data = payload()
    data["questions"][0].update(
        {"type": "multi_select", "correct_indices": [1], "correct_index": None}
    )

    with pytest.raises(ValidationError, match="correct_indices"):
        QuizRaceGame.model_validate(data)


def test_multi_select_lehnt_correct_index_ab() -> None:
    data = payload()
    data["questions"][0].update(
        {"type": "multi_select", "correct_indices": [0, 1], "correct_index": 0}
    )

    with pytest.raises(ValidationError, match="correct_index"):
        QuizRaceGame.model_validate(data)


def test_multi_select_wird_oeffentlich_ohne_loesung() -> None:
    data = payload()
    data["questions"][0].update(
        {"type": "multi_select", "correct_indices": [0, 2], "correct_index": None}
    )

    game = QuizRaceGame.model_validate(data)
    public = game.to_public().model_dump(mode="json")

    assert public["questions"][0]["type"] == "multi_select"
    assert "correct_indices" not in public["questions"][0]
    assert game.questions[0].is_correct_given({"indices": [2, 0]})
    assert not game.questions[0].is_correct_given({"indices": [0]})


def test_spieler_sicht_enthaelt_keine_loesungen() -> None:
    game = QuizRaceGame.model_validate(payload())
    public = game.to_public()

    dumped = public.model_dump(mode="json")
    assert "correct_index" not in json.dumps(dumped)
    assert "explanation" not in json.dumps(dumped)
    assert len(public.questions) == len(game.questions)

    # Die Spieler-Sicht lehnt Lösungsfelder aktiv ab (extra="forbid").
    with pytest.raises(ValidationError):
        PublicQuizRaceGame.model_validate(
            {**dumped, "questions": [{**dumped["questions"][0], "correct_index": 0}]}
        )


def test_is_correct_prueft_gegen_loesung() -> None:
    game = QuizRaceGame.model_validate(payload())

    assert game.question(1).is_correct(2)
    assert not game.question(1).is_correct(0)
    with pytest.raises(KeyError):
        game.question(99)


def test_json_schema_ist_renderer_vertrag() -> None:
    schema = QuizRaceGame.model_json_schema()

    assert schema["properties"]["type"]["const"] == "quiz_race"
    assert schema["properties"]["game_id"]["format"] == "uuid"
    assert "correct_index" in schema["$defs"]["QuizQuestion"]["properties"]
    public_props = PublicQuizRaceGame.model_json_schema()["$defs"]["PublicQuestion"]["properties"]
    assert "correct_index" not in public_props
    assert "explanation" not in public_props


def test_generated_question_ist_quiz_question_ohne_ordinal() -> None:
    quiz_fields = set(QuizQuestion.model_json_schema()["properties"])
    generated_fields = set(GeneratedQuestion.model_json_schema()["properties"])

    assert generated_fields == quiz_fields - {"ordinal"}
    question = {key: value for key, value in payload()["questions"][0].items() if key != "ordinal"}
    assert GeneratedQuestion.model_validate(question).prompt


def test_skill_default_und_validierung() -> None:
    data = payload()
    game = QuizRaceGame.model_validate(data)
    assert game.questions[0].skill == "understand"
    assert game.to_public().model_dump(mode="json")["questions"][0]["skill"] == "understand"

    data["questions"][0]["skill"] = "apply"
    assert QuizRaceGame.model_validate(data).questions[0].skill == "apply"

    data["questions"][0]["skill"] = "trivia"
    with pytest.raises(ValidationError):
        QuizRaceGame.model_validate(data)
