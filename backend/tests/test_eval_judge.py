"""Judge und deterministische Inhaltskennzahlen der Eval (#64), ohne echte Modellaufrufe."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest

from app.config import Settings
from app.services.generation import GameContext
from eval import judge as eval_judge
from eval import run as eval_run
from eval.judge import (
    DIMENSIONS,
    JudgeError,
    JudgeScore,
    build_judge_prompt,
    call_judge_model,
    judge_question,
    parse_judge_output,
)
from eval.run import (
    ClozeBlankResult,
    QuestionResult,
    TopicResult,
    _answer_texts,
    _judge_questions,
    explanation_word_count,
    is_trivial,
    mentions_wrong_answer,
    model_change_verdict,
    run_topic,
    summarize_content,
    summarize_judge,
)
from schemas.game import QuizQuestion

CONTEXT = GameContext(
    topic="Photosynthese",
    grade_level="Klasse 7",
    content_language="de",
    question_count=1,
)
SETTINGS = Settings(fireworks_api_key="x")

GOOD_SCORES = JudgeScore(
    factual_correctness=5,
    solution_clarity=5,
    distractor_quality=4,
    explanation_quality=4,
    level_fit=4,
    rationale="Fachlich korrekt und passend.",
)
GOOD_EXPLANATION = (
    "Das Blatt enthält Chloroplasten und fängt dort das Licht ein, nicht die Wurzel."
)


def _result(**overrides) -> QuestionResult:
    defaults = {
        "ordinal": 1,
        "attempts": 1,
        "valid": True,
        "prompt": "Welcher Teil der Pflanze fängt Licht ein?",
        "options": ["Wurzel", "Stängel", "Blatt", "Blüte"],
        "correct_index": 2,
        "explanation": GOOD_EXPLANATION,
        "skill": "understand",
        "type": "single_choice",
        "correct_texts": ["Blatt"],
        "wrong_texts": ["Wurzel", "Stängel", "Blüte"],
        "judge": GOOD_SCORES,
    }
    defaults.update(overrides)
    return QuestionResult(**defaults)


def _topic(questions: list[QuestionResult]) -> TopicResult:
    valid = sum(1 for question in questions if question.valid)
    return TopicResult(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        requested=len(questions),
        valid=valid,
        first_attempt_valid=0,
        duplicate_pairs=0,
        duplicate_questions=0,
        duplicate_share=0.0,
        math_questions=0,
        diagram_questions=0,
        max_similarity=0.0,
        first_question_seconds=None,
        total_seconds=0.0,
        questions=questions,
    )


def _quiz(
    ordinal: int,
    *,
    prompt: str,
    options: list[str],
    correct_index: int,
    explanation: str,
    skill: str = "understand",
) -> QuizQuestion:
    return QuizQuestion.model_validate(
        {
            "ordinal": ordinal,
            "type": "single_choice",
            "prompt": prompt,
            "options": options,
            "correct_index": correct_index,
            "explanation": explanation,
            "skill": skill,
        }
    )


# -- Judge Prompt und Parsen ------------------------------------------------


def test_judge_prompt_enthaelt_rubrik_loesung_und_kontext() -> None:
    prompt = build_judge_prompt(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question=_result(),
    )

    for dimension in DIMENSIONS:
        assert dimension in prompt
    assert "[2] Blatt (richtig)" in prompt
    assert "Richtige Antwort(en): Blatt" in prompt
    assert "Klasse 7" in prompt
    assert "understand" in prompt
    assert GOOD_EXPLANATION in prompt


def _prompt_for(question: QuestionResult) -> str:
    return build_judge_prompt(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question=question,
    )


@pytest.mark.parametrize(
    ("correct_value", "expected"),
    [(True, "Richtige Antwort: Richtig"), (False, "Richtige Antwort: Falsch")],
)
def test_judge_prompt_true_false_zeigt_richtigen_wert(
    correct_value: bool, expected: str
) -> None:
    prompt = _prompt_for(
        _result(
            type="true_false",
            options=None,
            correct_index=None,
            correct_texts=[],
            wrong_texts=[],
            correct_value=correct_value,
        )
    )

    assert expected in prompt


def test_judge_prompt_ordering_zeigt_richtige_reihenfolge() -> None:
    prompt = _prompt_for(
        _result(
            type="ordering",
            prompt="Bringe die Phasen der Photosynthese in die richtige Reihenfolge.",
            options=["Lichtreaktion", "Calvin Zyklus", "Glukose"],
            correct_index=None,
            correct_texts=[],
            wrong_texts=[],
        )
    )

    assert "Richtige Reihenfolge" in prompt
    assert "1. Lichtreaktion" in prompt
    assert "2. Calvin Zyklus" in prompt
    assert "3. Glukose" in prompt
    assert "(richtig)" not in prompt


def test_judge_prompt_cloze_zeigt_lueckentext_und_luecken() -> None:
    prompt = _prompt_for(
        _result(
            type="cloze",
            prompt="Ergänze die Lücken",
            options=None,
            correct_index=None,
            correct_texts=["Chloroplasten", "Sauerstoff"],
            wrong_texts=["Mitochondrien", "Kohlenstoffdioxid"],
            text="Die Photosynthese findet in den {{1}} statt und setzt {{2}} frei.",
            blanks=[
                ClozeBlankResult(
                    options=["Chloroplasten", "Mitochondrien"], correct_index=0
                ),
                ClozeBlankResult(
                    options=["Sauerstoff", "Kohlenstoffdioxid"], correct_index=0
                ),
            ],
        )
    )

    assert "Lückentext: Die Photosynthese findet in den {{1}} statt und setzt {{2}} frei." in prompt
    assert "Lücke {{1}}: Chloroplasten (richtig), Mitochondrien" in prompt
    assert "Lücke {{2}}: Sauerstoff (richtig), Kohlenstoffdioxid" in prompt
    assert "Richtige Antwort(en): Chloroplasten; Sauerstoff" in prompt


def test_judge_prompt_anagram_zeigt_loesungswort() -> None:
    prompt = _prompt_for(
        _result(
            type="anagram",
            prompt="Welches Wort ergibt sich aus den Buchstaben?",
            options=None,
            correct_index=None,
            correct_texts=["Chlorophyll"],
            wrong_texts=[],
            solution="Chlorophyll",
        )
    )

    assert "Lösungswort: Chlorophyll" in prompt


def test_judge_prompt_short_answer_zeigt_akzeptierte_antworten() -> None:
    prompt = _prompt_for(
        _result(
            type="short_answer",
            prompt="Wie heißt die Hauptstadt von Frankreich?",
            options=None,
            correct_index=None,
            correct_texts=[],
            wrong_texts=[],
            accepted_answers=["Paris", "paris"],
        )
    )

    assert "Akzeptierte Antworten: Paris; paris" in prompt


def test_judge_prompt_numeric_zeigt_wert_und_toleranz() -> None:
    prompt = _prompt_for(
        _result(
            type="numeric",
            prompt="Berechne die Steigung der Geraden.",
            options=None,
            correct_index=None,
            correct_texts=[],
            wrong_texts=[],
            correct_value=3.5,
            tolerance=0.1,
        )
    )

    assert "Richtige Antwort: 3.5 (Toleranz ±0.1)" in prompt


def test_judge_prompt_nennt_short_answer_und_numeric_als_distraktorlos() -> None:
    prompt = _prompt_for(_result())

    assert "short_answer" in prompt
    assert "numeric" in prompt


def test_answer_texts_deckt_short_answer_und_numeric_ab() -> None:
    short = SimpleNamespace(
        type="short_answer",
        options=None,
        correct_index=None,
        correct_indices=None,
        blanks=None,
        solution=None,
        accepted_answers=["Paris", "paris"],
    )
    numeric = SimpleNamespace(
        type="numeric",
        options=None,
        correct_index=None,
        correct_indices=None,
        blanks=None,
        solution=None,
        correct_value=3.5,
    )
    true_false = SimpleNamespace(
        type="true_false",
        options=None,
        correct_index=None,
        correct_indices=None,
        blanks=None,
        solution=None,
        correct_value=True,
    )

    assert _answer_texts(short) == (["Paris", "paris"], [])
    assert _answer_texts(numeric) == (["3.5"], [])
    assert _answer_texts(true_false) == ([], [])


def test_run_topic_fuellt_judge_felder_fuer_true_false_und_cloze(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    questions = [
        QuizQuestion.model_validate(
            {
                "ordinal": 1,
                "type": "true_false",
                "prompt": "Pflanzen betreiben Photosynthese.",
                "correct_value": True,
                "explanation": "Pflanzen wandeln Licht in chemische Energie um.",
            }
        ),
        QuizQuestion.model_validate(
            {
                "ordinal": 2,
                "type": "cloze",
                "prompt": "Ergänze die Lücken",
                "text": "Die Photosynthese findet in den {{1}} statt.",
                "blanks": [{"options": ["Chloroplasten", "Mitochondrien"], "correct_index": 0}],
                "explanation": "Chloroplasten enthalten Chlorophyll, Mitochondrien nicht.",
            }
        ),
    ]

    async def fake_generate(settings, context, ordinal, reference=None):
        return questions[ordinal - 1], 1

    monkeypatch.setattr(eval_run, "generate_question", fake_generate)

    result = asyncio.run(run_topic(SETTINGS, CONTEXT, 2))

    true_false, cloze = result.questions
    assert true_false.correct_value is True
    assert "Richtige Antwort: Richtig" in _prompt_for(true_false)
    assert cloze.text == "Die Photosynthese findet in den {{1}} statt."
    assert cloze.blanks == [
        ClozeBlankResult(options=["Chloroplasten", "Mitochondrien"], correct_index=0)
    ]
    assert "Lückentext: Die Photosynthese findet in den {{1}} statt." in _prompt_for(cloze)
    assert cloze.correct_texts == ["Chloroplasten"]
    assert cloze.wrong_texts == ["Mitochondrien"]


def test_parse_judge_output_liefert_score() -> None:
    content = json.dumps(
        {
            "factual_correctness": 5,
            "solution_clarity": 4,
            "distractor_quality": 3,
            "explanation_quality": 4,
            "level_fit": 5,
            "rationale": " Gut. ",
        }
    )

    score = parse_judge_output(content)

    assert score.factual_correctness == 5
    assert score.distractor_quality == 3
    assert score.level_fit == 5
    assert score.rationale == "Gut."
    assert score.as_dict() == {
        "factual_correctness": 5,
        "solution_clarity": 4,
        "distractor_quality": 3,
        "explanation_quality": 4,
        "level_fit": 5,
    }


def test_parse_judge_output_akzeptiert_codefence_und_text_davor() -> None:
    raw = {
        "factual_correctness": 4,
        "solution_clarity": 4,
        "distractor_quality": 4,
        "explanation_quality": 4,
        "level_fit": 4,
    }

    assert parse_judge_output("```json\n" + json.dumps(raw) + "\n```").factual_correctness == 4
    assert parse_judge_output("Hier: " + json.dumps(raw) + " Ende").level_fit == 4


def test_parse_judge_output_lehnt_ungueltige_werte_ab() -> None:
    too_high = {
        "factual_correctness": 6,
        "solution_clarity": 4,
        "distractor_quality": 4,
        "explanation_quality": 4,
        "level_fit": 4,
    }
    missing = {"factual_correctness": 4}

    with pytest.raises(JudgeError):
        parse_judge_output(json.dumps(too_high))
    with pytest.raises(JudgeError):
        parse_judge_output(json.dumps(missing))
    with pytest.raises(JudgeError):
        parse_judge_output("kein json")


def test_judge_question_nutzt_gemockten_modellaufruf(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[list[dict[str, str]]] = []

    async def fake_call(settings, messages):
        seen.append(messages)
        return json.dumps(
            {
                "factual_correctness": 5,
                "solution_clarity": 5,
                "distractor_quality": 4,
                "explanation_quality": 4,
                "level_fit": 4,
                "rationale": "Passt.",
            }
        )

    monkeypatch.setattr(eval_judge, "call_judge_model", fake_call)

    score = asyncio.run(
        judge_question(
            SETTINGS,
            topic="Photosynthese",
            grade_level="Klasse 7",
            content_language="de",
            question=_result(),
        )
    )

    assert score.factual_correctness == 5
    assert len(seen) == 1
    assert seen[0][0]["role"] == "system"
    assert seen[0][1]["role"] == "user"
    assert "factual_correctness" in seen[0][1]["content"]


class _FakeResponse:
    def __init__(self, status_code: int, body: object = None) -> None:
        self.status_code = status_code
        self._body = body

    def json(self):
        if isinstance(self._body, Exception):
            raise self._body
        return self._body


class _FakeClient:
    response: _FakeResponse | Exception = _FakeResponse(200)
    calls: list[dict] = []

    def __init__(self, **kwargs) -> None:
        self.kwargs = kwargs

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def post(self, url, json=None, headers=None):
        _FakeClient.calls.append({"url": url, "json": json, "headers": headers})
        if isinstance(_FakeClient.response, Exception):
            raise _FakeClient.response
        return _FakeClient.response


def test_call_judge_model_sendet_schema_und_parst_antwort(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    content = json.dumps(
        {
            "factual_correctness": 4,
            "solution_clarity": 4,
            "distractor_quality": 4,
            "explanation_quality": 4,
            "level_fit": 4,
        }
    )
    _FakeClient.calls = []
    _FakeClient.response = _FakeResponse(
        200, {"choices": [{"message": {"content": content}}]}
    )
    monkeypatch.setattr(eval_judge.httpx, "AsyncClient", _FakeClient)

    result = asyncio.run(call_judge_model(SETTINGS, [{"role": "user", "content": "hi"}]))

    assert json.loads(result)["factual_correctness"] == 4
    payload = _FakeClient.calls[0]["json"]
    assert payload["model"] == SETTINGS.model_questions
    assert payload["temperature"] == 0.0
    assert payload["response_format"]["json_schema"]["name"] == "question_judgement"
    properties = payload["response_format"]["json_schema"]["schema"]["properties"]
    assert "factual_correctness" in properties
    assert _FakeClient.calls[0]["headers"]["Authorization"] == "Bearer x"


@pytest.mark.parametrize(
    "response",
    [
        _FakeResponse(500),
        _FakeResponse(200, ValueError("kaputt")),
        _FakeResponse(200, {"choices": []}),
        httpx.ConnectError("weg"),
    ],
)
def test_call_judge_model_fehler_werden_zu_judge_error(
    monkeypatch: pytest.MonkeyPatch, response
) -> None:
    _FakeClient.response = response
    monkeypatch.setattr(eval_judge.httpx, "AsyncClient", _FakeClient)

    with pytest.raises(JudgeError):
        asyncio.run(call_judge_model(SETTINGS, [{"role": "user", "content": "hi"}]))


# -- Judge in der Eval: fehlertolerant --------------------------------------


def test_judge_fehler_beendet_eval_nicht(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_generate(settings, context, ordinal, reference=None):
        return (
            _quiz(
                ordinal,
                prompt=f"Frage {ordinal}: Welcher Teil fängt Licht?",
                options=["Wurzel", "Stängel", "Blatt", "Blüte"],
                correct_index=2,
                explanation=GOOD_EXPLANATION,
            ),
            1,
        )

    async def fake_judge(settings, *, topic, grade_level, content_language, question):
        if question.ordinal == 1:
            raise JudgeError("Judge Modell nicht erreichbar")
        if question.ordinal == 2:
            raise RuntimeError("unerwartet")
        return GOOD_SCORES

    monkeypatch.setattr(eval_run, "generate_question", fake_generate)
    monkeypatch.setattr(eval_run, "judge_question", fake_judge)

    result = asyncio.run(run_topic(SETTINGS, CONTEXT, 3, judge=True))

    assert result.valid == 3
    assert result.judge_judged == 1
    assert result.judge_failures == 2
    assert result.questions[0].judge is None
    assert "nicht erreichbar" in (result.questions[0].judge_error or "")
    assert "unerwartet" in (result.questions[1].judge_error or "")
    assert result.questions[2].judge == GOOD_SCORES
    assert result.judge_averages == {
        "factual_correctness": 5.0,
        "solution_clarity": 5.0,
        "distractor_quality": 4.0,
        "explanation_quality": 4.0,
        "level_fit": 4.0,
    }


def test_judge_ueberspringt_ungueltige_fragen(monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[int] = []

    async def fake_judge(settings, *, topic, grade_level, content_language, question):
        called.append(question.ordinal)
        return GOOD_SCORES

    questions = [
        _result(ordinal=1),
        QuestionResult(ordinal=2, attempts=1, valid=False, error="kaputt"),
    ]
    monkeypatch.setattr(eval_run, "judge_question", fake_judge)

    asyncio.run(_judge_questions(SETTINGS, CONTEXT, questions))

    assert called == [1]
    assert questions[1].judge is None
    assert questions[1].judge_error is None


def test_judge_averages_nur_ueber_bewertete_fragen() -> None:
    summary = summarize_judge(
        [
            _topic(
                [
                    _result(ordinal=1, judge=GOOD_SCORES),
                    _result(
                        ordinal=2,
                        judge=JudgeScore(1, 1, 1, 1, 1),
                    ),
                ]
            )
        ]
    )

    assert summary["judged"] == 2
    assert summary["failed"] == 0
    assert summary["averages"]["factual_correctness"] == 3.0
    assert summary["averages"]["level_fit"] == 2.5


# -- Deterministische Kennzahlen --------------------------------------------


def test_mentions_wrong_answer_erkennt_distraktor_im_text() -> None:
    assert mentions_wrong_answer(_result(explanation=GOOD_EXPLANATION)) is True
    assert mentions_wrong_answer(_result(explanation="Das Blatt fängt Licht ein.")) is False
    assert (
        mentions_wrong_answer(_result(explanation="Nicht **die Wurzel**, sondern das Blatt."))
        is True
    )
    # Sehr kurze Optionen wie "A" lösen keine Treffer aus.
    assert mentions_wrong_answer(_result(explanation="A ist falsch.", wrong_texts=["A"])) is False
    assert mentions_wrong_answer(_result(explanation="", valid=True)) is False


def test_explanation_word_count() -> None:
    assert explanation_word_count("Das Blatt fängt Licht ein.") == 5
    assert explanation_word_count("") == 0
    assert explanation_word_count(None) == 0


def test_is_trivial_erkennt_giveaway_im_prompt() -> None:
    question = _result(
        prompt="Was bedeutet Photosynthese?",
        options=["Photosynthese", "Zellatmung", "Verdunstung", "Bestäubung"],
        correct_index=0,
        correct_texts=["Photosynthese"],
        wrong_texts=["Zellatmung", "Verdunstung", "Bestäubung"],
    )

    assert is_trivial(question) is True


def test_is_trivial_erkennt_laengenhinweis() -> None:
    question = _result(
        prompt="Welches Dokument wurde 1789 verabschiedet?",
        options=[
            "Die Erklärung der Menschen und Bürgerrechte",
            "Die Bill of Rights",
            "Die Magna Carta",
            "Das Grundgesetz",
        ],
        correct_index=0,
        correct_texts=["Die Erklärung der Menschen und Bürgerrechte"],
        wrong_texts=["Die Bill of Rights", "Die Magna Carta", "Das Grundgesetz"],
    )

    assert is_trivial(question) is True


def test_is_trivial_normale_frage_ist_nicht_trivial() -> None:
    assert is_trivial(_result()) is False
    assert is_trivial(QuestionResult(ordinal=1, attempts=1, valid=False)) is False


def test_run_topic_deterministische_kennzahlen_ohne_judge(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    questions = [
        _quiz(
            1,
            prompt="Welcher Teil der Pflanze fängt Licht ein?",
            options=["Wurzel", "Stängel", "Blatt", "Blüte"],
            correct_index=2,
            explanation="Blatt, nicht Wurzel.",
            skill="understand",
        ),
        _quiz(
            2,
            prompt="Was ist die Hauptstadt von Frankreich?",
            options=["Paris", "Lyon", "Marseille", "Nizza"],
            correct_index=0,
            explanation="Paris ist die Hauptstadt, nicht Lyon.",
            skill="recall",
        ),
        _quiz(
            3,
            prompt="Was bedeutet der Begriff Photosynthese?",
            options=["Photosynthese", "Zellatmung", "Verdunstung", "Bestäubung"],
            correct_index=0,
            explanation="Photosynthese ist der gesuchte Begriff.",
            skill="recall",
        ),
    ]

    async def fake_generate(settings, context, ordinal, reference=None):
        return questions[ordinal - 1], 1

    async def fail_judge(*args, **kwargs):
        raise AssertionError("Judge darf ohne judge=True nicht laufen")

    monkeypatch.setattr(eval_run, "generate_question", fake_generate)
    monkeypatch.setattr(eval_run, "judge_question", fail_judge)

    result = asyncio.run(run_topic(SETTINGS, CONTEXT, 3))

    assert result.skill_counts == {"understand": 1, "recall": 2}
    assert result.explanation_avg_chars == round(
        (
            len("Blatt, nicht Wurzel.")
            + len("Paris ist die Hauptstadt, nicht Lyon.")
            + len("Photosynthese ist der gesuchte Begriff.")
        )
        / 3,
        1,
    )
    assert result.explanation_avg_words == round((3 + 6 + 5) / 3, 1)
    assert result.distractor_questions == 3
    assert result.wrong_answer_mentioned == 2
    assert result.wrong_answer_mention_share == round(2 / 3, 3)
    assert result.trivial_questions == 1
    assert result.trivial_share == round(1 / 3, 3)
    assert result.judge_judged == 0
    assert result.judge_failures == 0
    assert result.judge_averages == {}


# -- Zusammenfassung, Schwellen, JSON ---------------------------------------


def test_schwellen_akzeptieren_guten_lauf() -> None:
    results = [_topic([_result(ordinal=1), _result(ordinal=2)])]
    judge_summary = summarize_judge(results)
    content_summary = summarize_content(results)

    acceptable, reasons = model_change_verdict(judge_summary, content_summary)

    assert acceptable is True
    assert reasons == []
    assert content_summary["valid"] == 2
    assert content_summary["wrong_answer_mention_share"] == 1.0
    assert content_summary["trivial_share"] == 0.0
    assert content_summary["skill_counts"] == {"understand": 2}


def test_schwellen_lehnen_ohne_judge_und_bei_schwachen_scores_ab() -> None:
    results = [_topic([_result(judge=None)])]
    judge_summary = summarize_judge(results)
    content_summary = summarize_content(results)

    acceptable, reasons = model_change_verdict(judge_summary, content_summary)

    assert acceptable is False
    assert any("kein Judge Urteil" in reason for reason in reasons)

    weak = _result(judge=JudgeScore(3, 3, 2, 2, 3))
    results = [_topic([weak])]
    acceptable, reasons = model_change_verdict(
        summarize_judge(results), summarize_content(results)
    )

    assert acceptable is False
    assert any("factual_correctness" in reason for reason in reasons)
    assert any("distractor_quality" in reason for reason in reasons)


def test_schwellen_lehnen_trivialfragen_und_kurze_erklaerung_ab() -> None:
    trivial = _result(
        prompt="Was bedeutet Photosynthese?",
        options=["Photosynthese", "Zellatmung", "Verdunstung", "Bestäubung"],
        correct_index=0,
        correct_texts=["Photosynthese"],
        wrong_texts=["Zellatmung", "Verdunstung", "Bestäubung"],
        explanation="Kurz.",
    )
    results = [_topic([trivial])]
    acceptable, reasons = model_change_verdict(
        summarize_judge(results), summarize_content(results)
    )

    assert acceptable is False
    assert any("Trivialfragen" in reason for reason in reasons)
    assert any("Erklärungslänge" in reason for reason in reasons)


def test_save_schreibt_judge_kennzahlen_und_schwellen(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(eval_run, "RESULTS_DIR", tmp_path)
    results = [_topic([_result(ordinal=1), _result(ordinal=2)])]

    path = eval_run._save(results, SETTINGS, judge_run=True)
    payload = json.loads(path.read_text(encoding="utf-8"))

    assert payload["judge_run"] is True
    assert payload["judge_model"] == SETTINGS.model_questions
    assert payload["judge"]["judged"] == 2
    assert payload["judge"]["averages"]["factual_correctness"] == 5.0
    assert payload["content"]["explanation_avg_words"] == 13.0
    assert payload["content"]["wrong_answer_mention_share"] == 1.0
    assert payload["content"]["skill_counts"] == {"understand": 2}
    assert payload["thresholds"]["judge_average"]["factual_correctness"] == 4.5
    assert payload["thresholds"]["max_trivial_share"] == 0.15
    assert payload["model_change_acceptable"] is True
    assert payload["verdict_reasons"] == []
    assert payload["topics"][0]["questions"][0]["judge"]["factual_correctness"] == 5


def test_ausgabe_zeigt_judge_und_verdikt(capsys) -> None:
    question = _result()
    failed = _result(ordinal=2, judge=None, judge_error="Judge Modell antwortet mit 503")
    results = [_topic([question, failed])]

    eval_run._print_content_summary(results, judge_run=True)
    eval_run._print_questions(results)
    output = capsys.readouterr().out

    assert "Inhalt und Judge" in output
    assert "Modellwechsel akzeptabel: nein" in output
    assert "Judge Fehler: Judge Modell antwortet mit 503" in output
    assert "Judge: factual_correctness=5" in output
    assert "Begründung: Fachlich korrekt und passend." in output


def test_main_no_judge_ueberspringt_judge(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(eval_run, "get_settings", lambda: SETTINGS)
    monkeypatch.setattr(eval_run, "RESULTS_DIR", tmp_path)
    seen: list[bool] = []

    async def fake_topic(settings, topic, count, judge=False):
        seen.append(judge)
        return _topic([_result(ordinal=1)])

    monkeypatch.setattr(eval_run, "run_topic", fake_topic)

    assert eval_run.main(["--questions", "1", "--no-judge"]) == 0
    assert seen and all(judge is False for judge in seen)
    path = next(tmp_path.glob("eval-*.json"))
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["judge_run"] is False
    assert payload["judge_model"] is None


def test_main_mit_judge_ist_standard(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(eval_run, "get_settings", lambda: SETTINGS)
    monkeypatch.setattr(eval_run, "RESULTS_DIR", tmp_path)
    seen: list[bool] = []

    async def fake_topic(settings, topic, count, judge=False):
        seen.append(judge)
        return _topic([_result(ordinal=1)])

    monkeypatch.setattr(eval_run, "run_topic", fake_topic)

    assert eval_run.main(["--questions", "1"]) == 0
    assert seen and all(judge is True for judge in seen)
