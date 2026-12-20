"""Backend-i18n für nutzergerichtete Texte (de/en).

Das Frontend schickt die gewünschte Sprache im ``Accept-Language``-Header
(ISO-konform, etwa ``de``, ``en-US``). Nicht unterstützte Sprachen und
fehlende Header fallen auf Deutsch zurück. Für SSE (``EventSource`` kann
keine Header senden) wird zusätzlich der Query-Parameter ``?locale=``
gelesen.

Die deutschen Texte hier sind die Quelle der Wahrheit; ``code``-Werte im
Fehlerumschlag bleiben davon unabhängig (``docs/api.md`` §2).
"""

from __future__ import annotations

from fastapi import Request

DEFAULT_LOCALE = "de"
SUPPORTED_LOCALES = ("de", "en")

STRINGS: dict[str, dict[str, str]] = {
    # Gemeinsame Spiel- und Zugriffsfehler
    "game_not_found": {
        "de": "Dieses Spiel gibt es nicht.",
        "en": "This game does not exist.",
    },
    "game_expired": {
        "de": "Dieses Spiel ist nicht mehr verfügbar.",
        "en": "This game is no longer available.",
    },
    "game_closed": {
        "de": "Dieses Spiel wurde beendet.",
        "en": "This game has been closed.",
    },
    "invalid_token": {
        "de": "Der Zugang ist ungültig.",
        "en": "The access token is invalid.",
    },
    "question_not_found": {
        "de": "Diese Frage gibt es nicht.",
        "en": "This question does not exist.",
    },
    "pair_not_found": {
        "de": "Dieses Paar gibt es nicht.",
        "en": "This pair does not exist.",
    },
    "image_not_found": {
        "de": "Dieses Bild gibt es nicht.",
        "en": "This image does not exist.",
    },
    "template_not_found": {
        "de": "Diese Vorlage gibt es nicht.",
        "en": "This template does not exist.",
    },
    "results_not_found": {
        "de": "Diese Auswertung gibt es nicht.",
        "en": "This report does not exist.",
    },
    "game_not_ready_question": {
        "de": "Diese Frage wird noch erzeugt.",
        "en": "This question is still being generated.",
    },
    "game_not_ready_pairs": {
        "de": "Die Paare werden noch erzeugt.",
        "en": "The pairs are still being generated.",
    },
    "regenerate_in_progress": {
        "de": "Die Frage wird bereits neu erzeugt.",
        "en": "This question is already being regenerated.",
    },
    "method_not_allowed": {
        "de": "Diese Anfragemethode ist nicht erlaubt.",
        "en": "This request method is not allowed.",
    },
    "invalid_request_body": {
        "de": "Die Anfrage ist ungültig.",
        "en": "The request is invalid.",
    },
    "rate_limited": {
        "de": "Zu viele Anfragen. Bitte kurz warten.",
        "en": "Too many requests. Please wait a moment.",
    },
    "request_too_large": {
        "de": "Die Anfrage ist zu groß.",
        "en": "The request is too large.",
    },
    # Spielanlage und Bilder (games.py)
    "generation_unconfigured": {
        "de": "Die Generierung ist noch nicht konfiguriert.",
        "en": "Game generation is not configured yet.",
    },
    "rate_limited_games": {
        "de": "Zu viele Spiele in kurzer Zeit. Bitte später erneut versuchen.",
        "en": "Too many games in a short time. Please try again later.",
    },
    "budget_games_exhausted": {
        "de": "Das Tagesbudget für neue Spiele ist erreicht.",
        "en": "The daily budget for new games has been reached.",
    },
    "rate_limited_streams": {
        "de": "Zu viele offene Streams. Bitte kurz warten.",
        "en": "Too many open streams. Please wait a moment.",
    },
    "rate_limited_regenerate": {
        "de": "Zu viele Neuversuche in kurzer Zeit. Bitte später erneut versuchen.",
        "en": "Too many retries in a short time. Please try again later.",
    },
    "image_too_large": {
        "de": "Das Bild ist zu groß (maximal 2 MB).",
        "en": "The image is too large (maximum 2 MB).",
    },
    "image_invalid": {
        "de": "Nur JPEG, PNG oder WebP werden unterstützt.",
        "en": "Only JPEG, PNG or WebP are supported.",
    },
    # Antworten (answers.py)
    "expected_single_answer": {
        "de": "Diese Frage erwartet genau eine Antwort.",
        "en": "This question expects exactly one answer.",
    },
    "option_not_found": {
        "de": "Diese Antwortmöglichkeit gibt es nicht.",
        "en": "This answer option does not exist.",
    },
    "expected_multiple_answers": {
        "de": "Diese Frage erwartet mehrere Antworten.",
        "en": "This question expects multiple answers.",
    },
    "duplicate_answers": {
        "de": "Antworten dürfen sich nicht wiederholen.",
        "en": "Answers must not be repeated.",
    },
    "expected_order": {
        "de": "Diese Frage erwartet eine Reihenfolge.",
        "en": "This question expects an order.",
    },
    "order_invalid": {
        "de": "Die Reihenfolge muss jedes Element genau einmal enthalten.",
        "en": "The order must contain each element exactly once.",
    },
    "expected_true_false": {
        "de": "Diese Frage erwartet richtig oder falsch.",
        "en": "This question expects true or false.",
    },
    "expected_blanks": {
        "de": "Diese Frage erwartet Antworten pro Lücke.",
        "en": "This question expects an answer for each gap.",
    },
    "blanks_incomplete": {
        "de": "Es müssen alle Lücken beantwortet werden.",
        "en": "All gaps must be answered.",
    },
    "expected_number": {
        "de": "Diese Frage erwartet eine Zahl.",
        "en": "This question expects a number.",
    },
    "expected_point": {
        "de": "Diese Frage erwartet eine Position.",
        "en": "This question expects a position.",
    },
    "expected_short_answer": {
        "de": "Diese Frage erwartet eine kurze Antwort.",
        "en": "This question expects a short answer.",
    },
    "expected_anagram": {
        "de": "Diese Frage erwartet ein Lösungswort.",
        "en": "This question expects a solution word.",
    },
    "answer_empty": {
        "de": "Die Antwort ist leer.",
        "en": "The answer is empty.",
    },
    "expected_answer": {
        "de": "Diese Frage erwartet eine Antwort.",
        "en": "This question expects an answer.",
    },
    "expected_match": {
        "de": "Diese Frage erwartet eine Zuordnung.",
        "en": "This question expects a match.",
    },
    "match_correct": {
        "de": "Richtig zugeordnet.",
        "en": "Correctly matched.",
    },
    "match_incorrect": {
        "de": "Noch nicht die richtige Zuordnung. Versuch es nochmal.",
        "en": "Not the right match yet. Try again.",
    },
    "answer_already_submitted": {
        "de": "Für diese Frage liegt schon eine Antwort vor.",
        "en": "An answer has already been submitted for this question.",
    },
    "budget_answers_exhausted": {
        "de": "Das Tagesbudget für Antworten ist erreicht.",
        "en": "The daily budget for answers has been reached.",
    },
    "rate_limited_answers": {
        "de": "Zu viele Antworten in kurzer Zeit. Bitte kurz warten.",
        "en": "Too many answers in a short time. Please wait a moment.",
    },
    "answers_locked": {
        "de": "Die Antworten sind nach der Abgabe gesperrt.",
        "en": "Answers are locked after submission.",
    },
    # Abschluss und Rangliste (players.py)
    "finish_requires_end_mode": {
        "de": "Nur Probeklausuren (feedback=end) werden abgegeben.",
        "en": "Only practice tests (feedback=end) can be submitted.",
    },
    "finish_failed": {
        "de": "Die Abgabe konnte nicht gespeichert werden.",
        "en": "The submission could not be saved.",
    },
    "not_finished": {
        "de": "Diese Person hat noch nicht abgegeben.",
        "en": "This person has not submitted yet.",
    },
    "leaderboard_not_available": {
        "de": "Die Rangliste ist erst nach dem Spielende verfügbar.",
        "en": "The leaderboard is only available after the game has ended.",
    },
    # Quellen (sources.py)
    "source_scheme_only": {
        "de": "Nur http(s)-Links sind erlaubt.",
        "en": "Only http(s) links are allowed.",
    },
    "source_port_only": {
        "de": "Nur Port 80 und 443 sind erlaubt.",
        "en": "Only ports 80 and 443 are allowed.",
    },
    "source_missing_host": {
        "de": "Der Link enthält keinen Host.",
        "en": "The link contains no host.",
    },
    "source_unresolvable": {
        "de": "Der Host ist nicht auflösbar.",
        "en": "The host cannot be resolved.",
    },
    "source_private_address": {
        "de": "Private oder reservierte Adressen sind nicht erlaubt.",
        "en": "Private or reserved addresses are not allowed.",
    },
    "source_redirect_without_target": {
        "de": "Weiterleitung ohne Ziel.",
        "en": "Redirect without a target.",
    },
    "source_status": {
        "de": "Die Quelle antwortet mit {status}.",
        "en": "The source responds with status {status}.",
    },
    "source_not_text": {
        "de": "Die Quelle ist kein Text (Content-Type).",
        "en": "The source is not text (content type).",
    },
    "source_too_large": {
        "de": "Die Quelle ist zu groß.",
        "en": "The source is too large.",
    },
    "source_unreachable": {
        "de": "Die Quelle ist nicht erreichbar.",
        "en": "The source is unreachable.",
    },
    "source_too_many_redirects": {
        "de": "Zu viele Weiterleitungen.",
        "en": "Too many redirects.",
    },
    "source_no_text": {
        "de": "Auf der Seite wurde kein lesbarer Text gefunden.",
        "en": "No readable text was found on the page.",
    },
    "source_no_transcript": {
        "de": "Für dieses Video ist kein Transkript verfügbar.",
        "en": "No transcript is available for this video.",
    },
    "source_invalid_youtube": {
        "de": "Das ist kein gültiger YouTube-Link.",
        "en": "This is not a valid YouTube link.",
    },
    "source_transcript_empty": {
        "de": "Das Transkript ist leer.",
        "en": "The transcript is empty.",
    },
    "source_pdf_unreadable": {
        "de": "Das PDF ist nicht lesbar.",
        "en": "The PDF is not readable.",
    },
    "source_pdf_no_text": {
        "de": "Das PDF enthält keinen extrahierbaren Text (vermutlich ein Scan).",
        "en": "The PDF contains no extractable text (probably a scan).",
    },
    "source_doc_unreadable": {
        "de": "Das Dokument ist nicht lesbar.",
        "en": "The document is not readable.",
    },
    "source_doc_no_text": {
        "de": "Das Dokument enthält keinen Text.",
        "en": "The document contains no text.",
    },
    "source_file_empty": {
        "de": "Die Datei ist leer.",
        "en": "The file is empty.",
    },
    "source_file_too_large": {
        "de": "Die Datei ist zu groß (maximal 5 MB).",
        "en": "The file is too large (maximum 5 MB).",
    },
    "source_file_type": {
        "de": "Dateityp nicht unterstützt. Erlaubt: PDF, DOCX, TXT, MD.",
        "en": "File type not supported. Allowed: PDF, DOCX, TXT, MD.",
    },
    "source_unreadable": {
        "de": "Die Quelle konnte nicht gelesen werden.",
        "en": "The source could not be read.",
    },
    # Escape Room (escape_room.py, answers.py, results.py)
    "escape_no_team_mode": {
        "de": "Dieses Spiel hat keinen Gruppenmodus.",
        "en": "This game has no team mode.",
    },
    "escape_not_ready": {
        "de": "Das Spiel wird noch erzeugt.",
        "en": "The game is still being generated.",
    },
    "escape_team_not_found": {
        "de": "Diesen Teamcode gibt es nicht.",
        "en": "This team code does not exist.",
    },
    "escape_already_in_team": {
        "de": "Diese Person ist schon in einem anderen Team.",
        "en": "This person is already in another team.",
    },
    "escape_team_full": {
        "de": "Dieses Team ist schon voll.",
        "en": "This team is already full.",
    },
    "escape_seat_taken": {
        "de": "Dieser Sitz ist schon belegt.",
        "en": "This seat is already taken.",
    },
    "escape_team_required": {
        "de": "Tritt zuerst einem Team bei.",
        "en": "Join a team first.",
    },
    "escape_seat_not_found": {
        "de": "Diesen Sitz gibt es nicht.",
        "en": "This seat does not exist.",
    },
    "escape_own_seat": {
        "de": "Den eigenen Sitz kann man nicht freigeben.",
        "en": "You cannot release your own seat.",
    },
    "escape_state_not_supported": {
        "de": "Dieses Spiel hat keinen Escape Room Zustand.",
        "en": "This game has no escape room state.",
    },
    "escape_state_forbidden": {
        "de": "Der Zugang zu diesem Spielstand ist ungültig.",
        "en": "Access to this game state is invalid.",
    },
    "escape_team_code_failed": {
        "de": "Der Teamcode konnte nicht erzeugt werden.",
        "en": "The team code could not be generated.",
    },
    "escape_team_create_failed": {
        "de": "Das Team konnte nicht angelegt werden.",
        "en": "The team could not be created.",
    },
    "escape_puzzle_not_found": {
        "de": "Dieses Rätsel gibt es nicht.",
        "en": "This puzzle does not exist.",
    },
    "escape_expected_text": {
        "de": "Das Rätsel erwartet eine Antwort.",
        "en": "The puzzle expects an answer.",
    },
    "escape_team_finished": {
        "de": "Das Spiel ist für dieses Team beendet.",
        "en": "The game is finished for this team.",
    },
    "escape_wrong_team": {
        "de": "Das ist noch nicht die Lösung. Sprecht euch noch einmal ab und versucht es erneut.",
        "en": "That is not the solution yet. Talk it over and try again.",
    },
    "escape_wrong_solo": {
        "de": "Das ist noch nicht richtig. Versuch es noch einmal.",
        "en": "Not quite right yet. Try again.",
    },
    "escape_already_solved": {
        "de": "Das Rätsel wurde schon gelöst.",
        "en": "The puzzle has already been solved.",
    },
    "escape_room_locked": {
        "de": "Dieser Raum ist noch nicht freigeschaltet.",
        "en": "This room is not unlocked yet.",
    },
    "csv.escape_puzzle": {
        "de": "Raum {room} Rätsel",
        "en": "Room {room} puzzle",
    },
    "csv.escape_question": {
        "de": "Raum {room} Frage {question}",
        "en": "Room {room} question {question}",
    },
}

CSV_HEADER: dict[str, list[str]] = {
    "de": ["Spieler", "Frage", "Kompetenz", "Aufgabe", "Antwort", "Lösung",
           "Richtig", "Punkte"],
    "en": ["Player", "Question", "Skill", "Task", "Answer", "Solution",
           "Correct", "Points"],
}

CSV_YES: dict[str, str] = {"de": "ja", "en": "yes"}
CSV_NO: dict[str, str] = {"de": "nein", "en": "no"}
CSV_TRUE: dict[str, str] = {"de": "Richtig", "en": "True"}
CSV_FALSE: dict[str, str] = {"de": "Falsch", "en": "False"}
CSV_RADIUS: dict[str, str] = {"de": "Radius", "en": "radius"}
CSV_FILENAME: dict[str, str] = {"de": "ergebnisse", "en": "results"}


def t(key: str, locale: str = DEFAULT_LOCALE, /, **kwargs: object) -> str:
    """Übersetzt einen Schlüssel; unbekannte Keys fallen auf Deutsch zurück."""
    table = STRINGS.get(key) or {}
    text = table.get(locale) or table.get(DEFAULT_LOCALE) or key
    if kwargs:
        text = text.format(**kwargs)
    return text


def _match(tag: str) -> str | None:
    """Primär-Subtag eines ISO-Sprachtags, etwa ``en-US`` → ``en``."""
    primary = tag.strip().lower().replace("_", "-").split("-", 1)[0]
    return primary if primary in SUPPORTED_LOCALES else None


def resolve_locale(
    accept_language: str | None = None,
    query: str | None = None,
) -> str:
    """Beste unterstützte Sprache aus ``Accept-Language``, sonst Default.

    ``query`` (``?locale=``) überschreibt den Header — nötig für SSE, weil
    ``EventSource`` keine Header senden kann.
    """
    if query:
        matched = _match(query)
        if matched:
            return matched
    best_q, best = -1.0, None
    for part in (accept_language or "").split(","):
        tag, _, q_part = part.partition(";")
        q = 1.0
        q_part = q_part.strip().lower()
        if q_part.startswith("q="):
            try:
                q = float(q_part[2:])
            except ValueError:
                q = 0.0
        matched = _match(tag)
        if matched and q > best_q:
            best_q, best = q, matched
    return best or DEFAULT_LOCALE


def locale_from_request(request: Request) -> str:
    """Sprache für einen Request: ``?locale=`` überschreibt ``Accept-Language``."""
    return resolve_locale(
        request.headers.get("accept-language"),
        request.query_params.get("locale"),
    )
