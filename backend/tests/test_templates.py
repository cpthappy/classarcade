"""Vorlagen: Liste, Schema, Kopie, Auswertung."""

from __future__ import annotations

import json
from uuid import uuid4

from app.services.templates import TEMPLATE_FILES, TEMPLATES_DIR, get_template
from schemas.game import QuizQuestion


def test_liste_enthaelt_drei_vorlagen_ohne_loesungen(test_app) -> None:
    response = test_app.client.get("/templates")

    assert response.status_code == 200
    body = response.json()
    templates = body["templates"]
    assert len(templates) == 3
    assert {template["id"] for template in templates} == {
        "photosynthese_klasse_7",
        "franzoesische_revolution_klasse_9",
        "lineare_gleichungen_klasse_8",
    }
    for template in templates:
        assert set(template) == {
            "id",
            "title",
            "topic",
            "grade_level",
            "content_language",
            "question_count",
            "description",
        }
        assert template["question_count"] == 5
        assert template["content_language"] == "de"
    text = json.dumps(body, ensure_ascii=False)
    assert "correct_index" not in text
    assert "explanation" not in text


def test_jede_vorlage_validiert_gegen_das_frage_schema() -> None:
    assert len(TEMPLATE_FILES) == 3
    for filename in TEMPLATE_FILES:
        data = json.loads((TEMPLATES_DIR / filename).read_text(encoding="utf-8"))
        assert len(data["questions"]) == 5
        questions = [QuizQuestion.model_validate(item) for item in data["questions"]]
        assert [question.ordinal for question in questions] == [1, 2, 3, 4, 5]
        assert all(question.type == "single_choice" for question in questions)
        assert all(question.explanation for question in questions)


def test_kopie_liefert_sofort_spielbares_spiel(test_app) -> None:
    response = test_app.client.post("/templates/photosynthese_klasse_7/copy")

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "ready"
    assert body["expected_question_count"] == 5
    assert len(body["result_token"]) >= 32
    assert response.headers["Location"].endswith(f"/games/{body['game_id']}/play")
    assert test_app.fake.started == []

    snapshot = test_app.client.get(f"/games/{body['game_id']}/play").json()
    assert snapshot["status"] == "ready"
    assert snapshot["game"]["title"] == "Photosynthese"
    assert [q["ordinal"] for q in snapshot["game"]["questions"]] == [1, 2, 3, 4, 5]
    for question in snapshot["game"]["questions"]:
        assert "correct_index" not in question
        assert "explanation" not in question
        assert question["type"] == "single_choice"


def test_zwei_kopien_haben_eigene_ids_und_tokens(test_app) -> None:
    first = test_app.client.post("/templates/lineare_gleichungen_klasse_8/copy").json()
    second = test_app.client.post("/templates/lineare_gleichungen_klasse_8/copy").json()

    assert first["game_id"] != second["game_id"]
    assert first["result_token"] != second["result_token"]


def test_unbekannte_vorlage_ist_404(test_app) -> None:
    response = test_app.client.post("/templates/gibt_es_nicht/copy")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "template_not_found"


def test_kopiertes_spiel_ist_auswertbar(test_app) -> None:
    created = test_app.client.post("/templates/franzoesische_revolution_klasse_9/copy").json()
    template = get_template("franzoesische_revolution_klasse_9")
    assert template is not None
    correct_index = template.questions[0].correct_index
    player_id = uuid4()

    answer = test_app.client.post(
        "/answers",
        json={
            "game_id": created["game_id"],
            "player_id": str(player_id),
            "player_name": "Anna",
            "item_ref": "q1",
            "given": {"index": correct_index},
        },
    )

    assert answer.status_code == 200
    assert answer.json()["correct"] is True
    assert answer.json()["points"] == 1

    results = test_app.client.get(f"/results/{created['result_token']}")
    assert results.status_code == 200
    body = results.json()
    assert body["game"]["status"] == "ready"
    assert [player["player_name"] for player in body["players"]] == ["Anna"]
    assert body["players"][0]["score"] == 1
    assert body["questions"][0]["answered"] == 1
    assert body["questions"][0]["correct"] == 1
