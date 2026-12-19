"""Legt Escape Room Demo-Spiele für den manuellen Test an.

Aufruf aus ``backend/``::

    python -m scripts.seed_demo
    python -m scripts.seed_demo --database-url sqlite+aiosqlite:///./dev-local.db

Legt fehlende Tabellen und Spielspalten an (SQLite-freundlich), ersetzt die
Demo-Spiele mit festen IDs und druckt alle Links, Teamcodes und Türcodes.
"""

# ruff: noqa: E501 — die Demo-Texte sind bewusst ausformulierte Sätze.

from __future__ import annotations

import argparse
import asyncio
import os
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import delete, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models import (
    Answer,
    Base,
    Game,
    GamePlayer,
    GameQuestion,
    PlayerState,
    QuestionImage,
    Team,
    TeamProgress,
)
from schemas.game import EscapeRoomGame

FRONTEND_URL = "http://localhost:3000"

DEMO_TEAM2_ID = UUID("11111111-1111-4111-8111-111111111111")
DEMO_TEAM3_ID = UUID("22222222-2222-4222-8222-222222222222")
DEMO_SOLO_ID = UUID("33333333-3333-4333-8333-333333333333")
DEMO_DONE_ID = UUID("44444444-4444-4444-8444-444444444444")
DEMO_IDS = (DEMO_TEAM2_ID, DEMO_TEAM3_ID, DEMO_SOLO_ID, DEMO_DONE_ID)
# Feste Tokens nur für die lokale Demo-Datenbank, damit Links nach dem Neu-Anlegen stabil bleiben.
DEMO_TOKENS = {
    DEMO_TEAM2_ID: "demo-team2-auswertung",
    DEMO_TEAM3_ID: "demo-team3-auswertung",
    DEMO_SOLO_ID: "demo-solo-auswertung",
    DEMO_DONE_ID: "demo-fertig-auswertung",
}


def _mc(prompt: str, options: list[str], correct: int, explanation: str) -> dict:
    return {
        "type": "single_choice",
        "prompt": prompt,
        "options": options,
        "correct_index": correct,
        "explanation": explanation,
    }


def _tf(prompt: str, value: bool, explanation: str) -> dict:
    return {
        "type": "true_false",
        "prompt": prompt,
        "correct_value": value,
        "explanation": explanation,
    }


def _short(prompt: str, accepted: list[str], explanation: str) -> dict:
    return {
        "type": "short_answer",
        "prompt": prompt,
        "accepted_answers": accepted,
        "explanation": explanation,
    }


def _numeric(prompt: str, value: float, tolerance: float, explanation: str) -> dict:
    return {
        "type": "numeric",
        "prompt": prompt,
        "correct_value": value,
        "tolerance": tolerance,
        "explanation": explanation,
    }


def _ordering(prompt: str, options: list[str], explanation: str) -> dict:
    return {
        "type": "ordering",
        "prompt": prompt,
        "options": options,
        "explanation": explanation,
    }


def _cloze(
    prompt: str, body: str, blanks: list[tuple[list[str], int]], explanation: str
) -> dict:
    return {
        "type": "cloze",
        "prompt": prompt,
        "text": body,
        "blanks": [
            {"options": options, "correct_index": correct}
            for options, correct in blanks
        ],
        "explanation": explanation,
    }


def _room(
    ordinal: int,
    name: str,
    intro: str,
    door_label: str,
    item_name: str,
    item_description: str,
    *,
    seats: list[tuple[str, str, str, dict]] | None = None,
    questions: list[dict] | None = None,
) -> dict:
    door = {
        "label": door_label,
        "locked_text": "Die Tür bleibt zu, bis alle Fragen in diesem Raum gelöst sind.",
        "open_text": "Ein Klicken, die Tür schwingt auf und gibt den Weg frei.",
    }
    room: dict = {
        "id": f"r{ordinal}",
        "ordinal": ordinal,
        "name": name,
        "intro": intro,
        "door": door,
        "item": {
            "id": f"i{ordinal}",
            "name": item_name,
            "description": item_description,
        },
    }
    if seats is not None:
        room["seats"] = [
            {
                "seat": seat,
                "question": {"ordinal": position, **question},
                "clue": {"value": value, "text": clue_text},
            }
            for position, (seat, value, clue_text, question) in enumerate(seats, start=1)
        ]
        door["code"] = "".join(entry[1] for entry in seats)
    else:
        room["questions"] = [
            {"ordinal": position, **question}
            for position, question in enumerate(questions or [], start=1)
        ]
    return room


def photosynthese_rooms_team2() -> list[dict]:
    return [
        _room(
            1,
            "Die dunkle Kammer",
            "Du erwachst in einem Raum ohne Licht. Eine Pflanze in der Ecke streckt ihre Blätter dir entgegen.",
            "Tür zur grünen Kammer",
            "Blattlinse",
            "Eine Linse aus Blattgrün. Sie sammelt Licht wie ein echtes Blatt.",
            seats=[
                (
                    "A",
                    "4",
                    "Ziffer 1 ist 4.",
                    _mc(
                        "Welcher Teil der Pflanze fängt das Licht für die Photosynthese ein?",
                        ["Wurzel", "Stängel", "Blatt", "Blüte"],
                        2,
                        "Das Blatt enthält Chloroplasten und liegt flach im Licht. Die Wurzel nimmt Wasser auf, fängt aber kein Licht ein.",
                    ),
                ),
                (
                    "B",
                    "7",
                    "Ziffer 2 ist 7.",
                    _short(
                        "Welches Gas nehmen Pflanzen aus der Luft für die Photosynthese auf?",
                        ["CO2", "Kohlendioxid", "Kohlenstoffdioxid"],
                        "Pflanzen nehmen Kohlendioxid auf und bauen daraus mit Licht Glucose auf.",
                    ),
                ),
            ],
        ),
        _room(
            2,
            "Die grüne Kammer",
            "Ranken überziehen die Wände. Zwischen den Blättern summt es leise, und ein Wasserstrahl läuft die Wand hinab.",
            "Tür zur hellen Kammer",
            "Sonnenfaden",
            "Ein glühender Faden, der warmes Licht speichert und langsam abgibt.",
            seats=[
                (
                    "A",
                    "1",
                    "Ziffer 1 ist 1.",
                    _tf(
                        "Pflanzen betreiben auch im Dunkeln Photosynthese.",
                        False,
                        "Photosynthese braucht Licht. Ohne Licht läuft sie nicht ab, die Pflanze atmet dann nur.",
                    ),
                ),
                (
                    "B",
                    "9",
                    "Ziffer 2 ist 9.",
                    _cloze(
                        "Ergänze die Lücken.",
                        "Bei der Photosynthese entsteht {{1}} und {{2}}.",
                        [(["Glucose", "Sand"], 0), (["Sauerstoff", "Stickstoff"], 0)],
                        "Aus Kohlendioxid und Wasser entstehen mit Licht Glucose und Sauerstoff.",
                    ),
                ),
            ],
        ),
        _room(
            3,
            "Die helle Kammer",
            "Grelles Licht flutet den Raum. In der Mitte steht ein Tisch mit einem kleinen Rechenrätsel und einer Sammlung von Kärtchen.",
            "Tür zum Ausgang",
            "Sauerstoffkapsel",
            "Eine kleine Kapsel voll frischer Luft. Sie riecht nach Regen und Wiese.",
            seats=[
                (
                    "A",
                    "2",
                    "Ziffer 1 ist 2.",
                    _numeric(
                        "Ein Blatt bildet in einer Stunde 6 Einheiten Glucose. Wie viele Einheiten sind es in 7 Stunden?",
                        42,
                        0,
                        "6 mal 7 ergibt 42 Einheiten Glucose.",
                    ),
                ),
                (
                    "B",
                    "5",
                    "Ziffer 2 ist 5.",
                    _ordering(
                        "Bringe die Schritte der Photosynthese in die richtige Reihenfolge.",
                        [
                            "Licht wird von den Blättern aufgenommen",
                            "Wasser wird gespalten und Sauerstoff entsteht",
                            "Aus Kohlendioxid wird Glucose aufgebaut",
                        ],
                        "Zuerst fangen die Blätter Licht ein, dann wird Wasser gespalten, und am Ende entsteht Glucose.",
                    ),
                ),
            ],
        ),
    ]


def revolution_rooms_team3() -> list[dict]:
    return [
        _room(
            1,
            "Der Sturm auf die Bastille",
            "Steinwände, Fackelschein, ferne Rufe. Du stehst vor einem Tor, das seit Jahrhunderten verschlossen war.",
            "Tür zum Sitzungssaal",
            "Zugbrückenschlüssel",
            "Ein schwerer eiserner Schlüssel, der nach Pulver und Regen riecht.",
            seats=[
                (
                    "A",
                    "3",
                    "Ziffer 1 ist 3.",
                    _mc(
                        "In welchem Jahr begann die Französische Revolution?",
                        ["1789", "1776", "1848", "1914"],
                        0,
                        "Mit dem Sturm auf die Bastille am 14. Juli 1789 begann die Revolution. 1776 ist die Unabhängigkeitserklärung der USA.",
                    ),
                ),
                (
                    "B",
                    "8",
                    "Ziffer 2 ist 8.",
                    _short(
                        "Welcher französische König wurde 1793 hingerichtet?",
                        ["Ludwig XVI", "Ludwig 16", "Ludwig XVI."],
                        "Ludwig XVI. wurde 1793 in Paris hingerichtet.",
                    ),
                ),
                (
                    "C",
                    "1",
                    "Ziffer 3 ist 1.",
                    _tf(
                        "Die Erklärung der Menschenrechte entstand 1789.",
                        True,
                        "Die Nationalversammlung verabschiedete die Erklärung der Menschenrechte im August 1789.",
                    ),
                ),
            ],
        ),
        _room(
            2,
            "Der Sitzungssaal",
            "Lange Tische, zerstreute Papiere und ein Rednerpult. Die Abgeordneten haben den Saal fluchtartig verlassen.",
            "Tür zur Kaserne",
            "Siegel der Nationalversammlung",
            "Ein Wachssiegel mit dem Wahlspruch Freiheit, Gleichheit, Brüderlichkeit.",
            seats=[
                (
                    "A",
                    "7",
                    "Ziffer 1 ist 7.",
                    _mc(
                        "Welcher Stand stellte in der Nationalversammlung die Mehrheit?",
                        ["der Klerus", "der Adel", "das Bürgertum", "die Bauern"],
                        2,
                        "Die Nationalversammlung bestand vor allem aus dem Bürgertum; Adel und Klerus saßen in den anderen Ständen.",
                    ),
                ),
                (
                    "B",
                    "0",
                    "Ziffer 2 ist 0.",
                    _numeric(
                        "In welchem Jahr wurde Napoleon zum Kaiser gekrönt?",
                        1804,
                        0,
                        "Napoleon krönte sich im Dezember 1804 in Notre Dame selbst zum Kaiser.",
                    ),
                ),
                (
                    "C",
                    "6",
                    "Ziffer 3 ist 6.",
                    _ordering(
                        "Bringe die Ereignisse in die richtige Reihenfolge.",
                        [
                            "Sturm auf die Bastille",
                            "Erklärung der Menschenrechte",
                            "Hinrichtung des Königs",
                        ],
                        "1789 fiel die Bastille, kurz darauf entstanden die Menschenrechte, 1793 wurde der König hingerichtet.",
                    ),
                ),
            ],
        ),
        _room(
            3,
            "Die Kaserne",
            "Uniformen hängen an der Wand, Landkarten bedecken den Tisch. Von draußen hört man Trommeln.",
            "Tür zum Ausgang",
            "Kaisermedaille",
            "Eine goldene Medaille mit einem Adler und der Jahreszahl 1804.",
            seats=[
                (
                    "A",
                    "5",
                    "Ziffer 1 ist 5.",
                    _mc(
                        "Auf welche Insel wurde Napoleon 1814 zuerst verbannt?",
                        ["Elba", "Korsika", "St. Helena", "Sizilien"],
                        0,
                        "1814 kam Napoleon nach Elba. St. Helena folgte erst 1815 nach der Niederlage bei Waterloo.",
                    ),
                ),
                (
                    "B",
                    "4",
                    "Ziffer 2 ist 4.",
                    _short(
                        "Welches Land konnte Napoleon in den Koalitionskriegen nie besiegen?",
                        ["Großbritannien", "England"],
                        "Großbritannien blieb wegen seiner Flotte unbesiegt.",
                    ),
                ),
                (
                    "C",
                    "2",
                    "Ziffer 3 ist 2.",
                    _tf(
                        "Napoleon starb auf der Insel St. Helena.",
                        True,
                        "Napoleon starb 1821 im Exil auf St. Helena im Südatlantik.",
                    ),
                ),
            ],
        ),
    ]


def photosynthese_rooms_solo() -> list[dict]:
    return [
        _room(
            1,
            "Die dunkle Kammer",
            "Du erwachst in einem Raum ohne Licht. Eine Pflanze in der Ecke streckt ihre Blätter dir entgegen.",
            "Tür zur grünen Kammer",
            "Blattlinse",
            "Eine Linse aus Blattgrün. Sie sammelt Licht wie ein echtes Blatt.",
            questions=[
                _mc(
                    "Welcher Teil der Pflanze fängt das Licht für die Photosynthese ein?",
                    ["Wurzel", "Stängel", "Blatt", "Blüte"],
                    2,
                    "Das Blatt enthält Chloroplasten und liegt flach im Licht.",
                ),
                _tf(
                    "Ohne Licht läuft die Photosynthese nicht ab.",
                    True,
                    "Die Photosynthese braucht Licht als Energiequelle.",
                ),
            ],
        ),
        _room(
            2,
            "Die grüne Kammer",
            "Ranken überziehen die Wände. Zwischen den Blättern summt es leise, und ein Wasserstrahl läuft die Wand hinab.",
            "Tür zur hellen Kammer",
            "Sonnenfaden",
            "Ein glühender Faden, der warmes Licht speichert und langsam abgibt.",
            questions=[
                _short(
                    "Wie heißt der grüne Farbstoff in den Blättern?",
                    ["Chlorophyll", "Blattgrün"],
                    "Chlorophyll ist der grüne Farbstoff, der Licht aufnimmt.",
                ),
                _cloze(
                    "Ergänze die Lücken.",
                    "Bei der Photosynthese entsteht {{1}} und {{2}}.",
                    [(["Glucose", "Sand"], 0), (["Sauerstoff", "Stickstoff"], 0)],
                    "Aus Kohlendioxid und Wasser entstehen Glucose und Sauerstoff.",
                ),
            ],
        ),
        _room(
            3,
            "Die helle Kammer",
            "Grelles Licht flutet den Raum. In der Mitte steht ein Tisch mit einem kleinen Rechenrätsel und einer Sammlung von Kärtchen.",
            "Tür zum Ausgang",
            "Sauerstoffkapsel",
            "Eine kleine Kapsel voll frischer Luft. Sie riecht nach Regen und Wiese.",
            questions=[
                _numeric(
                    "Ein Blatt bildet in einer Stunde 6 Einheiten Glucose. Wie viele Einheiten sind es in 7 Stunden?",
                    42,
                    0,
                    "6 mal 7 ergibt 42 Einheiten Glucose.",
                ),
                _ordering(
                    "Bringe die Schritte der Photosynthese in die richtige Reihenfolge.",
                    [
                        "Licht wird von den Blättern aufgenommen",
                        "Wasser wird gespalten und Sauerstoff entsteht",
                        "Aus Kohlendioxid wird Glucose aufgebaut",
                    ],
                    "Zuerst Licht, dann Wasserspaltung, am Ende Glucose.",
                ),
            ],
        ),
    ]


EXIT = {
    "label": "Ausgang",
    "finish_text": "Frischer Sauerstoff strömt herein. Du bist draußen!",
}


def _game_model(
    game_id: UUID,
    *,
    title: str,
    grade_level: str,
    mode: str,
    team_size: int | None,
    rooms: list[dict],
) -> EscapeRoomGame:
    return EscapeRoomGame.model_validate(
        {
            "schema_version": 2,
            "game_id": str(game_id),
            "type": "escape_room",
            "mode": mode,
            "team_size": team_size,
            "title": title,
            "content_language": "de",
            "ui_language": "de",
            "grade_level": grade_level,
            "rooms": rooms,
            "exit": EXIT,
        }
    )


async def ensure_schema(engine) -> None:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
        if connection.dialect.name == "sqlite":
            result = await connection.execute(text("PRAGMA table_info(games)"))
            columns = {row[1] for row in result}
            additions = (
                ("escape_mode", "VARCHAR(10)"),
                ("team_size", "INTEGER"),
                ("rooms", "JSON"),
                ("escape_exit", "JSON"),
            )
            for name, ddl in additions:
                if name not in columns:
                    await connection.execute(
                        text(f"ALTER TABLE games ADD COLUMN {name} {ddl}")
                    )


def _game_row(
    model: EscapeRoomGame,
    *,
    topic: str,
    result_token: str,
    question_count: int,
    now: datetime,
) -> Game:
    return Game(
        id=model.game_id,
        result_token=result_token,
        status="ready",
        type="escape_room",
        title=model.title,
        topic=topic,
        grade_level=model.grade_level,
        content_language=model.content_language,
        ui_language=model.ui_language,
        question_count=question_count,
        difficulty="medium",
        feedback="immediate",
        time_limit_seconds=20,
        escape_mode=model.mode,
        team_size=model.team_size,
        rooms=[room.model_dump(mode="json") for room in model.rooms],
        escape_exit=model.exit.model_dump(mode="json"),
        created_at=now,
        expires_at=now + timedelta(days=7),
    )


async def seed(database_url: str) -> dict[str, dict]:
    engine = create_async_engine(database_url)
    await ensure_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    now = datetime.now(UTC)
    tokens = DEMO_TOKENS

    team2 = _game_model(
        DEMO_TEAM2_ID,
        title="Die drei Kammern der Photosynthese",
        grade_level="Klasse 7",
        mode="team",
        team_size=2,
        rooms=photosynthese_rooms_team2(),
    )
    team3 = _game_model(
        DEMO_TEAM3_ID,
        title="Revolution in drei Räumen",
        grade_level="Klasse 9",
        mode="team",
        team_size=3,
        rooms=revolution_rooms_team3(),
    )
    solo = _game_model(
        DEMO_SOLO_ID,
        title="Die drei Kammern der Photosynthese (allein)",
        grade_level="Klasse 7",
        mode="solo",
        team_size=None,
        rooms=photosynthese_rooms_solo(),
    )
    done = _game_model(
        DEMO_DONE_ID,
        title="Die drei Kammern der Photosynthese (fertig gespielt)",
        grade_level="Klasse 7",
        mode="team",
        team_size=2,
        rooms=photosynthese_rooms_team2(),
    )

    async with factory() as session:
        await _delete_demo(session)
        session.add_all(
            [
                _game_row(
                    team2,
                    topic="Photosynthese",
                    result_token=tokens[DEMO_TEAM2_ID],
                    question_count=6,
                    now=now,
                ),
                _game_row(
                    team3,
                    topic="Französische Revolution",
                    result_token=tokens[DEMO_TEAM3_ID],
                    question_count=9,
                    now=now,
                ),
                _game_row(
                    solo,
                    topic="Photosynthese",
                    result_token=tokens[DEMO_SOLO_ID],
                    question_count=6,
                    now=now,
                ),
                _game_row(
                    done,
                    topic="Photosynthese",
                    result_token=tokens[DEMO_DONE_ID],
                    question_count=6,
                    now=now,
                ),
            ]
        )
        await session.flush()
        await _seed_finished_team(session, done, now)
        await session.commit()
    await engine.dispose()

    def codes(model: EscapeRoomGame) -> list[tuple[str, str, dict[str, str]]]:
        result = []
        for room in model.rooms:
            clues = {
                entry.seat: entry.clue.value for entry in (room.seats or [])
            }
            result.append((room.id, room.door.code or "", clues))
        return result

    return {
        "team2": {
            "id": DEMO_TEAM2_ID,
            "token": tokens[DEMO_TEAM2_ID],
            "codes": codes(team2),
        },
        "team3": {
            "id": DEMO_TEAM3_ID,
            "token": tokens[DEMO_TEAM3_ID],
            "codes": codes(team3),
        },
        "solo": {
            "id": DEMO_SOLO_ID,
            "token": tokens[DEMO_SOLO_ID],
            "codes": codes(solo),
        },
        "done": {
            "id": DEMO_DONE_ID,
            "token": tokens[DEMO_DONE_ID],
            "codes": codes(done),
        },
    }


async def _delete_demo(session: AsyncSession) -> None:
    for model in (
        Answer,
        PlayerState,
        TeamProgress,
        Team,
        GameQuestion,
        GamePlayer,
        QuestionImage,
    ):
        await session.execute(delete(model).where(model.game_id.in_(DEMO_IDS)))
    await session.execute(delete(Game).where(Game.id.in_(DEMO_IDS)))


async def _seed_finished_team(
    session: AsyncSession, model: EscapeRoomGame, now: datetime
) -> None:
    """Ein fertig gespieltes Team, damit die Auswertung sofort etwas zeigt."""
    team_id = uuid4()
    team_code = "K7M2QX"
    session.add(Team(id=team_id, game_id=model.game_id, code=team_code, created_at=now))
    solved: list[str] = []
    inventory: list[str] = []
    for room in model.rooms:
        inventory.append(room.item.id)
        for entry in room.seats or []:
            solved.append(f"r{room.ordinal}_{entry.seat}")
    session.add(
        TeamProgress(
            game_id=model.game_id,
            team_id=team_id,
            current_room="exit",
            unlocked_rooms=["r1", "r2", "r3"],
            solved_items=solved,
            released_seats=[],
            inventory=inventory,
            door_attempts=1,
            updated_at=now,
        )
    )
    members = (("A", "Anna"), ("B", "Ben"))
    player_ids: dict[str, UUID] = {}
    for seat, name in members:
        player_id = uuid4()
        player_ids[seat] = player_id
        session.add(
            PlayerState(
                game_id=model.game_id,
                player_id=player_id,
                player_name=name,
                team_id=team_id,
                seat=seat,
                current_room="exit",
                unlocked_rooms=["r1", "r2", "r3"],
                solved_items=solved,
                inventory=inventory,
                attempts={},
                updated_at=now,
            )
        )
    for room in model.rooms:
        for entry in room.seats or []:
            question = entry.question
            if question.type == "single_choice":
                given = {"index": question.correct_index}
            elif question.type == "true_false":
                given = {"value": question.correct_value}
            elif question.type == "short_answer":
                given = {"text": question.accepted_answers[0].casefold()}
            elif question.type == "numeric":
                given = {"value": float(question.correct_value)}
            elif question.type == "cloze":
                given = {"blanks": [blank.correct_index for blank in question.blanks]}
            elif question.type == "ordering":
                given = {"order": list(range(len(question.options or [])))}
            else:
                given = {}
            session.add(
                Answer(
                    game_id=model.game_id,
                    player_id=player_ids[entry.seat],
                    player_name=dict(members)[entry.seat],
                    item_ref=f"r{room.ordinal}_{entry.seat}",
                    given=given,
                    correct=True,
                    points=1,
                    attempts=1,
                    created_at=now,
                    updated_at=now,
                )
            )
        door_ref = f"r{room.ordinal}_door"
        for seat, name in members:
            session.add(
                Answer(
                    game_id=model.game_id,
                    player_id=player_ids[seat],
                    player_name=name,
                    item_ref=door_ref,
                    given={"code": room.door.code}
                    if seat == "A"
                    else {"team_bonus": True},
                    correct=True,
                    points=2,
                    attempts=1,
                    created_at=now,
                    updated_at=now,
                )
            )


def _print_links(label: str, entry: dict) -> None:
    print(f"\n{label}")
    print(f"  Spielen:    {FRONTEND_URL}/play/{entry['id']}")
    print(f"  Vorschau:   {FRONTEND_URL}/game/{entry['id']}")
    print(f"  Auswertung: {FRONTEND_URL}/results/{entry['token']}")
    for room_id, code, clues in entry["codes"]:
        fragments = ", ".join(f"{seat}={value}" for seat, value in clues.items())
        if code:
            print(f"  {room_id}: Türcode {code} (Fragmente {fragments})")
        else:
            print(f"  {room_id}: Einzelspieler, Tür öffnet nach allen Fragen")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Escape Room Demo-Spiele anlegen")
    parser.add_argument(
        "--database-url",
        default=os.environ.get(
            "DATABASE_URL", "sqlite+aiosqlite:///./dev-local.db"
        ),
        help="SQLAlchemy-URL (Default: DATABASE_URL oder ./dev-local.db)",
    )
    args = parser.parse_args(argv)
    entries = asyncio.run(seed(args.database_url))
    print(f"Datenbank: {args.database_url}")
    _print_links("Team zu 2, Photosynthese (zum Selberpielen)", entries["team2"])
    _print_links("Team zu 3, Französische Revolution (zum Selberpielen)", entries["team3"])
    _print_links("Einzelspieler, Photosynthese", entries["solo"])
    _print_links("Team zu 2, fertig gespielt (Auswertung ansehen)", entries["done"])
    print("\nHinweis: Der fertige Demo-Auswertungslink zeigt ein Team mit 9 Punkten je Person.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
