"""Eval-Kennzahlen: Wortzerlegung und Dopplungserkennung."""

from __future__ import annotations

from eval.run import QuestionResult, _duplicates, _similarity, _words


def test_spanische_akzente_bleiben_ein_wort() -> None:
    words = _words("¿También más días?")

    assert "también" in words
    assert "más" in words
    assert "tambi" not in words


def test_akzent_variante_ist_aehnlich() -> None:
    similarity = _similarity(
        "¿Qué es la familia también?",
        "¿Qué es la familia tambien?",
    )

    assert similarity > 0.5


def test_paraphrase_mit_gleicher_antwort_zaehlt_als_dopplung() -> None:
    first = QuestionResult(
        ordinal=1,
        attempts=1,
        valid=True,
        prompt="Welches Dokument wurde 1789 von der Nationalversammlung verabschiedet?",
        options=[
            "Die Erklärung der Menschen- und Bürgerrechte",
            "Die Bill of Rights",
            "Die Magna Carta",
            "Das Grundgesetz",
        ],
        correct_index=0,
    )
    second = QuestionResult(
        ordinal=2,
        attempts=1,
        valid=True,
        prompt="Welches Dokument verabschiedete die französische Nationalversammlung 1789?",
        options=[
            "Die Erklärung der Menschen- und Bürgerrechte",
            "Die Unabhängigkeitserklärung",
            "Die Menschenrechtskonvention",
            "Die Verfassung von 1958",
        ],
        correct_index=0,
    )

    pairs, flagged, _ = _duplicates([first, second])

    assert pairs == 1
    assert flagged == 2


def test_synonyme_frage_ist_keine_dopplung() -> None:
    # Gleicher Satzrahmen, andere Formulierung, andere richtige Antwort:
    # Promptähnlichkeit 0,71, soll nicht als Dopplung zählen.
    first = QuestionResult(
        ordinal=1,
        attempts=1,
        valid=True,
        prompt="¿Qué es la familia española y cómo se dice también más días?",
        options=["La familia", "El colegio", "La casa", "El trabajo"],
        correct_index=0,
    )
    second = QuestionResult(
        ordinal=2,
        attempts=1,
        valid=True,
        prompt="¿Qué es la familia española y cómo se dice además otros días?",
        options=["El tiempo", "El dinero", "La ciudad", "El viaje"],
        correct_index=0,
    )

    pairs, flagged, _ = _duplicates([first, second])

    assert pairs == 0
    assert flagged == 0


def test_identischer_prompt_ist_dopplung() -> None:
    # Gleicher Prompt, verschiedene richtige Antworten: nur die Promptähnlichkeit
    # kann das Paar melden.
    first = QuestionResult(
        ordinal=1,
        attempts=1,
        valid=True,
        prompt="Welcher Teil der Pflanze nimmt Wasser auf?",
        options=["Wurzel", "Blatt", "Stängel", "Blüte"],
        correct_index=0,
    )
    second = QuestionResult(
        ordinal=2,
        attempts=1,
        valid=True,
        prompt="Welcher Teil der Pflanze nimmt Wasser auf?",
        options=["Blatt", "Stängel", "Blüte", "Wurzel"],
        correct_index=0,
    )

    pairs, flagged, _ = _duplicates([first, second])

    assert pairs == 1
    assert flagged == 2


def test_prompt_knapp_ueber_schwelle_ist_dopplung() -> None:
    # Ein Wort von 14 getauscht: Promptähnlichkeit 13/15 = 0,87, Antworten
    # verschieden, also zählt allein der Prompt.
    first = QuestionResult(
        ordinal=1,
        attempts=1,
        valid=True,
        prompt=(
            "Welches Dokument verabschiedete die französische Nationalversammlung "
            "im Jahr 1789 nach langen Beratungen in Versailles?"
        ),
        options=[
            "Die Erklärung der Menschenrechte",
            "Die Verfassung von 1791",
            "Der Staatsrat",
            "Das Königliche Dekret",
        ],
        correct_index=0,
    )
    second = QuestionResult(
        ordinal=2,
        attempts=1,
        valid=True,
        prompt=(
            "Welches Dokument verabschiedete die französische Nationalversammlung "
            "im Jahr 1789 nach kurzen Beratungen in Versailles?"
        ),
        options=[
            "Die Verfassung von 1791",
            "Die Erklärung der Menschenrechte",
            "Der Staatsrat",
            "Das Königliche Dekret",
        ],
        correct_index=0,
    )

    pairs, flagged, _ = _duplicates([first, second])

    assert pairs == 1
    assert flagged == 2


def test_prompt_knapp_unter_schwelle_ist_keine_dopplung() -> None:
    # Ein Wort von 12 getauscht: Promptähnlichkeit 11/13 = 0,846, knapp unter
    # der Schwelle, Antworten verschieden, also keine Dopplung.
    first = QuestionResult(
        ordinal=1,
        attempts=1,
        valid=True,
        prompt=(
            "Welches Dokument verabschiedete die französische Nationalversammlung "
            "im Jahr 1789 nach langen Beratungen?"
        ),
        options=[
            "Die Erklärung der Menschenrechte",
            "Die Verfassung von 1791",
            "Der Staatsrat",
            "Das Königliche Dekret",
        ],
        correct_index=0,
    )
    second = QuestionResult(
        ordinal=2,
        attempts=1,
        valid=True,
        prompt=(
            "Welches Dokument verabschiedete die französische Nationalversammlung "
            "im Jahr 1789 nach kurzen Beratungen?"
        ),
        options=[
            "Die Verfassung von 1791",
            "Die Erklärung der Menschenrechte",
            "Der Staatsrat",
            "Das Königliche Dekret",
        ],
        correct_index=0,
    )

    pairs, flagged, _ = _duplicates([first, second])

    assert pairs == 0
    assert flagged == 0


def test_verschiedene_fragen_sind_keine_dopplung() -> None:
    first = QuestionResult(
        ordinal=1,
        attempts=1,
        valid=True,
        prompt="Welcher Teil der Pflanze fängt Licht ein?",
        options=["Wurzel", "Stängel", "Blatt", "Blüte"],
        correct_index=2,
    )
    second = QuestionResult(
        ordinal=2,
        attempts=1,
        valid=True,
        prompt="Wann begann die Französische Revolution?",
        options=["1789", "1815", "1848", "1871"],
        correct_index=0,
    )

    pairs, flagged, _ = _duplicates([first, second])

    assert pairs == 0
    assert flagged == 0
