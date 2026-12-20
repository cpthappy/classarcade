"""Frage-für-Frage-Generierung über Fireworks (``docs/api.md`` §3, §4.3).

Ablauf: Frage 1 sofort, danach 2–n parallel. Vorübergehende Transportfehler
(Timeout, 429, 5xx) werden mit Backoff wiederholt. Jede Frage wird einzeln
validiert, bei Formatfehlern genau einmal mit Fehlerfeedback wiederholt und
danach als fehlend markiert — das Spiel bleibt spielbar, statt komplett zu
scheitern.

Die Funktionen :func:`generate_question` und :func:`call_model` sind bewusst
modulweit: Die Eval-Suite ruft denselben Pfad auf wie der Service.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from uuid import UUID

import httpx
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.models import Game, GameQuestion
from app.services.events import EventBus
from schemas.game import (
    EscapeRoomGame,
    GeneratedEscapeRoomGame,
    GeneratedMatchPairs,
    GeneratedQuestion,
    GeneratedStimulus,
    Passage,
    QuizQuestion,
    assemble_escape_room_game,
)

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Du erstellst Quizfragen für eine Schulklasse. Antworte ausschließlich mit JSON "
    "nach dem vorgegebenen Schema, ohne Text davor oder danach. "
    "Nutze Markdown für Hervorhebungen und Aufzählungen; Formeln stehen in $...$ "
    "(inline) oder $$...$$ (Block)."
)


class GenerationError(Exception):
    """Eine Frage konnte nicht gültig erzeugt werden."""

    def __init__(self, message: str, *, attempts: int = 1) -> None:
        super().__init__(message)
        self.attempts = attempts


@dataclass(frozen=True)
class GameContext:
    """Alles, was der Prompt vom Spiel braucht — ohne Datenbank."""

    topic: str
    grade_level: str
    content_language: str
    question_count: int
    source_text: str | None = None
    question_types: tuple[str, ...] = ("single_choice",)
    difficulty: str = "medium"
    compact: bool = False
    time_limit_seconds: int = 20
    stimulus: bool = False
    passage_text: str | None = None
    passage_id: str | None = None
    game_type: str = "quiz_race"
    feedback: str = "immediate"
    escape_mode: str = "solo"
    team_size: int | None = None
    room_count: int = 3


DIFFICULTY_HINTS = {
    "easy": "einfach: Grundlagen abfragen, klare Distraktoren",
    "medium": "mittel: Verstehen und Anwenden, plausible Distraktoren",
    "hard": (
        "schwer: Transfer und Analyse, nah beieinanderliegende Distraktoren, "
        "keine Fangfragen"
    ),
}

ESCAPE_DEPTH_HINTS = {
    "easy": (
        "Tiefe bei einfacher Schwierigkeit: 3 Hinweiszeilen je Sitz, ein bis "
        "zwei klare Schritte bis zur Lösung."
    ),
    "medium": (
        "Tiefe bei mittlerer Schwierigkeit: 3 bis 4 Hinweiszeilen je Sitz, "
        "mindestens zwei Schritte bis zur Lösung."
    ),
    "hard": (
        "Tiefe bei schwerer Schwierigkeit: 5 bis 6 Hinweiszeilen je Sitz und "
        "echte Mehrschritt Rätsel, zum Beispiel ein Logikgitter mit 3 bis 4 "
        "Bedingungen je Person oder eine Rechenkette mit mehreren "
        "Zwischenschritten."
    ),
}


def context_from_game(game: Game) -> GameContext:
    passages = game.passages or []
    first = passages[0] if passages else None
    raw_text = first.get("text") if isinstance(first, dict) else None
    raw_id = first.get("id") if isinstance(first, dict) else None
    passage_text = raw_text if isinstance(raw_text, str) and raw_text else None
    passage_id = raw_id if isinstance(raw_id, str) and raw_id else None
    return GameContext(
        topic=game.topic,
        grade_level=game.grade_level,
        content_language=game.content_language,
        question_count=game.question_count,
        source_text=game.source_text,
        question_types=tuple(game.question_types or ["single_choice"]),
        difficulty=game.difficulty or "medium",
        compact=bool(game.compact),
        time_limit_seconds=game.time_limit_seconds or 20,
        stimulus=bool(game.stimulus) or bool(passages),
        passage_text=passage_text,
        passage_id=passage_id,
        game_type=game.type,
        feedback=game.feedback or "immediate",
        escape_mode=game.escape_mode or "solo",
        team_size=game.team_size,
        room_count=game.room_count or 3,
    )


def question_type_for(context: GameContext, ordinal: int) -> str:
    types = context.question_types or ("single_choice",)
    return types[(ordinal - 1) % len(types)]


PROMPT_SOURCE_CHARS = 6000
PASSAGE_MAX_CHARS = 1500
COMPACT_MAX_PROMPT = 90
COMPACT_MAX_OPTION = 30
COMPACT_MAX_EXPLANATION = 160


def validate_compact(question: QuizQuestion) -> None:
    """Kurzmodus: erzwingt die Längengrenzen; Verstoß löst den Retry aus."""
    if len(question.prompt) > COMPACT_MAX_PROMPT:
        raise ValueError(f"Kurzmodus: prompt länger als {COMPACT_MAX_PROMPT} Zeichen")
    for option in question.options or []:
        if len(option) > COMPACT_MAX_OPTION:
            raise ValueError(f"Kurzmodus: Option länger als {COMPACT_MAX_OPTION} Zeichen")
    for blank in question.blanks or []:
        for option in blank.options:
            if len(option) > COMPACT_MAX_OPTION:
                raise ValueError(
                    f"Kurzmodus: Lücken-Option länger als {COMPACT_MAX_OPTION} Zeichen"
                )
    for answer in question.accepted_answers or []:
        if len(answer) > COMPACT_MAX_OPTION:
            raise ValueError(
                f"Kurzmodus: akzeptierte Antwort länger als {COMPACT_MAX_OPTION} Zeichen"
            )
    if question.text and len(question.text) > COMPACT_MAX_EXPLANATION:
        raise ValueError("Kurzmodus: Lückentext zu lang")
    if len(question.explanation) > COMPACT_MAX_EXPLANATION:
        raise ValueError(
            f"Kurzmodus: explanation länger als {COMPACT_MAX_EXPLANATION} Zeichen"
        )
    if not 10 <= question.time_limit_seconds <= 15:
        raise ValueError("Kurzmodus: time_limit_seconds muss zwischen 10 und 15 liegen")


def default_time_limit(context: GameContext) -> int:
    """Vorgabe fürs Zeitlimit; im Kurzmodus gilt weiterhin 10–15 Sekunden."""
    if context.compact:
        return min(max(context.time_limit_seconds, 10), 15)
    return context.time_limit_seconds


def build_prompt(
    context: GameContext,
    ordinal: int,
    reference_prompt: str | None = None,
    *,
    stimulus_output: bool = False,
) -> str:
    lines = [
        f"Thema: {context.topic}",
        f"Klassenstufe: {context.grade_level}",
        f"Sprache der Frage: {context.content_language}",
        f"Erzeuge Frage {ordinal} von {context.question_count}.",
        f"Schwierigkeit: {DIFFICULTY_HINTS.get(context.difficulty, DIFFICULTY_HINTS['medium'])}",
        "Format: Markdown. Formeln in $...$ (inline) oder $$...$$ (Block).",
        "Kognitive Stufe (skill): Wähle passend zur Schwierigkeit — easy: recall oder "
        "understand; medium: understand oder apply; hard: apply oder analyze. "
        "recall = Fakten abrufen, understand = erklären/verstehen, apply = anwenden/"
        "rechnen, analyze = vergleichen/ursachen analysieren. Setze das Feld skill.",
        "Wenn ein einfaches Diagramm die Frage klarer macht, setze diagram_svg "
        "(reines SVG ohne Skripte und ohne externe Bilder) und einen alt_text. "
        "Sonst diagram_svg weglassen.",
    ]
    question_type = question_type_for(context, ordinal)
    has_options = question_type in {"single_choice", "multi_select", "ordering"}
    if has_options:
        lines.append("Die Optionen müssen eindeutig sein und sich klar unterscheiden.")
    if context.compact:
        if question_type in {"ordering", "anagram", "hotspot"}:
            lines.append(
                f"Erklärung: ein Satz mit höchstens {COMPACT_MAX_EXPLANATION} Zeichen, "
                "warum die Lösung stimmt."
            )
        else:
            lines.append(
                f"Erklärung: ein Satz mit höchstens {COMPACT_MAX_EXPLANATION} Zeichen, "
                "warum die richtige Antwort stimmt."
            )
        compact_line = (
            f"Kurzmodus: prompt höchstens {COMPACT_MAX_PROMPT} Zeichen, jede Option "
            f"höchstens {COMPACT_MAX_OPTION} Zeichen (max. drei Wörter)"
        )
        if context.feedback != "end":
            compact_line += (
                f", time_limit_seconds 10–15 (Standard {default_time_limit(context)})"
            )
        compact_line += (
            ". Wenn ein Diagramm hilft, nutze es statt langer Beschreibung."
        )
        if question_type == "cloze":
            compact_line += (
                f" Lückentext höchstens {COMPACT_MAX_EXPLANATION} Zeichen, "
                f"Optionen je Lücke höchstens {COMPACT_MAX_OPTION} Zeichen."
            )
        if question_type == "short_answer":
            compact_line += (
                f" Jede akzeptierte Antwort höchstens {COMPACT_MAX_OPTION} Zeichen."
            )
        lines.append(compact_line)
    elif question_type in {
        "ordering",
        "anagram",
        "short_answer",
        "numeric",
        "hotspot",
    }:
        lines.append(
            "Erklärung: 2–3 Sätze. Erkläre, warum die Lösung stimmt und welche Regel "
            "oder Merkhilfe dahintersteht. Keine Fangfragen."
        )
    else:
        lines.append(
            "Erklärung: 2–3 Sätze. Erkläre, warum die richtige Antwort stimmt und warum "
            "die naheliegendste falsche Antwort nicht stimmt. Keine Fangfragen."
        )
    if context.feedback == "end":
        lines.append(
            "Kontext: Probeklausur. Die Schüler:innen sehen die Rückmeldung erst nach "
            "der Abgabe. Formuliere die Fragen wie in einer Klassenarbeit: klar und "
            "eindeutig, ohne Hinweise auf die Lösung im Fragetext."
        )
    elif not context.compact:
        lines.append(
            f"Zeitlimit: Setze time_limit_seconds auf {context.time_limit_seconds} "
            "Sekunden. Weiche nur ab, wenn die Frage es braucht (erlaubt 5–120)."
        )
    if question_type == "multi_select":
        lines.append(
            "Fragetyp: multi_select. Vier Antwortmöglichkeiten, mindestens zwei sind "
            "richtig, eine kurze Begründung. Setze correct_indices als Liste, "
            "kein correct_index."
        )
    elif question_type == "ordering":
        lines.append(
            "Fragetyp: ordering. Die options sind 3–6 kurze Elemente in der "
            "RICHTIGEN Reihenfolge (z. B. Zeitleiste, Rechenweg, Satzbau); der "
            "Prompt fordert zum Sortieren auf. Kein correct_index, kein solution."
        )
    elif question_type == "anagram":
        lines.append(
            "Fragetyp: anagram. solution ist EIN Wort (nur Buchstaben, 2–30 Zeichen, "
            "ohne Leerzeichen); der Prompt gibt einen Hinweis auf das Wort. "
            "Keine options, kein correct_index."
        )
    elif question_type == "true_false":
        lines.append(
            "Fragetyp: true_false. prompt ist eine kurze, eindeutige Aussage; setze "
            "correct_value (true/false). Keine options, kein correct_index/solution."
        )
    elif question_type == "cloze":
        lines.append(
            "Fragetyp: cloze. text ist ein kurzer Lückentext mit Platzhaltern "
            "{{1}}, {{2}} … (1–4 Lücken); blanks enthält pro Lücke options (2–6) "
            "und correct_index; prompt ist die Aufgabenstellung (z. B. „Ergänze "
            "die Lücken.“). Kein options-Feld, kein correct_index/solution."
        )
    elif question_type == "short_answer":
        lines.append(
            "Fragetyp: short_answer. Freie Kurzantwort (z. B. Vokabel, Fachbegriff, "
            "Zahlwort in Worten). accepted_answers ist eine Liste mit 1 bis 6 "
            "akzeptierten Schreibweisen: zuerst die Lösung, dann sinnvolle Varianten "
            "(z. B. andere Schreibweise oder Plural). Groß und Kleinschreibung ist "
            "egal. Keine options, kein correct_index/solution."
        )
    elif question_type == "numeric":
        lines.append(
            "Fragetyp: numeric. Rechenwert oder Messwert. correct_value ist die "
            "richtige Zahl (als Zahl, nicht als Text), tolerance die erlaubte "
            "Abweichung nach oben und unten (>= 0, bei exakten Ergebnissen 0). "
            "Keine options, kein correct_index/solution."
        )
    elif question_type == "hotspot":
        lines.append(
            "Fragetyp: hotspot. Erzeuge ein einfaches, klares SVG-Diagramm "
            "(diagram_svg, reines SVG ohne Skripte und externe Bilder) mit alt_text "
            "und markiere mit hotspot den Zielbereich (x, y, radius normiert von 0 "
            "bis 1 relativ zur Diagrammfläche; radius 0.02–0.2). prompt fordert "
            "zum Tippen auf die richtige Stelle im Diagramm auf. Keine options, "
            "kein correct_index/solution/correct_value."
        )
    else:
        lines.append(
            "Fragetyp: single_choice. Vier Antwortmöglichkeiten, genau eine ist "
            "richtig, eine kurze Begründung. Setze correct_index."
        )
    if context.passage_text:
        lines.extend(
            [
                "Gemeinsame Passage für alle Fragen (Schüler:innen sehen sie vor der Frage):",
                context.passage_text[:PASSAGE_MAX_CHARS],
                "Beziehe die Frage auf diese Passage und wiederhole sie nicht im Prompt. "
                f"Setze passage_id=\"{context.passage_id or 'p1'}\".",
            ]
        )
        if question_type == "cloze":
            lines.append(
                "Bei cloze keine Lückensätze wörtlich aus der Passage kopieren; "
                "die Lösung muss aus der Passage erschlossen werden."
            )
    # Stammt die Passage aus der Quelle, ist sie die Grundlage; das lange
    # Material würde sonst Fragen außerhalb der Passage provozieren.
    if context.source_text and not context.passage_text:
        lines.extend(
            [
                "Grundlage ist ausschließlich dieses Material:",
                context.source_text[:PROMPT_SOURCE_CHARS],
                "Erfinde keine Fakten, die nicht im Material stehen. "
                "Fachbegriffe und Namen originalgetreu übernehmen.",
            ]
        )
    if reference_prompt:
        lines.append(
            "Vermeide inhaltliche Dopplungen mit dieser bereits vorhandenen Frage: "
            f"{reference_prompt}"
        )
    if stimulus_output:
        lines.extend(
            [
                "Zusätzlich zur Frage 1 braucht das Spiel eine gemeinsame Passage "
                "(80–1500 Zeichen, in sich geschlossen, passend zu Thema, Klassenstufe "
                "und Sprache). Die Frage 1 muss sich auf diese Passage beziehen und "
                "ohne Vorwissen aus ihr lösbar sein. Setze passage_id=\"p1\".",
                "Antworte mit {\"passage\": {\"title\", \"text\", \"format\"}, "
                "\"question\": {...}} nach dem Schema.",
            ]
        )
    lines.append("Antworte nur mit JSON nach dem Schema.")
    return "\n".join(lines)


def build_match_pairs_prompt(context: GameContext) -> str:
    lines = [
        f"Thema: {context.topic}",
        f"Klassenstufe: {context.grade_level}",
        f"Sprache: {context.content_language}",
        f"Erzeuge genau {context.question_count} Paare für ein Zuordnungsspiel.",
        "Links steht ein kurzer Begriff, rechts die passende Erklärung oder Definition.",
        "Die linken Begriffe und rechten Texte müssen eindeutig sein; keine zwei Paare "
        "dürfen dieselbe Lösung haben.",
        "Vergib die IDs p1 bis pN in Reihenfolge. optional: bis zu 2 plausible "
        "Ablenker in extra_right, die zu keinem Paar gehören.",
        "Format: Markdown; Formeln in $...$ oder $$...$$.",
        f"Schwierigkeit: {DIFFICULTY_HINTS.get(context.difficulty, DIFFICULTY_HINTS['medium'])}",
    ]
    if context.source_text:
        lines.extend(
            [
                "Grundlage ist ausschließlich dieses Material:",
                context.source_text[:PROMPT_SOURCE_CHARS],
                "Erfinde keine Fakten, die nicht im Material stehen.",
            ]
        )
    lines.append("Antworte nur mit JSON nach dem Schema.")
    return "\n".join(lines)


async def generate_match_pairs(
    settings: Settings, context: GameContext
) -> tuple[GeneratedMatchPairs, int]:
    prompt = build_match_pairs_prompt(context)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ]
    for attempt in (1, 2):
        content = await call_model(
            settings,
            messages,
            1,
            schema_name="match_pairs",
            schema=GeneratedMatchPairs.model_json_schema(),
        )
        try:
            generated = GeneratedMatchPairs.model_validate(json.loads(content))
            if len(generated.pairs) != context.question_count:
                raise ValueError(
                    f"{len(generated.pairs)} Paare statt {context.question_count} geliefert"
                )
            return generated, attempt
        except (json.JSONDecodeError, ValidationError, ValueError) as exc:
            if attempt == 2:
                raise GenerationError(f"Paare blieben ungültig: {exc}", attempts=2) from exc
            messages = [
                *messages,
                {"role": "assistant", "content": content},
                {
                    "role": "user",
                    "content": (
                        f"Die Ausgabe war ungültig: {exc}. Antworte erneut nur mit JSON."
                    ),
                },
            ]
    raise GenerationError("Paare konnten nicht erzeugt werden", attempts=2)


def build_escape_room_prompt(context: GameContext) -> str:
    team = context.escape_mode == "team"
    team_size = context.team_size or 2
    room_count = context.room_count or 3
    per_room = context.question_count // room_count if not team else team_size
    room_ids = ", ".join(f"r{i}" for i in range(1, room_count + 1))
    room_ordinals = ", ".join(str(i) for i in range(1, room_count + 1))
    item_ids = ", ".join(f"i{i}" for i in range(1, room_count + 1))
    lines = [
        f"Thema: {context.topic}",
        f"Klassenstufe: {context.grade_level}",
        f"Sprache: {context.content_language}",
        f"Erzeuge einen linearen Escape Room mit genau {room_count} Räumen in "
        f"fester Reihenfolge: ids {room_ids} und ordinal {room_ordinals}. Die "
        "Räume erzählen eine kleine Geschichte mit Anfang, Mitte und Ende.",
        "Jeder Raum hat einen eindeutigen Namen (3–60 Zeichen), eine kurze Szene "
        "als intro (20–300 Zeichen), eine Tür mit label (3–60), locked_text "
        "(10–200) und open_text (10–200), sowie genau einen Gegenstand: id "
        f"{item_ids} passend zum Raum, name (2–40 Zeichen), description "
        "(10–200 Zeichen).",
        "Die exit-Texte label (3–60) und finish_text (10–200) schließen das Spiel ab.",
        f"Schwierigkeit: {DIFFICULTY_HINTS.get(context.difficulty, DIFFICULTY_HINTS['medium'])}",
    ]
    if team:
        seats = ", ".join(["A", "B", "C"][:team_size])
        lines.extend(
            [
                f"Gruppenmodus mit {team_size} Personen. Jeder Raum hat genau ein "
                "gemeinsames Rätsel (puzzle), das alle sehen. Jede Person sieht aber "
                "nur ihre eigenen Hinweise und muss sie den anderen mitteilen. Erst "
                "zusammen ergibt sich die Lösung, die die Tür öffnet.",
                f"puzzle.clues hat genau {team_size} Einträge mit seat in Reihenfolge: "
                f"{seats}. Jeder Sitz hat 3 bis 6 Hinweiszeilen (höchstens 200 "
                "Zeichen). Die Hinweise eines Sitzes allein dürfen die Lösung nicht "
                "ergeben; die Hinweise aller Sitze zusammen müssen die Lösung eindeutig "
                "bestimmen.",
                ESCAPE_DEPTH_HINTS.get(
                    context.difficulty, ESCAPE_DEPTH_HINTS["medium"]
                ),
                "puzzle.prompt ist die Aufgabe (10 bis 600 Zeichen). puzzle.answer ist "
                "die gemeinsame Lösung. Bei kind \"code\" hat sie 2 bis 12 Zeichen, "
                "nur Buchstaben und Ziffern, keine Leerzeichen (z. B. \"4712\", "
                "\"BLATT\"). Bei kind \"cipher\" darf sie aus mehreren Wörtern "
                "bestehen und bis zu 24 Zeichen lang sein, Wörter mit einzelnen "
                "Leerzeichen (z. B. \"DAS LICHT KOMMT\"). Die Lösung darf weder im "
                "prompt noch in irgendeiner Hinweiszeile wörtlich vorkommen. "
                "puzzle.explanation erklärt in 2 bis 3 Sätzen, warum die Lösung "
                "stimmt, und erscheint erst nach dem Lösen.",
                "puzzle.kind ist entweder \"code\" oder \"cipher\". Nutze über die "
                "Räume beide Arten mindestens einmal.",
                "kind \"code\": ein Denk- oder Logikrätsel mit mehreren Schritten, zum "
                "Beispiel ein Logikgitter mit 3 bis 4 Bedingungen pro Person oder eine "
                "Rechenkette mit Zwischenschritten, keine einzelne Faktenabfrage. Die "
                "Hinweise werden sinnvoll auf die Sitze verteilt, sodass jede Person "
                "nur einen Teil der Bedingungen kennt. Setze cipher_shift nicht.",
                "kind \"cipher\": eine Geheimbotschaft mit Caesar-Verschiebung. "
                "puzzle.answer ist der Klartext, ein Wort oder ein kurzer Satz aus 2 "
                "bis 24 Zeichen. puzzle.cipher_shift ist eine Zahl von 1 bis 25. "
                "Leerzeichen bleiben bei der Verschiebung stehen. Genau ein Sitz "
                "bekommt in einer Hinweiszeile den Platzhalter {{encoded}} — der "
                "Server ersetzt ihn durch den verschlüsselten Text. Die anderen Sitze "
                "bekommen den Schlüssel als Text (zum Beispiel \"Verschiebe jeden "
                "Buchstaben um 3 Stellen zurück.\") oder Teilhinweise zum Wort. Der "
                "Klartext selbst darf in keiner Hinweiszeile stehen.",
                "Die Räume bauen aufeinander auf und passen fachlich zum Thema "
                f"{context.topic} und zur Klassenstufe.",
            ]
        )
    else:
        allowed_types = ", ".join(context.question_types or ("single_choice",))
        lines.extend(
            [
                f"Erlaubte Fragetypen: {allowed_types}. Jede Frage erfüllt die Regeln "
                "ihres Fragetyps (z. B. single_choice: options mit genau einem "
                "correct_index; short_answer: accepted_answers). explanation hat 2–3 "
                "Sätze.",
                f"Einzelspieler: jeder Raum hat genau {per_room} questions "
                "(2 bis 4). Die Tür öffnet sich, sobald alle Fragen des Raums richtig "
                "gelöst sind. Setze puzzle nicht.",
            ]
        )
    if context.source_text:
        lines.extend(
            [
                "Grundlage ist ausschließlich dieses Material:",
                context.source_text[:PROMPT_SOURCE_CHARS],
                "Erfinde keine Fakten, die nicht im Material stehen.",
            ]
        )
    lines.append("Antworte nur mit JSON nach dem Schema.")
    return "\n".join(lines)


async def generate_escape_room(
    settings: Settings,
    context: GameContext,
    *,
    game_id: UUID,
    title: str,
    content_language: str,
    ui_language: str,
    grade_level: str,
) -> tuple[EscapeRoomGame, int]:
    prompt = build_escape_room_prompt(context)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ]
    for attempt in (1, 2):
        content = await call_model(
            settings,
            messages,
            1,
            schema_name="escape_room",
            schema=GeneratedEscapeRoomGame.model_json_schema(),
        )
        try:
            generated = GeneratedEscapeRoomGame.model_validate(json.loads(content))
            if len(generated.rooms) != (context.room_count or 3):
                raise ValueError(
                    f"{len(generated.rooms)} Räume statt {context.room_count or 3} geliefert"
                )
            assembled = assemble_escape_room_game(
                game_id,
                title=title,
                content_language=content_language,
                ui_language=ui_language,
                grade_level=grade_level,
                mode=context.escape_mode,
                team_size=context.team_size,
                generated=generated,
            )
            return assembled, attempt
        except (json.JSONDecodeError, ValidationError, ValueError) as exc:
            if attempt == 2:
                raise GenerationError(
                    f"Escape Room blieb ungültig: {exc}", attempts=2
                ) from exc
            messages = [
                *messages,
                {"role": "assistant", "content": content},
                {
                    "role": "user",
                    "content": (
                        f"Die Ausgabe war ungültig: {exc}. Antworte erneut nur mit JSON."
                    ),
                },
            ]
    raise GenerationError("Escape Room konnte nicht erzeugt werden", attempts=2)


TRANSIENT_STATUS = {408, 429}
MAX_RETRY_AFTER_SECONDS = 10.0
MAX_RETRY_TOKENS = 8192


def is_transient_status(status_code: int) -> bool:
    """Vorübergehende Upstream-Fehler: Timeout, Rate Limit und alle 5xx."""
    return status_code in TRANSIENT_STATUS or 500 <= status_code < 600


def retry_delay(settings: Settings, attempt: int, response=None) -> float:
    """Wartezeit vor dem nächsten Versuch; Retry-After des Upstreams geht vor."""
    headers = getattr(response, "headers", None)
    raw = headers.get("retry-after") if headers is not None else None
    retry_after: float | None = None
    if raw is not None:
        try:
            retry_after = float(raw)
        except (TypeError, ValueError):
            try:
                when = parsedate_to_datetime(str(raw))
                if when.tzinfo is None:
                    when = when.replace(tzinfo=UTC)
                retry_after = (when - datetime.now(UTC)).total_seconds()
            except (TypeError, ValueError):
                retry_after = None
    if retry_after is not None and retry_after >= 0:
        return min(retry_after, MAX_RETRY_AFTER_SECONDS)
    delay = settings.model_retry_backoff_seconds * (2 ** (attempt - 1))
    return min(delay, MAX_RETRY_AFTER_SECONDS)


async def call_model(
    settings: Settings,
    messages: list[dict],
    ordinal: int,
    *,
    schema_name: str = "quiz_question",
    schema: dict | None = None,
) -> str:
    """Ein Modellaufruf. Wirft ``GenerationError`` bei Transport- oder Formatfehlern.

    Vorübergehende Fehler (Timeout, Verbindungsabbruch, 408/429/5xx) werden bis
    zu ``model_retry_attempts`` mal versucht, also bei 3 insgesamt 2 Wiederholungen,
    mit Backoff. Lehnt ein Modell ``reasoning_effort`` mit 400 ab, wird einmal
    ohne den Parameter wiederholt. Sonst geht eine einzelne Störung als fehlende
    Frage durch.
    """
    model = settings.model_first if ordinal == 1 else settings.model_questions
    timeout = (
        settings.model_timeout_first_seconds
        if ordinal == 1
        else settings.model_timeout_seconds
    )
    payload = {
        "model": model,
        "messages": messages,
        "temperature": settings.model_temperature,
        "max_tokens": settings.model_max_tokens,
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": schema_name,
                "schema": schema or GeneratedQuestion.model_json_schema(),
            },
        },
    }
    if settings.model_reasoning_effort:
        payload["reasoning_effort"] = settings.model_reasoning_effort
    headers = {"Authorization": f"Bearer {settings.fireworks_api_key}"}
    attempts = max(1, settings.model_retry_attempts)
    max_tokens = settings.model_max_tokens
    attempt = 1
    while True:
        payload["max_tokens"] = max_tokens
        try:
            async with httpx.AsyncClient(
                base_url=settings.fireworks_base_url,
                timeout=timeout,
            ) as client:
                response = await client.post(
                    "/chat/completions", json=payload, headers=headers
                )
        except httpx.HTTPError as exc:
            if attempt >= attempts:
                raise GenerationError("Fireworks nicht erreichbar") from exc
            logger.warning(
                "Fireworks nicht erreichbar (Versuch %s/%s): %s",
                attempt,
                attempts,
                exc,
            )
            await asyncio.sleep(retry_delay(settings, attempt))
            attempt += 1
            continue

        # Nicht jedes Modell kennt reasoning_effort; Fireworks antwortet sonst mit
        # 400. Dann einmal ohne den Parameter versuchen, statt die Frage zu verlieren.
        if response.status_code == 400 and "reasoning_effort" in payload:
            logger.warning(
                "Fireworks lehnt reasoning_effort ab (Versuch %s/%s), versuche es ohne",
                attempt,
                attempts,
            )
            return await call_model(
                settings.model_copy(update={"model_reasoning_effort": ""}),
                messages,
                ordinal,
                schema_name=schema_name,
                schema=schema,
            )

        if is_transient_status(response.status_code):
            if attempt >= attempts:
                raise GenerationError(f"Fireworks antwortet mit {response.status_code}")
            logger.warning(
                "Fireworks antwortet mit %s (Versuch %s/%s), versuche es erneut",
                response.status_code,
                attempt,
                attempts,
            )
            await asyncio.sleep(retry_delay(settings, attempt, response))
            attempt += 1
            continue
        if response.status_code >= 400:
            raise GenerationError(f"Fireworks antwortet mit {response.status_code}")

        try:
            data = response.json()
        except ValueError as exc:
            # HTML-Fehlerseiten von Proxies sind kein JSON, sonst hängt der Status.
            raise GenerationError("Antwort ist kein JSON") from exc
        try:
            choice = data["choices"][0]
            raw_content = choice["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise GenerationError("Antwort ohne Inhalt") from exc
        # content kann null sein; str(None) wäre "None" und käme an der Leerprüfung vorbei.
        content = raw_content if isinstance(raw_content, str) else ""

        # Leere oder abgeschnittene Antworten sind meist vorübergehend; ein neuer
        # Versuch liefert oft vollständiges JSON. Bei Abschnitt steigt das Budget.
        truncated = choice.get("finish_reason") == "length"
        if not content.strip() or truncated:
            if attempt >= attempts:
                raise GenerationError("Antwort abgeschnitten oder leer")
            logger.warning(
                "Fireworks liefert leere oder abgeschnittene Antwort (Versuch %s/%s), "
                "versuche es erneut",
                attempt,
                attempts,
            )
            if truncated:
                max_tokens = min(max_tokens * 2, MAX_RETRY_TOKENS)
            await asyncio.sleep(retry_delay(settings, attempt))
            attempt += 1
            continue
        return content


async def generate_question(
    settings: Settings,
    context: GameContext,
    ordinal: int,
    reference_prompt: str | None = None,
) -> tuple[QuizQuestion, int]:
    """Erzeugt eine gültige Frage. Liefert (Frage, Anzahl Versuche).

    Genau ein Retry mit Fehlerfeedback; danach ``GenerationError``.
    """
    prompt = build_prompt(context, ordinal, reference_prompt)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ]
    for attempt in (1, 2):
        content = await call_model(settings, messages, ordinal)
        try:
            generated = GeneratedQuestion.model_validate(json.loads(content))
            expected = question_type_for(context, ordinal)
            if generated.type != expected:
                raise ValueError(
                    f"Fragetyp {generated.type} statt {expected} geliefert"
                )
            data = generated.model_dump()
            if "time_limit_seconds" not in generated.model_fields_set:
                data["time_limit_seconds"] = default_time_limit(context)
            data["passage_id"] = context.passage_id
            data["image_url"] = None
            data["image_alt"] = None
            question = QuizQuestion(ordinal=ordinal, **data)
            if context.compact:
                validate_compact(question)
            return question, attempt
        except (json.JSONDecodeError, ValidationError, ValueError) as exc:
            if attempt == 2:
                raise GenerationError(
                    f"Frage {ordinal} blieb ungültig: {exc}", attempts=2
                ) from exc
            messages = [
                *messages,
                {"role": "assistant", "content": content},
                {
                    "role": "user",
                    "content": (
                        f"Die Ausgabe war ungültig: {exc}. Antworte erneut nur mit JSON."
                    ),
                },
            ]
    raise GenerationError(f"Frage {ordinal} konnte nicht erzeugt werden", attempts=2)


async def generate_stimulus_question(
    settings: Settings, context: GameContext
) -> tuple[Passage, QuizQuestion, int]:
    """Erzeugt Passage und Frage 1 in einem Aufruf (Stimulus, #63)."""
    prompt = build_prompt(context, 1, stimulus_output=True)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ]
    for attempt in (1, 2):
        content = await call_model(
            settings,
            messages,
            1,
            schema_name="stimulus_question",
            schema=GeneratedStimulus.model_json_schema(),
        )
        try:
            generated = GeneratedStimulus.model_validate(json.loads(content))
            expected = question_type_for(context, 1)
            if generated.question.type != expected:
                raise ValueError(
                    f"Fragetyp {generated.question.type} statt {expected} geliefert"
                )
            data = generated.question.model_dump()
            if "time_limit_seconds" not in generated.question.model_fields_set:
                data["time_limit_seconds"] = default_time_limit(context)
            data["passage_id"] = "p1"
            data["image_url"] = None
            data["image_alt"] = None
            question = QuizQuestion(ordinal=1, **data)
            if context.compact:
                validate_compact(question)
            passage = Passage(id="p1", **generated.passage.model_dump())
            return passage, question, attempt
        except (json.JSONDecodeError, ValidationError, ValueError) as exc:
            if attempt == 2:
                raise GenerationError(
                    f"Stimulus blieb ungültig: {exc}", attempts=2
                ) from exc
            messages = [
                *messages,
                {"role": "assistant", "content": content},
                {
                    "role": "user",
                    "content": (
                        f"Die Ausgabe war ungültig: {exc}. Antworte erneut nur mit JSON."
                    ),
                },
            ]
    raise GenerationError("Stimulus konnte nicht erzeugt werden", attempts=2)


class GenerationService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
        event_bus: EventBus | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._events = event_bus
        self._running: set[tuple[UUID, int]] = set()
        self._tasks: set[asyncio.Task] = set()
        # Obergrenze gleichzeitiger Modellaufrufe (Schutz vor Upstream-Flut).
        self._semaphore = asyncio.Semaphore(max(1, settings.model_max_concurrency))

    # -- öffentliche Einstiege -------------------------------------------------

    def start(self, game_id: UUID) -> None:
        self._spawn(self._generate_game(game_id))

    def regenerate(self, game_id: UUID, ordinal: int) -> bool:
        key = (game_id, ordinal)
        if key in self._running:
            return False
        # Sofort reservieren: sonst können zwei Aufrufe vor dem Task-Start beide True sehen.
        self._running.add(key)
        self._spawn(self._regenerate(game_id, ordinal))
        return True

    # -- Ablauf ---------------------------------------------------------------

    def _spawn(self, coro) -> None:
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _generate_game(self, game_id: UUID) -> None:
        try:
            async with self._session_factory() as session:
                game = await session.get(Game, game_id)
                if game is None or game.closed_at is not None:
                    return
                count = game.question_count
                context = context_from_game(game)

            if context.game_type == "match_pairs":
                await self._generate_match_pairs(game_id, context)
                return
            if context.game_type == "escape_room":
                await self._generate_escape_room(game_id, context)
                return

            if context.stimulus and not context.passage_text:
                new_context = await self._generate_stimulus(game_id, context)
                if new_context is None:
                    return
                context = new_context
            else:
                await self._generate_question(game_id, 1, context=context)
            if count > 1:
                async with self._session_factory() as session:
                    reference = await self._reference_prompt(session, game_id)
                await asyncio.gather(
                    *(
                        self._generate_question(
                            game_id, ordinal, context=context, reference=reference
                        )
                        for ordinal in range(2, count + 1)
                    ),
                    return_exceptions=True,
                )
        except Exception:
            logger.exception("Generierung für Spiel %s abgebrochen", game_id)
        finally:
            await self._finalize_safely(game_id)

    async def _regenerate(self, game_id: UUID, ordinal: int) -> None:
        key = (game_id, ordinal)
        try:
            if ordinal == 1:
                async with self._session_factory() as session:
                    game = await session.get(Game, game_id)
                    if (
                        game is not None
                        and game.type == "quiz_race"
                        and game.stimulus
                        and not game.passages
                    ):
                        await self._generate_stimulus(
                            game_id, context_from_game(game), reserved=True
                        )
                        return
            await self._generate_question(game_id, ordinal, reserved=True)
        except Exception:
            logger.exception("Regenerierung von Frage %s in %s abgebrochen", ordinal, game_id)
        finally:
            self._running.discard(key)
            await self._finalize_safely(game_id)

    async def _finalize_safely(self, game_id: UUID) -> None:
        try:
            await self._finalize(game_id)
        except Exception:
            logger.exception("Status für Spiel %s konnte nicht gesetzt werden", game_id)

    async def _generate_match_pairs(
        self, game_id: UUID, context: GameContext
    ) -> None:
        try:
            async with self._semaphore:
                generated, attempts = await generate_match_pairs(
                    self._settings, context
                )
        except GenerationError as exc:
            logger.warning("Paare für Spiel %s bleiben offen: %s", game_id, exc)
            return
        if attempts > 1:
            logger.info("Paare für Spiel %s brauchten %s Versuche", game_id, attempts)

        async with self._session_factory() as session:
            game = await session.get(Game, game_id)
            if game is None or game.closed_at is not None:
                return
            game.pairs = [pair.model_dump(mode="json") for pair in generated.pairs]
            game.extra_right = list(generated.extra_right)
            await session.commit()

    async def _generate_escape_room(
        self, game_id: UUID, context: GameContext
    ) -> None:
        async with self._session_factory() as session:
            game = await session.get(Game, game_id)
            if game is None or game.closed_at is not None:
                return
            title = game.title
            content_language = game.content_language
            ui_language = game.ui_language
            grade_level = game.grade_level
        try:
            async with self._semaphore:
                escape_game, attempts = await generate_escape_room(
                    self._settings,
                    context,
                    game_id=game_id,
                    title=title,
                    content_language=content_language,
                    ui_language=ui_language,
                    grade_level=grade_level,
                )
        except GenerationError as exc:
            logger.warning(
                "Escape Room für Spiel %s bleibt offen: %s", game_id, exc
            )
            return
        if attempts > 1:
            logger.info(
                "Escape Room für Spiel %s brauchte %s Versuche", game_id, attempts
            )
        async with self._session_factory() as session:
            game = await session.get(Game, game_id)
            if game is None or game.closed_at is not None:
                return
            game.rooms = [room.model_dump(mode="json") for room in escape_game.rooms]
            game.escape_exit = escape_game.exit.model_dump(mode="json")
            await session.commit()

    async def _generate_stimulus(
        self, game_id: UUID, context: GameContext, *, reserved: bool = False
    ) -> GameContext | None:
        key = (game_id, 1)
        if not reserved:
            if key in self._running:
                return None
            self._running.add(key)
        try:
            try:
                async with self._semaphore:
                    passage, question, attempts = await generate_stimulus_question(
                        self._settings, context
                    )
            except GenerationError as exc:
                logger.warning("Stimulus für Spiel %s bleibt offen: %s", game_id, exc)
                return None
            if attempts > 1:
                logger.info("Stimulus für Spiel %s brauchte %s Versuche", game_id, attempts)

            async with self._session_factory() as session:
                game = await session.get(Game, game_id)
                if game is None or game.closed_at is not None:
                    return None
                game.passages = [passage.model_dump(mode="json")]
                row = await session.get(GameQuestion, (game_id, 1))
                payload = question.model_dump(mode="json")
                if row is None:
                    session.add(GameQuestion(game_id=game_id, ordinal=1, payload=payload))
                else:
                    row.payload = payload
                await session.commit()
            if self._events is not None:
                self._events.publish(
                    game_id,
                    {
                        "type": "question",
                        "question": question.to_public(game_id).model_dump(mode="json"),
                    },
                )
            return replace(context, passage_text=passage.text, passage_id=passage.id)
        finally:
            if not reserved:
                self._running.discard(key)

    async def _generate_question(
        self,
        game_id: UUID,
        ordinal: int,
        *,
        reserved: bool = False,
        context: GameContext | None = None,
        reference: str | None = None,
    ) -> None:
        key = (game_id, ordinal)
        if not reserved:
            if key in self._running:
                return
            self._running.add(key)
        try:
            if context is None:
                async with self._session_factory() as session:
                    game = await session.get(Game, game_id)
                    if game is None or game.closed_at is not None:
                        return
                    reference = await self._reference_prompt(session, game_id)
                    context = context_from_game(game)

            async with self._semaphore:
                question, attempts = await generate_question(
                    self._settings, context, ordinal, reference
                )
            if attempts > 1:
                logger.info(
                    "Frage %s für Spiel %s brauchte %s Versuche",
                    ordinal,
                    game_id,
                    attempts,
                )

            async with self._session_factory() as session:
                game = await session.get(Game, game_id)
                if game is None or game.closed_at is not None:
                    return
                row = await session.get(GameQuestion, (game_id, ordinal))
                payload = question.model_dump(mode="json")
                if row is None:
                    session.add(GameQuestion(game_id=game_id, ordinal=ordinal, payload=payload))
                else:
                    if row.payload.get("image_url"):
                        payload["image_url"] = row.payload["image_url"]
                        payload["image_alt"] = row.payload.get("image_alt")
                    row.payload = payload
                await session.commit()
                stored_question = QuizQuestion.model_validate(payload)
            if self._events is not None:
                self._events.publish(
                    game_id,
                    {
                        "type": "question",
                        "question": stored_question.to_public(game_id).model_dump(mode="json"),
                    },
                )
        except GenerationError as exc:
            logger.warning("Frage %s für Spiel %s bleibt offen: %s", ordinal, game_id, exc)
        finally:
            self._running.discard(key)

    async def _reference_prompt(self, session: AsyncSession, game_id: UUID) -> str | None:
        row = await session.get(GameQuestion, (game_id, 1))
        if row is None:
            return None
        return str(row.payload.get("prompt", "")) or None

    async def _finalize(self, game_id: UUID) -> None:
        async with self._session_factory() as session:
            game = await session.get(Game, game_id)
            if game is None or game.closed_at is not None:
                return
            if game.type == "match_pairs":
                game.status = "ready" if game.pairs else "failed"
            elif game.type == "escape_room":
                game.status = "ready" if game.rooms and game.escape_exit else "failed"
            else:
                rows = (
                    await session.execute(
                        select(GameQuestion.ordinal).where(GameQuestion.game_id == game_id)
                    )
                ).scalars().all()
                present = len(set(rows))
                if present == game.question_count:
                    game.status = "ready"
                elif present == 0:
                    game.status = "failed"
                else:
                    game.status = "partial"
            await session.commit()
            count = game.question_count
            status = game.status
        if self._events is not None:
            self._events.publish(
                game_id,
                {"type": "status", "status": status, "expected_question_count": count},
            )
            self._events.publish(
                game_id,
                {"type": "done", "status": status, "expected_question_count": count},
            )

    async def shutdown(self) -> None:
        """Offene Generierungs-Tasks beim Herunterfahren abbrechen."""
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
