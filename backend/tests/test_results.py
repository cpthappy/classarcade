"""Auswertung: Aggregation, Sortierung, Token und Verfall."""

from __future__ import annotations

import asyncio
from uuid import uuid4

from app.models import GameQuestion


def _answer(client, game_id, player_id, name, item, index):
    return client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(player_id),
            "player_name": name,
            "item_ref": item,
            "given": {"index": index},
        },
    )


def test_auswertung_aggregiert_pro_person_und_frage(test_app) -> None:
    game_id, token = test_app.create_game_row(count=2)
    anna, ben = uuid4(), uuid4()

    _answer(test_app.client, game_id, anna, "Anna", "q1", 2)
    _answer(test_app.client, game_id, anna, "Anna", "q2", 2)
    _answer(test_app.client, game_id, ben, "Ben", "q1", 0)

    response = test_app.client.get(f"/results/{token}")

    assert response.status_code == 200
    body = response.json()
    assert body["game"]["status"] == "ready"
    assert [p["player_name"] for p in body["players"]] == ["Anna", "Ben"]
    assert body["players"][0]["score"] == 2
    assert body["players"][1]["score"] == 0
    assert body["questions"][0]["answered"] == 2
    assert body["questions"][0]["correct"] == 1
    assert body["questions"][0]["correct_rate"] == 0.5
    assert "correct_index" in body["questions"][0]
    assert body["questions"][0]["format"] == "markdown"


def test_format_plain_wird_in_die_auswertung_uebernommen(test_app) -> None:
    game_id, token = test_app.create_game_row(count=1)

    async def mark_plain() -> None:
        async with test_app.factory() as session:
            row = await session.get(GameQuestion, (game_id, 1))
            assert row is not None
            row.payload = {**row.payload, "format": "plain"}
            await session.commit()

    asyncio.run(mark_plain())

    body = test_app.client.get(f"/results/{token}").json()

    assert body["questions"][0]["format"] == "plain"


def test_auswertung_zeigt_verteilung_und_einzelantworten(test_app) -> None:
    game_id, token = test_app.create_game_row(count=2)
    anna, ben, cem = uuid4(), uuid4(), uuid4()

    _answer(test_app.client, game_id, anna, "Anna", "q1", 2)
    _answer(test_app.client, game_id, ben, "Ben", "q1", 0)
    _answer(test_app.client, game_id, cem, "Cem", "q1", 2)

    body = test_app.client.get(f"/results/{token}").json()
    question = body["questions"][0]

    assert len(question["options"]) >= 3
    assert len(question["given_counts"]) == len(question["options"])
    assert sum(question["given_counts"]) == question["answered"] == 3
    assert question["given_counts"][0] == 1
    assert question["given_counts"][2] == 2

    anna_row = next(p for p in body["players"] if p["player_name"] == "Anna")
    # Nur die beantwortete Frage, in Reihenfolge der Ordinalzahl.
    assert [entry["ordinal"] for entry in anna_row["answers"]] == [1]
    assert anna_row["answers"][0]["given_index"] == 2


def test_unbeantwortete_frage_hat_keine_quote(test_app) -> None:
    game_id, token = test_app.create_game_row(count=2)

    body = test_app.client.get(f"/results/{token}").json()

    assert body["questions"][0]["correct_rate"] is None
    assert body["skills"][0]["correct_rate"] is None
    assert body["players"] == []


def test_unbekannter_token_ist_404(test_app) -> None:
    response = test_app.client.get("/results/gibt-es-nicht")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "game_not_found"


def test_abgelaufene_auswertung_ist_410(test_app) -> None:
    _, token = test_app.create_game_row(expires_days=-1)

    response = test_app.client.get(f"/results/{token}")

    assert response.status_code == 410
    assert response.json()["error"]["code"] == "game_expired"


def test_auswertung_mit_multi_select(test_app) -> None:
    from uuid import uuid4

    game_id, token = test_app.create_game_row(count=1, question_types=["multi_select"])
    anna, ben = uuid4(), uuid4()
    test_app.client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(anna),
            "player_name": "Anna",
            "item_ref": "q1",
            "given": {"indices": [0, 1, 3]},
        },
    )
    test_app.client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(ben),
            "player_name": "Ben",
            "item_ref": "q1",
            "given": {"indices": [0, 2]},
        },
    )

    response = test_app.client.get(f"/results/{token}")

    assert response.status_code == 200
    body = response.json()
    question = body["questions"][0]
    assert question["type"] == "multi_select"
    assert question["correct_index"] is None
    assert question["correct_indices"] == [0, 1, 3]
    assert question["answered"] == 2
    assert question["correct"] == 1
    assert question["given_counts"] == [2, 1, 1, 1]
    anna_entry = next(p for p in body["players"] if p["player_name"] == "Anna")
    assert anna_entry["answers"][0]["given_index"] is None
    assert anna_entry["answers"][0]["given_indices"] == [0, 1, 3]
    ben_entry = next(p for p in body["players"] if p["player_name"] == "Ben")
    assert ben_entry["score"] == 0


def test_auswertung_zeigt_zeitlimit(test_app) -> None:
    game_id, token = test_app.create_game_row(time_limit_seconds=60)

    body = test_app.client.get(f"/results/{token}").json()

    assert body["game"]["time_limit_seconds"] == 60


def test_auswertung_aggregiert_nach_skill(test_app) -> None:
    import asyncio

    from sqlalchemy import select

    from app.models import GameQuestion

    game_id, token = test_app.create_game_row(count=2)

    async def set_skills() -> None:
        async with test_app.factory() as session:
            rows = (
                await session.execute(
                    select(GameQuestion)
                    .where(GameQuestion.game_id == game_id)
                    .order_by(GameQuestion.ordinal)
                )
            ).scalars().all()
            rows[0].payload = {**rows[0].payload, "skill": "recall"}
            rows[1].payload = {**rows[1].payload, "skill": "apply"}
            await session.commit()

    asyncio.run(set_skills())
    player_id = uuid4()
    for item in ["q1", "q2"]:
        test_app.client.post(
            "/answers",
            json={
                "game_id": str(game_id),
                "player_id": str(player_id),
                "player_name": "Anna",
                "item_ref": item,
                "given": {"index": 2},
            },
        )

    body = test_app.client.get(f"/results/{token}").json()

    assert [q["skill"] for q in body["questions"]] == ["recall", "apply"]
    assert [s["skill"] for s in body["skills"]] == ["recall", "apply"]
    assert body["skills"][0]["correct_rate"] == 1.0
    assert body["skills"][0]["questions"] == 1


def _csv_rows(response) -> list[list[str]]:
    import csv
    import io

    text = response.content.decode("utf-8-sig")
    return list(csv.reader(io.StringIO(text), delimiter=";"))


def test_csv_export_pro_person_und_frage(test_app) -> None:
    game_id, token = test_app.create_game_row(count=2)
    anna, ben = uuid4(), uuid4()
    _answer(test_app.client, game_id, anna, "Anna", "q1", 2)
    _answer(test_app.client, game_id, anna, "Anna", "q2", 0)
    _answer(test_app.client, game_id, ben, "Ben", "q1", 0)

    response = test_app.client.get(f"/results/{token}?format=csv")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "charset=utf-8" in response.headers["content-type"]
    assert response.content.startswith(b"\xef\xbb\xbf")
    assert "attachment" in response.headers["content-disposition"]
    assert f"ergebnisse-{game_id}.csv" in response.headers["content-disposition"]

    rows = _csv_rows(response)
    assert rows[0] == [
        "Spieler",
        "Frage",
        "Kompetenz",
        "Aufgabe",
        "Antwort",
        "Lösung",
        "Richtig",
        "Punkte",
    ]
    # Anna zuerst (mehr Punkte), je Person alle Fragen aufsteigend.
    assert len(rows) == 1 + 2 * 2
    anna_q1, anna_q2, ben_q1, ben_q2 = rows[1:]
    assert anna_q1[0] == "Anna"
    assert anna_q1[1] == "1"
    assert anna_q1[2] == "understand"
    assert anna_q1[3].startswith("Frage 1:")
    assert anna_q1[4] == "Blatt"
    assert anna_q1[5] == "Blatt"
    assert anna_q1[6:] == ["ja", "1"]
    assert anna_q2[1] == "2"
    assert anna_q2[4] == "Wurzel"
    assert anna_q2[6:] == ["nein", "0"]
    assert ben_q1[0] == "Ben"
    assert ben_q1[4] == "Wurzel"
    assert ben_q1[6:] == ["nein", "0"]
    # Nicht beantwortete Frage bleibt als Zeile stehen, ohne Antwort und Punkte.
    assert ben_q2[0] == "Ben"
    assert ben_q2[1] == "2"
    assert ben_q2[4] == ""
    assert ben_q2[5] == "Blatt"
    assert ben_q2[6:] == ["", ""]


def test_csv_als_endung_liefert_dasselbe(test_app) -> None:
    game_id, token = test_app.create_game_row(count=1)
    _answer(test_app.client, game_id, uuid4(), "Anna", "q1", 2)

    with_param = test_app.client.get(f"/results/{token}?format=csv")
    with_suffix = test_app.client.get(f"/results/{token}.csv")

    assert with_suffix.status_code == 200
    assert with_suffix.headers["content-type"] == with_param.headers["content-type"]
    assert with_suffix.content == with_param.content


def test_json_bleibt_default_und_format_json(test_app) -> None:
    _, token = test_app.create_game_row(count=1)

    default = test_app.client.get(f"/results/{token}")
    explicit = test_app.client.get(f"/results/{token}?format=json")

    assert default.status_code == 200
    assert default.headers["content-type"].startswith("application/json")
    assert explicit.status_code == 200
    assert explicit.json() == default.json()


def test_csv_schuetzt_sonderzeichen_im_namen(test_app) -> None:
    game_id, token = test_app.create_game_row(count=1)
    _answer(test_app.client, game_id, uuid4(), "Anna; die Erste", "q1", 2)

    rows = _csv_rows(test_app.client.get(f"/results/{token}?format=csv"))

    assert rows[1][0] == "Anna; die Erste"
    assert len(rows[1]) == len(rows[0])


def test_csv_alle_fragetypen_lesbar(test_app) -> None:
    types = ["multi_select", "ordering", "anagram", "true_false", "cloze"]
    game_id, token = test_app.create_game_row(count=5, question_types=types)
    player = uuid4()
    answers = [
        ("q1", {"indices": [0, 1, 3]}),
        ("q2", {"order": [2, 1, 0]}),
        ("q3", {"text": "photosynthese"}),
        ("q4", {"value": False}),
        ("q5", {"blanks": [1, 0]}),
    ]
    for item, given in answers:
        response = test_app.client.post(
            "/answers",
            json={
                "game_id": str(game_id),
                "player_id": str(player),
                "player_name": "Anna",
                "item_ref": item,
                "given": given,
            },
        )
        assert response.status_code == 200

    # Die Reihenfolge der Optionen hängt am Spiel (Seed game_id); der Erwartungswert
    # für die Antwort kommt deshalb aus der JSON Auswertung.
    body = test_app.client.get(f"/results/{token}").json()
    ordering = next(q for q in body["questions"] if q["ordinal"] == 2)
    given_order = next(
        entry["given_order"]
        for entry in body["players"][0]["answers"]
        if entry["ordinal"] == 2
    )
    ordering_given = " > ".join(ordering["options"][index] for index in given_order)

    rows = _csv_rows(test_app.client.get(f"/results/{token}?format=csv"))

    given_texts = [row[4] for row in rows[1:]]
    solutions = [row[5] for row in rows[1:]]
    verdicts = [row[6] for row in rows[1:]]
    assert given_texts == [
        "Wurzel, Blatt, Stängel",
        ordering_given,
        "photosynthese",
        "Falsch",
        "Sand | Wasser",
    ]
    assert solutions == [
        "Wurzel, Blatt, Stängel",
        "Licht > Wasser > Glucose",
        "Photosynthese",
        "Richtig",
        "Licht | Wasser",
    ]
    expected_verdicts = [
        "ja" if entry["correct"] else "nein" for entry in body["players"][0]["answers"]
    ]
    assert verdicts == expected_verdicts
    assert verdicts[0] == "ja"
    assert verdicts[2] == "ja"
    assert verdicts[3:] == ["nein", "nein"]


def test_csv_kurzantwort_zahl_und_hotspot_lesbar(test_app) -> None:
    types = ["short_answer", "numeric", "hotspot"]
    game_id, token = test_app.create_game_row(count=3, question_types=types)
    player = uuid4()
    answers = [
        ("q1", {"text": "Fotosynthese"}),
        ("q2", {"value": 42.2}),
        ("q3", {"x": 0.52, "y": 0.5}),
    ]
    for item, given in answers:
        response = test_app.client.post(
            "/answers",
            json={
                "game_id": str(game_id),
                "player_id": str(player),
                "player_name": "Anna",
                "item_ref": item,
                "given": given,
            },
        )
        assert response.status_code == 200

    rows = _csv_rows(test_app.client.get(f"/results/{token}?format=csv"))

    assert [row[4] for row in rows[1:]] == [
        "fotosynthese",
        "42.2",
        "x 0.52, y 0.5",
    ]
    assert [row[5] for row in rows[1:]] == [
        "Photosynthese | Fotosynthese",
        "42 ± 0.5",
        "x 0.5, y 0.5, Radius 0.1",
    ]
    assert [row[6] for row in rows[1:]] == ["ja", "ja", "ja"]


def test_csv_entschaerft_formeln(test_app) -> None:
    import asyncio

    from app.models import GameQuestion

    game_id, token = test_app.create_game_row(count=1, question_types=["anagram"])

    async def set_prompt() -> None:
        async with test_app.factory() as session:
            row = await session.get(GameQuestion, (game_id, 1))
            assert row is not None
            row.payload = {**row.payload, "prompt": "=1+1"}
            await session.commit()

    asyncio.run(set_prompt())
    response = test_app.client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(uuid4()),
            "player_name": "@SUM(A1:A2)",
            "item_ref": "q1",
            "given": {"text": "=1+1"},
        },
    )
    assert response.status_code == 200

    rows = _csv_rows(test_app.client.get(f"/results/{token}?format=csv"))

    assert rows[1][0] == "'@SUM(A1:A2)"
    assert rows[1][3] == "'=1+1"
    assert rows[1][4] == "'=1+1"
    # Lösung und Punkte bleiben unverändert, Punkte weiterhin eine Zahl.
    assert rows[1][5] == "Photosynthese"
    assert rows[1][7] == "0"


def test_csv_ungueltiges_format_ist_422(test_app) -> None:
    _, token = test_app.create_game_row(count=1)

    response = test_app.client.get(f"/results/{token}?format=xml")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_csv_unbekannter_token_ist_404(test_app) -> None:
    by_param = test_app.client.get("/results/gibt-es-nicht?format=csv")
    by_suffix = test_app.client.get("/results/gibt-es-nicht.csv")

    for response in (by_param, by_suffix):
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "game_not_found"


def test_csv_abgelaufene_auswertung_ist_410(test_app) -> None:
    _, token = test_app.create_game_row(expires_days=-1)

    by_param = test_app.client.get(f"/results/{token}?format=csv")
    by_suffix = test_app.client.get(f"/results/{token}.csv")

    for response in (by_param, by_suffix):
        assert response.status_code == 410
        assert response.json()["error"]["code"] == "game_expired"


def test_auswertung_ignoriert_kaputte_ordering_und_cloze_antworten(test_app) -> None:
    from app.models import Answer

    game_id, token = test_app.create_game_row(
        count=2, question_types=["ordering", "cloze"]
    )
    player_id = uuid4()

    async def insert() -> None:
        async with test_app.factory() as session:
            session.add_all(
                [
                    Answer(
                        game_id=game_id,
                        player_id=player_id,
                        player_name="Anna",
                        item_ref="q1",
                        given={"order": "kaputt"},
                        correct=False,
                        points=0,
                        attempts=1,
                    ),
                    Answer(
                        game_id=game_id,
                        player_id=player_id,
                        player_name="Anna",
                        item_ref="q2",
                        given={"blanks": "kaputt"},
                        correct=False,
                        points=0,
                        attempts=1,
                    ),
                ]
            )
            await session.commit()

    asyncio.run(insert())

    response = test_app.client.get(f"/results/{token}")

    assert response.status_code == 200
    body = response.json()
    ordering, cloze = body["questions"]
    assert ordering["given_counts"] == [0, 0, 0]
    assert cloze["blank_counts"] == [[0, 0], [0, 0]]
    answers = body["players"][0]["answers"]
    assert answers[0]["given_order"] is None
    assert answers[1]["given_blanks"] is None
