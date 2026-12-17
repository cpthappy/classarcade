"""Eval-Suite: Ablauf, Ausgabe, Speichern und Exit-Codes ohne echte Modellaufrufe."""

from __future__ import annotations

import asyncio
import json

import pytest

from app.config import Settings
from app.services.generation import GameContext, GenerationError
from eval import run as eval_run
from eval.run import QuestionResult, TopicResult, _one, run_topic
from schemas.game import QuizQuestion

CONTEXT = GameContext(
    topic="Photosynthese",
    grade_level="Klasse 7",
    content_language="de",
    question_count=3,
)


def _question(
    ordinal: int,
    *,
    prompt: str | None = None,
    multi: bool = False,
    options: list[str] | None = None,
    correct_index: int = 1,
) -> QuizQuestion:
    data = {
        "ordinal": ordinal,
        "prompt": prompt or f"Frage {ordinal}: Was ist $x_{ordinal}$?",
        "options": options or ["A", "B", "C", "D"],
        "explanation": f"Erklärung {ordinal}.",
    }
    if multi:
        data["type"] = "multi_select"
        data["correct_indices"] = [0, 2]
    else:
        data["correct_index"] = correct_index
    return QuizQuestion.model_validate(data)


def test_one_erfolg_mit_mathe_und_diagramm(monkeypatch: pytest.MonkeyPatch) -> None:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg">'
        '<rect width="1" height="1"/></svg>'
    )
    question = QuizQuestion.model_validate(
        {
            "ordinal": 1,
            "prompt": "Löse $x+1=2$",
            "options": ["1", "2"],
            "correct_index": 0,
            "explanation": "x=1",
            "diagram_svg": svg,
            "alt_text": "Quadrat",
        }
    )

    async def fake(settings, context, ordinal, reference=None):
        return question, 1

    monkeypatch.setattr(eval_run, "generate_question", fake)

    result = asyncio.run(_one(Settings(fireworks_api_key="x"), CONTEXT, 1, None))

    assert result.valid is True
    assert result.has_math is True
    assert result.has_diagram is True
    assert result.attempts == 1


def test_one_uebernimmt_versuche_aus_dem_fehler(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake(settings, context, ordinal, reference=None):
        raise GenerationError("kaputt", attempts=2)

    monkeypatch.setattr(eval_run, "generate_question", fake)

    result = asyncio.run(_one(Settings(fireworks_api_key="x"), CONTEXT, 1, None))

    assert result.valid is False
    assert result.attempts == 2
    assert "kaputt" in (result.error or "")


def test_run_topic_zaehlt_dopplungen_und_kennzahlen(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake(settings, context, ordinal, reference=None):
        if ordinal == 1:
            return _question(1, prompt="Welcher Teil fängt Licht?"), 1
        if ordinal == 2:
            return _question(2, prompt="Welcher Teil fängt Licht?"), 2
        return (
            _question(
                3,
                prompt="Etwas ganz anderes: $y=3$",
                options=["X", "Y", "Z", "W"],
                correct_index=2,
            ),
            1,
        )

    monkeypatch.setattr(eval_run, "generate_question", fake)

    result = asyncio.run(run_topic(Settings(fireworks_api_key="x"), CONTEXT, 3))

    assert result.requested == 3
    assert result.valid == 3
    assert result.first_attempt_valid == 2
    assert result.duplicate_pairs == 1
    assert result.duplicate_questions == 2
    assert result.math_questions == 1
    assert result.first_question_seconds is not None
    assert result.total_seconds >= result.first_question_seconds


def test_ausgabe_und_speichern(tmp_path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    result = TopicResult(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        requested=2,
        valid=1,
        first_attempt_valid=1,
        duplicate_pairs=0,
        duplicate_questions=0,
        duplicate_share=0.0,
        math_questions=1,
        diagram_questions=0,
        max_similarity=0.1,
        first_question_seconds=1.234,
        total_seconds=2.5,
        questions=[
            QuestionResult(
                ordinal=1,
                attempts=1,
                valid=True,
                prompt="Frage 1?",
                options=["A", "B"],
                correct_index=0,
                explanation="Weil A.",
                has_math=True,
            ),
            QuestionResult(ordinal=2, attempts=2, valid=False, error="kaputt"),
        ],
    )

    eval_run._print_summary([result])
    eval_run._print_questions([result])
    output = capsys.readouterr().out
    assert "Photosynthese" in output
    assert "[Mathe]" in output
    assert "UNGÜLTIG: kaputt" in output

    monkeypatch.setattr(eval_run, "RESULTS_DIR", tmp_path)
    path = eval_run._save([result], Settings(fireworks_api_key="x"))
    payload = json.loads(path.read_text())
    assert payload["topics"][0]["topic"] == "Photosynthese"
    assert payload["topics"][0]["questions"][1]["valid"] is False


def test_main_ohne_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(eval_run, "get_settings", lambda: Settings(fireworks_api_key=""))

    assert eval_run.main([]) == 2


def test_main_mit_erfolg(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(eval_run, "get_settings", lambda: Settings(fireworks_api_key="x"))
    monkeypatch.setattr(eval_run, "RESULTS_DIR", tmp_path)

    async def fake_topic(settings, topic, count, judge=False):
        return TopicResult(
            topic=topic.topic,
            grade_level=topic.grade_level,
            content_language=topic.content_language,
            requested=count,
            valid=count,
            first_attempt_valid=count,
            duplicate_pairs=0,
            duplicate_questions=0,
            duplicate_share=0.0,
            math_questions=0,
            diagram_questions=0,
            max_similarity=0.0,
            first_question_seconds=1.0,
            total_seconds=2.0,
            questions=[
                QuestionResult(
                    1,
                    1,
                    True,
                    prompt="Frage?",
                    options=["A", "B"],
                    correct_index=0,
                    explanation="weil",
                )
            ],
        )

    monkeypatch.setattr(eval_run, "run_topic", fake_topic)

    assert eval_run.main(["--questions", "1"]) == 0
    assert list(tmp_path.glob("eval-*.json"))


def test_main_ungueltige_fragen_exitcode_1(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(eval_run, "get_settings", lambda: Settings(fireworks_api_key="x"))
    monkeypatch.setattr(eval_run, "RESULTS_DIR", tmp_path)

    async def fake_topic(settings, topic, count, judge=False):
        return TopicResult(
            topic=topic.topic,
            grade_level=topic.grade_level,
            content_language=topic.content_language,
            requested=count,
            valid=0,
            first_attempt_valid=0,
            duplicate_pairs=0,
            duplicate_questions=0,
            duplicate_share=0.0,
            math_questions=0,
            diagram_questions=0,
            max_similarity=0.0,
            first_question_seconds=None,
            total_seconds=1.0,
            questions=[QuestionResult(1, 1, False, error="kaputt")],
        )

    monkeypatch.setattr(eval_run, "run_topic", fake_topic)

    assert eval_run.main(["--questions", "1"]) == 1


def test_main_lehnt_null_fragen_ab() -> None:
    with pytest.raises(SystemExit):
        eval_run.main(["--questions", "0"])


def test_run_topic_zaehlt_skills(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake(settings, context, ordinal, reference=None):
        return _question(ordinal), 1

    monkeypatch.setattr(eval_run, "generate_question", fake)

    result = asyncio.run(run_topic(Settings(fireworks_api_key="x"), CONTEXT, 2))

    assert result.skill_counts == {"understand": 2}
