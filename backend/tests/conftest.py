"""Test-Setup: SQLite statt Postgres, Fake-Generator statt Fireworks."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import Settings, get_settings
from app.db import get_session, get_session_factory_dep
from app.deps import get_generator
from app.main import app
from app.models import Base, Game, GameQuestion

QUESTION_PAYLOAD: dict[str, Any] = {
    "prompt": "Welcher Teil der Pflanze fängt Licht ein?",
    "options": ["Wurzel", "Stängel", "Blatt", "Blüte"],
    "correct_index": 2,
    "explanation": "Das Blatt enthält Chloroplasten.",
    "time_limit_seconds": 20,
}


def question_payload(ordinal: int, correct_index: int = 2) -> dict[str, Any]:
    return {
        **QUESTION_PAYLOAD,
        "ordinal": ordinal,
        "type": "single_choice",
        "prompt": f"Frage {ordinal}: Welcher Teil der Pflanze fängt Licht ein?",
        "correct_index": correct_index,
        "explanation": f"Erklärung zu Frage {ordinal}.",
    }


def multi_question_payload(ordinal: int) -> dict[str, Any]:
    return {
        "ordinal": ordinal,
        "type": "multi_select",
        "prompt": f"Frage {ordinal}: Welche Teile gehören zur Pflanze?",
        "options": ["Wurzel", "Blatt", "Stein", "Stängel"],
        "correct_indices": [0, 1, 3],
        "explanation": f"Erklärung zu Frage {ordinal} (mehrere richtig).",
        "time_limit_seconds": 20,
    }


def ordering_question_payload(ordinal: int) -> dict[str, Any]:
    return {
        "ordinal": ordinal,
        "type": "ordering",
        "prompt": f"Frage {ordinal}: Bringe die Schritte in die richtige Reihenfolge.",
        "options": ["Licht", "Wasser", "Glucose"],
        "explanation": f"Erklärung zu Frage {ordinal} (Reihenfolge).",
        "time_limit_seconds": 20,
    }


def anagram_question_payload(ordinal: int) -> dict[str, Any]:
    return {
        "ordinal": ordinal,
        "type": "anagram",
        "prompt": f"Frage {ordinal}: Welches Wort wird hier gesucht?",
        "solution": "Photosynthese",
        "explanation": f"Erklärung zu Frage {ordinal} (Anagramm).",
        "time_limit_seconds": 20,
    }


def true_false_question_payload(ordinal: int) -> dict[str, Any]:
    return {
        "ordinal": ordinal,
        "type": "true_false",
        "prompt": f"Aussage {ordinal}: Pflanzen betreiben Photosynthese.",
        "correct_value": True,
        "explanation": f"Erklärung zu Frage {ordinal} (richtig/falsch).",
        "time_limit_seconds": 20,
    }


def cloze_question_payload(ordinal: int) -> dict[str, Any]:
    return {
        "ordinal": ordinal,
        "type": "cloze",
        "prompt": f"Frage {ordinal}: Ergänze die Lücken.",
        "text": "Pflanzen brauchen {{1}} und {{2}}.",
        "blanks": [
            {"options": ["Licht", "Sand"], "correct_index": 0},
            {"options": ["Wasser", "Stein"], "correct_index": 0},
        ],
        "explanation": f"Erklärung zu Frage {ordinal} (Lückentext).",
        "time_limit_seconds": 20,
    }


def short_answer_question_payload(ordinal: int) -> dict[str, Any]:
    return {
        "ordinal": ordinal,
        "type": "short_answer",
        "prompt": f"Frage {ordinal}: Welches Wort beschreibt die Lichtreaktion?",
        "accepted_answers": ["Photosynthese", "Fotosynthese"],
        "explanation": f"Erklärung zu Frage {ordinal} (Kurzantwort).",
        "time_limit_seconds": 20,
    }


def numeric_question_payload(ordinal: int) -> dict[str, Any]:
    return {
        "ordinal": ordinal,
        "type": "numeric",
        "prompt": f"Frage {ordinal}: Berechne 6 mal 7.",
        "correct_value": 42,
        "tolerance": 0.5,
        "explanation": f"Erklärung zu Frage {ordinal} (Zahl).",
        "time_limit_seconds": 20,
    }


def hotspot_question_payload(ordinal: int) -> dict[str, Any]:
    return {
        "ordinal": ordinal,
        "type": "hotspot",
        "prompt": f"Frage {ordinal}: Tippe auf das Blatt im Diagramm.",
        "diagram_svg": (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
            '<rect x="10" y="10" width="80" height="80" fill="#9be7a0"/>'
            "</svg>"
        ),
        "alt_text": "Diagramm einer Pflanze",
        "hotspot": {"x": 0.5, "y": 0.5, "radius": 0.1},
        "explanation": f"Erklärung zu Frage {ordinal} (Hotspot).",
        "time_limit_seconds": 20,
    }


def stimulus_passage_payload() -> dict[str, Any]:
    return {
        "id": "p1",
        "title": "Photosynthese",
        "text": "Pflanzen brauchen Licht und Wasser, um Glucose herzustellen.",
        "format": "plain",
    }


def match_pairs_payload() -> list[dict[str, Any]]:
    return [
        {"id": "p1", "left": "Chloroplast", "right": "Ort der Photosynthese"},
        {"id": "p2", "left": "Stomata", "right": "Aufnahme von CO2"},
        {"id": "p3", "left": "Glucose", "right": "Produkt der Photosynthese"},
    ]


def escape_exit_payload() -> dict[str, Any]:
    return {
        "label": "Ausgang",
        "finish_text": "Frischer Sauerstoff strömt herein. Du bist draußen!",
    }


def escape_team_rooms(team_size: int = 2, room_count: int = 3) -> list[dict[str, Any]]:
    """Räume mit gemeinsamem Rätsel und verteilten Hinweisen."""
    rooms = [
        {
            "id": "r1",
            "ordinal": 1,
            "name": "Kammer 1",
            "intro": "Du betrittst Kammer 1 und siehst eine Pflanze.",
            "puzzle": {
                "kind": "code",
                "prompt": "Findet die zweiteilige Zahl für das erste Schloss.",
                "answer": "47",
                "explanation": "Vier Himmelsrichtungen und sieben Wochentage ergeben 47.",
                "clues": [
                    {
                        "seat": "A",
                        "lines": [
                            "Die erste Ziffer ist die Zahl der Himmelsrichtungen.",
                            "Die erste Ziffer ist gerade.",
                            "Sie ist kleiner als fünf.",
                        ],
                    },
                    {
                        "seat": "B",
                        "lines": [
                            "Die zweite Ziffer ist die Zahl der Wochentage.",
                            "Die zweite Ziffer ist ungerade.",
                            "Sie liegt zwischen sechs und acht.",
                        ],
                    },
                    {
                        "seat": "C",
                        "lines": [
                            "Die Ziffern ergeben zusammen elf.",
                            "Die zweite Ziffer ist um drei größer als die erste.",
                            "Keine Ziffer ist null.",
                        ],
                    },
                ][:team_size],
            },
            "door": {
                "label": "Tür aus Kammer 1",
                "locked_text": "Die Tür bleibt zu, bis das Rätsel gelöst ist.",
                "open_text": "Ein Klicken, die Tür schwingt auf.",
            },
            "item": {
                "id": "i1",
                "name": "Gegenstand 1",
                "description": "Ein Fundstück aus Kammer 1.",
            },
        },
        {
            "id": "r2",
            "ordinal": 2,
            "name": "Kammer 2",
            "intro": "Du betrittst Kammer 2 und siehst eine Pflanze.",
            "puzzle": {
                "kind": "cipher",
                "prompt": "Entschlüsselt die geheime Botschaft für das zweite Schloss.",
                "answer": "MOND",
                "explanation": "PRQG mit Verschiebung 3 zurück ergibt MOND.",
                "cipher_shift": 3,
                "clues": [
                    {
                        "seat": "A",
                        "lines": [
                            "Die Botschaft lautet: PRQG",
                            "Die Botschaft hat vier Buchstaben.",
                            "Es ist kein Name.",
                        ],
                    },
                    {
                        "seat": "B",
                        "lines": [
                            "Verschiebe jeden Buchstaben um 3 Stellen zurück.",
                            "Das Alphabet beginnt bei A.",
                            "Ziffern bleiben unverändert.",
                        ],
                    },
                    {
                        "seat": "C",
                        "lines": [
                            "Das Wort hat vier Buchstaben und scheint nachts.",
                            "Am Himmel steht es rund und hell.",
                            "Es ist kein Stern.",
                        ],
                    },
                ][:team_size],
            },
            "door": {
                "label": "Tür aus Kammer 2",
                "locked_text": "Die Tür bleibt zu, bis das Rätsel gelöst ist.",
                "open_text": "Ein Klicken, die Tür schwingt auf.",
            },
            "item": {
                "id": "i2",
                "name": "Gegenstand 2",
                "description": "Ein Fundstück aus Kammer 2.",
            },
        },
        {
            "id": "r3",
            "ordinal": 3,
            "name": "Kammer 3",
            "intro": "Du betrittst Kammer 3 und siehst eine Pflanze.",
            "puzzle": {
                "kind": "code",
                "prompt": "Findet die Zahl für das letzte Schloss.",
                "answer": "25",
                "explanation": "Zwei Augen und fünf Finger an einer Hand ergeben 25.",
                "clues": [
                    {
                        "seat": "A",
                        "lines": [
                            "Die erste Ziffer ist die Zahl der Augen eines Menschen.",
                            "Die erste Ziffer ist gerade.",
                            "Sie ist die kleinste gerade Ziffer.",
                        ],
                    },
                    {
                        "seat": "B",
                        "lines": [
                            "Die zweite Ziffer ist die Zahl der Finger an einer Hand.",
                            "Die zweite Ziffer ist ungerade.",
                            "Sie ist größer als drei.",
                        ],
                    },
                    {
                        "seat": "C",
                        "lines": [
                            "Die Lösung liegt zwischen zwanzig und dreißig.",
                            "Die zweite Ziffer ist um drei größer als die erste.",
                            "Beide Ziffern sind verschieden.",
                        ],
                    },
                ][:team_size],
            },
            "door": {
                "label": "Tür aus Kammer 3",
                "locked_text": "Die Tür bleibt zu, bis das Rätsel gelöst ist.",
                "open_text": "Ein Klicken, die Tür schwingt auf.",
            },
            "item": {
                "id": "i3",
                "name": "Gegenstand 3",
                "description": "Ein Fundstück aus Kammer 3.",
            },
        },
    ]
    for ordinal in range(4, room_count + 1):
        answer = f"{ordinal}{ordinal}"
        rooms.append(
            {
                "id": f"r{ordinal}",
                "ordinal": ordinal,
                "name": f"Kammer {ordinal}",
                "intro": f"Du betrittst Kammer {ordinal} und siehst eine Pflanze.",
                "puzzle": {
                    "kind": "code",
                    "prompt": f"Findet den Code für Raum {ordinal}.",
                    "answer": answer,
                    "explanation": f"Die Nummer des Raums zweimal ergibt {answer}.",
                    "clues": [
                        {
                            "seat": "A",
                            "lines": [
                                "Die erste Ziffer ist die Nummer dieses Raums.",
                                "Die Nummer liegt zwischen eins und sechs.",
                                "Die Nummer ist größer als zwei.",
                            ],
                        },
                        {
                            "seat": "B",
                            "lines": [
                                "Die zweite Ziffer ist dieselbe wie die erste.",
                                "Beide Ziffern sind gleich.",
                                "Keine Ziffer ist null.",
                            ],
                        },
                        {
                            "seat": "C",
                            "lines": [
                                "Die beiden Ziffern sind gleich.",
                                "Die Zahl ist zweistellig.",
                                "Die Zahl ist durch elf teilbar.",
                            ],
                        },
                    ][:team_size],
                },
                "door": {
                    "label": f"Tür aus Kammer {ordinal}",
                    "locked_text": "Die Tür bleibt zu, bis das Rätsel gelöst ist.",
                    "open_text": "Ein Klicken, die Tür schwingt auf.",
                },
                "item": {
                    "id": f"i{ordinal}",
                    "name": f"Gegenstand {ordinal}",
                    "description": f"Ein Fundstück aus Kammer {ordinal}.",
                },
            }
        )
    return rooms[:room_count]


def escape_solo_rooms(room_count: int = 3) -> list[dict[str, Any]]:
    rooms: list[dict[str, Any]] = []
    for ordinal in range(1, room_count + 1):
        questions = [
            {
                "ordinal": position,
                "type": "single_choice",
                "prompt": f"Raum {ordinal} Frage {position}: Welcher Teil fängt Licht ein?",
                "options": ["Wurzel", "Stängel", "Blatt", "Blüte"],
                "correct_index": 2,
                "explanation": f"Erklärung Raum {ordinal} Frage {position}.",
            }
            for position in (1, 2)
        ]
        rooms.append(
            {
                "id": f"r{ordinal}",
                "ordinal": ordinal,
                "name": f"Kammer {ordinal}",
                "intro": f"Du betrittst Kammer {ordinal} und siehst eine Pflanze.",
                "questions": questions,
                "door": {
                    "label": f"Tür aus Kammer {ordinal}",
                    "locked_text": "Die Tür bleibt zu, bis alle Fragen gelöst sind.",
                    "open_text": "Ein Klicken, die Tür schwingt auf.",
                },
                "item": {
                    "id": f"i{ordinal}",
                    "name": f"Gegenstand {ordinal}",
                    "description": f"Ein Fundstück aus Kammer {ordinal}.",
                },
            }
        )
    return rooms


def payload_for(ordinal: int, question_type: str) -> dict[str, Any]:
    if question_type == "multi_select":
        return multi_question_payload(ordinal)
    if question_type == "ordering":
        return ordering_question_payload(ordinal)
    if question_type == "anagram":
        return anagram_question_payload(ordinal)
    if question_type == "true_false":
        return true_false_question_payload(ordinal)
    if question_type == "cloze":
        return cloze_question_payload(ordinal)
    if question_type == "short_answer":
        return short_answer_question_payload(ordinal)
    if question_type == "numeric":
        return numeric_question_payload(ordinal)
    if question_type == "hotspot":
        return hotspot_question_payload(ordinal)
    return question_payload(ordinal)


class FakeGenerator:
    """Füllt Fragen sofort, ohne Modellaufruf. Zeichnet Aufrufe auf."""

    def __init__(self, factory: async_sessionmaker[AsyncSession]) -> None:
        self._factory = factory
        self.started: list[UUID] = []
        self.regenerated: list[tuple[UUID, int]] = []
        self.fail_ordinals: set[int] = set()

    def start(self, game_id: UUID) -> None:
        self.started.append(game_id)
        asyncio.create_task(self._fill(game_id))

    def regenerate(self, game_id: UUID, ordinal: int) -> bool:
        self.regenerated.append((game_id, ordinal))
        asyncio.create_task(self._fill_one(game_id, ordinal))
        return True

    async def _fill(self, game_id: UUID) -> None:
        async with self._factory() as session:
            game = await session.get(Game, game_id)
            if game is None:
                return
            if game.type == "match_pairs":
                game.pairs = match_pairs_payload()
                game.extra_right = ["Zellkern"]
                game.status = "ready"
                await session.commit()
                return
            if game.type == "escape_room":
                room_count = game.room_count or 3
                game.rooms = (
                    escape_team_rooms(game.team_size or 2, room_count)
                    if (game.escape_mode or "solo") == "team"
                    else escape_solo_rooms(room_count)
                )
                game.escape_exit = escape_exit_payload()
                game.status = "ready"
                await session.commit()
                return
            if game.stimulus and not game.passages:
                game.passages = [stimulus_passage_payload()]
            types = game.question_types or ["single_choice"]
            for ordinal in range(1, game.question_count + 1):
                if ordinal in self.fail_ordinals:
                    continue
                question_type = types[(ordinal - 1) % len(types)]
                payload = payload_for(ordinal, question_type)
                if game.stimulus:
                    payload["passage_id"] = "p1"
                session.add(
                    GameQuestion(
                        game_id=game_id,
                        ordinal=ordinal,
                        payload=payload,
                    )
                )
            if len(self.fail_ordinals) == 0:
                game.status = "ready"
            elif len(self.fail_ordinals) < game.question_count:
                game.status = "partial"
            else:
                game.status = "failed"
            await session.commit()

    async def _fill_one(self, game_id: UUID, ordinal: int) -> None:
        async with self._factory() as session:
            game = await session.get(Game, game_id)
            if game is None:
                return
            if game.stimulus and not game.passages:
                game.passages = [stimulus_passage_payload()]
            types = game.question_types or ["single_choice"]
            question_type = types[(ordinal - 1) % len(types)]
            row = await session.get(GameQuestion, (game_id, ordinal))
            payload = payload_for(ordinal, question_type)
            if game.stimulus:
                payload["passage_id"] = "p1"
            if row is None:
                session.add(GameQuestion(game_id=game_id, ordinal=ordinal, payload=payload))
            else:
                row.payload = payload
            game.status = "ready"
            await session.commit()


@dataclass
class TestApp:
    client: TestClient
    factory: async_sessionmaker[AsyncSession]
    fake: FakeGenerator
    settings: Settings
    engine: Any = None
    extra: dict[str, Any] = field(default_factory=dict)

    def wait_status(self, game_id: UUID, expected: str = "ready", timeout: float = 3.0) -> dict:
        deadline = time.monotonic() + timeout
        body: dict = {}
        while time.monotonic() < deadline:
            response = self.client.get(f"/games/{game_id}/play")
            body = response.json()
            if body.get("status") == expected:
                return body
            time.sleep(0.02)
        raise AssertionError(f"Status blieb {body.get('status')}, erwartet {expected}")

    def create_game_row(
        self,
        *,
        status: str = "ready",
        expires_days: float = 7,
        count: int = 2,
        with_questions: bool = True,
        question_types: list[str] | None = None,
        difficulty: str = "medium",
        time_limit_seconds: int = 20,
        stimulus: bool = False,
        passages: list[dict[str, Any]] | None = None,
        feedback: str = "immediate",
        game_type: str = "quiz_race",
        pairs: list[dict[str, Any]] | None = None,
        extra_right: list[str] | None = None,
        closed: bool = False,
        escape_mode: str = "team",
        team_size: int = 2,
        room_count: int = 3,
        rooms: list[dict[str, Any]] | None = None,
    ) -> tuple[UUID, str]:
        from datetime import datetime, timedelta

        game_id = uuid4()
        token = f"token-{game_id}"
        now = datetime.now(UTC)
        types = question_types or ["single_choice"]
        if game_type == "escape_room":
            if rooms is None:
                rooms = (
                    escape_team_rooms(team_size, room_count)
                    if escape_mode == "team"
                    else escape_solo_rooms(room_count)
                )
            count = (
                len(rooms) * team_size
                if escape_mode == "team"
                else sum(len(room.get("questions") or []) for room in rooms)
            )

        async def insert() -> None:
            async with self.factory() as session:
                session.add(
                    Game(
                        id=game_id,
                        result_token=token,
                        status=status,
                        type=game_type,
                        title="Photosynthese",
                        topic="Photosynthese",
                        grade_level="Klasse 7",
                        content_language="de",
                        ui_language="de",
                        question_count=count,
                        difficulty=difficulty,
                        time_limit_seconds=time_limit_seconds,
                        stimulus=stimulus,
                        feedback=feedback,
                        passages=(
                            passages
                            if passages is not None
                            else [stimulus_passage_payload()] if stimulus else None
                        ),
                        pairs=(
                            pairs
                            if pairs is not None
                            else match_pairs_payload()
                            if game_type == "match_pairs"
                            else None
                        ),
                        extra_right=(
                            extra_right
                            if extra_right is not None
                            else ["Zellkern"]
                            if game_type == "match_pairs"
                            else None
                        ),
                        question_types=types if game_type == "quiz_race" else None,
                        escape_mode=escape_mode if game_type == "escape_room" else None,
                        team_size=(
                            team_size
                            if game_type == "escape_room" and escape_mode == "team"
                            else None
                        ),
                        room_count=(
                            len(rooms)
                            if game_type == "escape_room" and rooms is not None
                            else (room_count if game_type == "escape_room" else None)
                        ),
                        rooms=rooms if game_type == "escape_room" else None,
                        escape_exit=(
                            escape_exit_payload()
                            if game_type == "escape_room"
                            else None
                        ),
                        closed_at=now if closed else None,
                        created_at=now,
                        expires_at=now + timedelta(days=expires_days),
                    )
                )
                if with_questions and game_type == "quiz_race":
                    for ordinal in range(1, count + 1):
                        question_type = types[(ordinal - 1) % len(types)]
                        payload = payload_for(ordinal, question_type)
                        if stimulus:
                            payload["passage_id"] = "p1"
                        session.add(
                            GameQuestion(
                                game_id=game_id,
                                ordinal=ordinal,
                                payload=payload,
                            )
                        )
                await session.commit()

        asyncio.run(insert())
        return game_id, token


@pytest.fixture()
def test_app(tmp_path) -> Iterator[TestApp]:
    db_url = f"sqlite+aiosqlite:///{tmp_path}/test.db"
    engine = create_async_engine(db_url)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def setup() -> None:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    asyncio.run(setup())

    settings = Settings(
        database_url=db_url,
        fireworks_api_key="test-key",
        cors_origins="http://localhost:3000",
        rate_limit_games_per_hour=1000,
        rate_limit_regenerate_per_hour=1000,
        rate_limit_answers_per_hour=10_000,
        budget_games_per_day=10_000,
    )
    fake = FakeGenerator(factory)

    async def override_session() -> Iterator[AsyncSession]:
        async with factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_session_factory_dep] = lambda: factory
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_generator] = lambda: fake

    with TestClient(app) as client:
        yield TestApp(
            client=client, factory=factory, fake=fake, settings=settings, engine=engine
        )

    app.dependency_overrides.clear()
    asyncio.run(engine.dispose())
