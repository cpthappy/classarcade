"""Escape Room: Schema, Teams, Zustand, Türcode und Gruppenmodus."""

from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from schemas.game import EscapeRoomGame
from tests.conftest import escape_exit_payload, escape_solo_rooms, escape_team_rooms


def _team_game_dict(team_size: int = 2, game_id: str | None = None) -> dict:
    return {
        "schema_version": 2,
        "game_id": game_id or str(uuid4()),
        "type": "escape_room",
        "mode": "team",
        "team_size": team_size,
        "title": "Die drei Kammern",
        "content_language": "de",
        "ui_language": "de",
        "grade_level": "Klasse 7",
        "rooms": escape_team_rooms(team_size),
        "exit": escape_exit_payload(),
    }


def _solo_game_dict() -> dict:
    return {
        "schema_version": 2,
        "game_id": str(uuid4()),
        "type": "escape_room",
        "mode": "solo",
        "title": "Die drei Kammern",
        "content_language": "de",
        "ui_language": "de",
        "grade_level": "Klasse 7",
        "rooms": escape_solo_rooms(),
        "exit": escape_exit_payload(),
    }


def _answer(client, game_id, player_id, item, given, name="Anna"):
    return client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(player_id),
            "player_name": name,
            "item_ref": item,
            "given": given,
        },
    )


def _create_team(client, game_id, name="Anna"):
    player_id = uuid4()
    response = client.post(
        f"/games/{game_id}/teams",
        json={"player_id": str(player_id), "player_name": name},
    )
    assert response.status_code == 201, response.text
    return player_id, response.json()


def _join_team(client, game_id, code, name="Ben"):
    player_id = uuid4()
    response = client.post(
        f"/games/{game_id}/teams/join",
        json={"player_id": str(player_id), "player_name": name, "code": code},
    )
    assert response.status_code == 200, response.text
    return player_id, response.json()


# -- Schema ------------------------------------------------------------------


def test_team_schema_baut_und_public_zeigt_nur_eigenen_sitz() -> None:
    game = EscapeRoomGame.model_validate(_team_game_dict(2))
    public = game.to_public("A")

    room = public.rooms[0]
    assert [entry.seat for entry in room.seats] == ["A", "B"]
    assert room.seats[0].question is not None
    assert room.seats[1].question is None
    dumped = public.model_dump_json()
    assert "correct_index" not in dumped
    assert "Ziffer 1 ist 4" not in dumped
    assert "code" not in room.door.model_dump()
    assert "clue" not in room.seats[0].model_dump()
    assert "clue" not in room.seats[1].model_dump()

    lobby = game.to_public(None)
    assert all(entry.question is None for entry in lobby.rooms[0].seats)


def test_team_schema_prueft_code_und_sitze() -> None:
    data = _team_game_dict(2)
    data["rooms"][0]["door"]["code"] = "99"
    with pytest.raises(ValidationError, match="Verkettung"):
        EscapeRoomGame.model_validate(data)

    data = _team_game_dict(2)
    data["rooms"][0]["seats"] = list(reversed(data["rooms"][0]["seats"]))
    with pytest.raises(ValidationError, match="Sitze"):
        EscapeRoomGame.model_validate(data)

    data = _team_game_dict(2)
    data["team_size"] = 4
    with pytest.raises(ValidationError):
        EscapeRoomGame.model_validate(data)

    data = _team_game_dict(2)
    data["rooms"][1]["seats"][0]["question"]["prompt"] = data["rooms"][0]["seats"][0][
        "question"
    ]["prompt"]
    with pytest.raises(ValidationError, match="denselben Text"):
        EscapeRoomGame.model_validate(data)


def test_solo_schema_baut_und_public_ohne_loesungen() -> None:
    game = EscapeRoomGame.model_validate(_solo_game_dict())
    public = game.to_public()
    assert len(public.rooms[0].questions) == 2
    assert public.rooms[0].seats == []
    dumped = public.model_dump_json()
    assert "correct_index" not in dumped
    assert "Erklärung Raum" not in dumped

    data = _solo_game_dict()
    data["rooms"][0]["door"]["code"] = "47"
    with pytest.raises(ValidationError, match="door.code"):
        EscapeRoomGame.model_validate(data)


# -- Teams und Zustand --------------------------------------------------------


def test_team_anlegen_beitreten_und_zustand(test_app) -> None:
    game_id, _ = test_app.create_game_row(game_type="escape_room")

    anna, created = _create_team(test_app.client, game_id)
    assert created["seat"] == "A"
    assert created["team_size"] == 2
    assert len(created["code"]) == 6
    assert created["state"]["game"]["rooms"][0]["seats"][1]["question"] is None

    # Anlegen ist idempotent.
    again = test_app.client.post(
        f"/games/{game_id}/teams",
        json={"player_id": str(anna), "player_name": "Anna"},
    )
    assert again.status_code == 201
    assert again.json()["team_id"] == created["team_id"]

    ben, joined = _join_team(test_app.client, game_id, created["code"].lower())
    assert joined["seat"] == "B"
    assert joined["team_id"] == created["team_id"]
    assert joined["state"]["members"][0]["player_name"] == "Anna"
    assert joined["state"]["members"][1]["player_name"] == "Ben"
    assert joined["state"]["game"]["rooms"][0]["seats"][0]["question"] is None
    assert joined["state"]["game"]["rooms"][0]["seats"][1]["question"]["prompt"].startswith(
        "Raum 1 Sitz B"
    )

    third = test_app.client.post(
        f"/games/{game_id}/teams/join",
        json={"player_id": str(uuid4()), "player_name": "Cleo", "code": created["code"]},
    )
    assert third.status_code == 409
    assert third.json()["error"]["code"] == "team_full"

    wrong = test_app.client.post(
        f"/games/{game_id}/teams/join",
        json={"player_id": str(uuid4()), "player_name": "Cleo", "code": "ZZZZZZ"},
    )
    assert wrong.status_code == 404
    assert wrong.json()["error"]["code"] == "team_not_found"


def test_state_vor_teambeitritt_und_fehlerfaelle(test_app) -> None:
    game_id, _ = test_app.create_game_row(game_type="escape_room")
    player_id = uuid4()
    response = test_app.client.get(
        f"/games/{game_id}/state", params={"player_id": str(player_id)}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "team"
    assert body["seat"] is None
    assert body["team_id"] is None
    assert all(
        entry["question"] is None
        for room in body["game"]["rooms"]
        for entry in room["seats"]
    )

    quiz_id, _ = test_app.create_game_row(count=1)
    unsupported = test_app.client.get(
        f"/games/{quiz_id}/state", params={"player_id": str(player_id)}
    )
    assert unsupported.status_code == 400
    assert unsupported.json()["error"]["code"] == "state_not_supported"

    missing = test_app.client.get(
        f"/games/{uuid4()}/state", params={"player_id": str(player_id)}
    )
    assert missing.status_code == 404

    expired_id, _ = test_app.create_game_row(
        game_type="escape_room", expires_days=-1
    )
    expired = test_app.client.get(
        f"/games/{expired_id}/state", params={"player_id": str(player_id)}
    )
    assert expired.status_code == 410
    assert expired.json()["error"]["code"] == "game_expired"


def test_solo_spiel_hat_keinen_gruppenmodus(test_app) -> None:
    game_id, _ = test_app.create_game_row(
        game_type="escape_room", escape_mode="solo"
    )
    response = test_app.client.post(
        f"/games/{game_id}/teams",
        json={"player_id": str(uuid4()), "player_name": "Anna"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "mode_not_supported"


# -- Fragen, Fragmente und Tür ------------------------------------------------


def test_fragen_fragmente_und_tuer_im_gruppenmodus(test_app) -> None:
    client = test_app.client
    game_id, _ = test_app.create_game_row(game_type="escape_room")
    anna, created = _create_team(client, game_id)
    ben, joined = _join_team(client, game_id, created["code"])

    # Ohne Team keine Antwort.
    stranger = _answer(client, game_id, uuid4(), "r1_A", {"index": 2})
    assert stranger.status_code == 409
    assert stranger.json()["error"]["code"] == "team_required"

    # Fremde Frage ist unsichtbar.
    foreign = _answer(client, game_id, anna, "r1_B", {"index": 2})
    assert foreign.status_code == 404

    # Falsche Antwort zählt als Fehlversuch und darf wiederholt werden.
    wrong = _answer(client, game_id, anna, "r1_A", {"index": 0})
    assert wrong.status_code == 200
    assert wrong.json()["correct"] is False
    assert wrong.json()["clue"] is None
    assert wrong.json()["state"]["attempts"]["r1_A"] == 1

    # Tür bleibt zu, solange nicht alle Sitze gelöst sind.
    locked = _answer(client, game_id, anna, "r1_door", {"code": "47"})
    assert locked.status_code == 409
    assert locked.json()["error"]["code"] == "room_locked"

    right = _answer(client, game_id, anna, "r1_A", {"index": 2})
    assert right.status_code == 200
    body = right.json()
    assert body["correct"] is True
    assert body["points"] == 1
    assert body["clue"] == {"value": "4", "text": "Ziffer 1 ist 4."}
    assert body["room_ready"] is False
    assert body["door_opened"] is False

    # Gleiche Antwort erneut ist idempotent, andere Antwort nach richtig ist 409.
    repeat = _answer(client, game_id, anna, "r1_A", {"index": 2})
    assert repeat.status_code == 200
    assert repeat.json()["clue"] == {"value": "4", "text": "Ziffer 1 ist 4."}
    changed = _answer(client, game_id, anna, "r1_A", {"index": 1})
    assert changed.status_code == 409

    solved_b = _answer(client, game_id, ben, "r1_B", {"index": 2})
    assert solved_b.status_code == 200
    assert solved_b.json()["clue"]["value"] == "7"
    assert solved_b.json()["room_ready"] is True

    # Falscher Code zählt hoch und öffnet nicht.
    wrong_code = _answer(client, game_id, anna, "r1_door", {"code": "00"})
    assert wrong_code.status_code == 200
    assert wrong_code.json()["correct"] is False
    assert wrong_code.json()["door_opened"] is False
    assert wrong_code.json()["state"]["door_attempts"] == 1
    assert wrong_code.json()["state"]["current_room"] == "r1"

    opened = _answer(client, game_id, anna, "r1_door", {"code": "47"})
    assert opened.status_code == 200
    door = opened.json()
    assert door["correct"] is True
    assert door["points"] == 2
    assert door["door_opened"] is True
    assert door["item_gained"] == "i1"
    assert door["total_score"] == 3  # 1 Frage + 2 Teambonus
    assert door["state"]["current_room"] == "r2"
    assert door["state"]["unlocked_rooms"] == ["r1", "r2"]
    assert door["state"]["inventory"] == ["i1"]
    assert door["finished"] is False

    # Auch Ben bekommt den Teambonus.
    ben_state = client.get(
        f"/games/{game_id}/state", params={"player_id": str(ben)}
    ).json()
    assert ben_state["current_room"] == "r2"
    assert ben_state["members"][0]["solved_count"] == 1
    assert ben_state["members"][1]["solved_count"] == 1
    assert ben_state["own_clue"] is None

    # Nach dem Neuladen bleibt das eigene Fragment von Raum 1 sichtbar.
    anna_state = client.get(
        f"/games/{game_id}/state", params={"player_id": str(anna)}
    ).json()
    assert anna_state["own_clue"] is None  # Raum 2 ist noch nicht gelöst
    solved_r2 = _answer(client, game_id, anna, "r2_A", {"index": 2})
    assert solved_r2.status_code == 200
    anna_state = client.get(
        f"/games/{game_id}/state", params={"player_id": str(anna)}
    ).json()
    assert anna_state["own_clue"]["value"] == "1"

    # Raum 2 ist jetzt offen, Raum 3 noch gesperrt.
    room3 = _answer(client, game_id, anna, "r3_A", {"index": 2})
    assert room3.status_code == 409
    assert room3.json()["error"]["code"] == "room_locked"

    # Tür nochmal mit dem alten Code ist gesperrt, weil Raum 2 aktiv ist.
    stale = _answer(client, game_id, anna, "r1_door", {"code": "47"})
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "room_locked"


def test_letzte_tuer_beendet_das_spiel(test_app) -> None:
    client = test_app.client
    game_id, _ = test_app.create_game_row(game_type="escape_room")
    anna, created = _create_team(client, game_id)
    ben, _ = _join_team(client, game_id, created["code"])

    codes = {"r1": "47", "r2": "19", "r3": "25"}
    for room, code in codes.items():
        for player_id, seat in ((anna, "A"), (ben, "B")):
            response = _answer(client, game_id, player_id, f"{room}_{seat}", {"index": 2})
            assert response.status_code == 200
        opened = _answer(client, game_id, ben, f"{room}_door", {"code": code})
        assert opened.status_code == 200
        assert opened.json()["door_opened"] is True

    final = opened.json()
    assert final["finished"] is True
    assert final["state"]["current_room"] == "exit"
    assert final["state"]["inventory"] == ["i1", "i2", "i3"]

    after = _answer(client, game_id, anna, "r3_A", {"index": 2})
    assert after.status_code == 409
    assert after.json()["error"]["code"] == "game_finished"


def test_sitz_freigeben(test_app) -> None:
    client = test_app.client
    game_id, _ = test_app.create_game_row(game_type="escape_room")
    anna, created = _create_team(client, game_id)
    ben, _ = _join_team(client, game_id, created["code"])

    own = client.post(
        f"/games/{game_id}/teams/release-seat",
        json={"player_id": str(anna), "seat": "A"},
    )
    assert own.status_code == 409
    assert own.json()["error"]["code"] == "own_seat"

    released = client.post(
        f"/games/{game_id}/teams/release-seat",
        json={"player_id": str(anna), "seat": "B"},
    )
    assert released.status_code == 200
    assert released.json()["released_seats"] == ["B"]

    # Anna sieht jetzt auch Bens Frage und kann sie lösen.
    state = client.get(
        f"/games/{game_id}/state", params={"player_id": str(anna)}
    ).json()
    assert state["game"]["rooms"][0]["seats"][1]["question"]["prompt"].startswith(
        "Raum 1 Sitz B"
    )

    solved_a = _answer(client, game_id, anna, "r1_A", {"index": 2})
    assert solved_a.json()["clue"]["value"] == "4"
    solved_b = _answer(client, game_id, anna, "r1_B", {"index": 2})
    assert solved_b.status_code == 200
    assert solved_b.json()["clue"]["value"] == "7"
    assert solved_b.json()["room_ready"] is True

    # Ben sieht A's Frage nicht und bekommt sie auch per Antwort nicht.
    ben_foreign = _answer(client, game_id, ben, "r1_A", {"index": 2})
    assert ben_foreign.status_code == 404
    assert ben_foreign.json()["error"]["code"] == "question_not_found"

    opened = _answer(client, game_id, anna, "r1_door", {"code": "47"})
    assert opened.json()["door_opened"] is True


def test_escape_room_generierung_ueber_api(test_app) -> None:
    client = test_app.client
    created = client.post(
        "/games",
        json={
            "type": "escape_room",
            "mode": "team",
            "team_size": 2,
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "content_language": "de",
            "ui_language": "de",
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["type"] == "escape_room"
    assert body["expected_question_count"] == 6
    game_id = body["game_id"]

    snapshot = test_app.wait_status(game_id)
    game = snapshot["game"]
    assert game["type"] == "escape_room"
    assert game["mode"] == "team"
    assert game["team_size"] == 2
    assert "correct_index" not in str(game)
    assert "Ziffer" not in str(game)
    assert all(
        entry["question"] is None
        for room in game["rooms"]
        for entry in room["seats"]
    )

    # Solo braucht 6, 9 oder 12 Fragen.
    bad = client.post(
        "/games",
        json={
            "type": "escape_room",
            "mode": "solo",
            "question_count": 5,
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "content_language": "de",
            "ui_language": "de",
        },
    )
    assert bad.status_code == 422

    no_size = client.post(
        "/games",
        json={
            "type": "escape_room",
            "mode": "team",
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "content_language": "de",
            "ui_language": "de",
        },
    )
    assert no_size.status_code == 422


def test_generierung_setzt_tiercode_aus_fragmenten() -> None:
    from schemas.game import GeneratedEscapeRoomGame, assemble_escape_room_game

    def room(ordinal: int) -> dict:
        return {
            "id": f"r{ordinal}",
            "ordinal": ordinal,
            "name": f"Kammer {ordinal}",
            "intro": f"Du betrittst Kammer {ordinal} und siehst eine Pflanze.",
            "seats": [
                {
                    "seat": seat,
                    "question": {
                        "type": "single_choice",
                        "prompt": f"Frage {ordinal} {seat}: Welcher Teil fängt Licht ein?",
                        "options": ["Wurzel", "Stängel", "Blatt", "Blüte"],
                        "correct_index": 2,
                        "explanation": f"Erklärung {ordinal} {seat}.",
                    },
                    "clue": {"value": value, "text": f"Ziffer für {seat} ist {value}."},
                }
                for seat, value in (("A", str(ordinal)), ("B", str(ordinal + 3)))
            ],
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

    generated = GeneratedEscapeRoomGame.model_validate(
        {
            "rooms": [room(ordinal) for ordinal in (1, 2, 3)],
            "exit": escape_exit_payload(),
        }
    )
    game = assemble_escape_room_game(
        uuid4(),
        title="Die drei Kammern",
        content_language="de",
        ui_language="de",
        grade_level="Klasse 7",
        mode="team",
        team_size=2,
        generated=generated,
    )
    assert game.rooms[0].door.code == "14"
    assert [entry.question.ordinal for entry in game.rooms[0].seats] == [1, 2]


def test_auswertung_und_rangliste_fuer_den_gruppenmodus(test_app) -> None:
    client = test_app.client
    game_id, token = test_app.create_game_row(game_type="escape_room")
    anna, created = _create_team(client, game_id, "Anna")
    ben, _ = _join_team(client, game_id, created["code"], "Ben")

    _answer(client, game_id, anna, "r1_A", {"index": 0})  # falsch, dann richtig
    _answer(client, game_id, anna, "r1_A", {"index": 2})
    _answer(client, game_id, ben, "r1_B", {"index": 2}, name="Ben")
    _answer(client, game_id, anna, "r1_door", {"code": "00"})
    opened = _answer(client, game_id, anna, "r1_door", {"code": "47"})
    assert opened.json()["door_opened"] is True

    # Rangliste erst, wenn das Team fertig ist.
    early = client.get(
        f"/games/{game_id}/leaderboard", params={"player_id": str(anna)}
    )
    assert early.status_code == 409

    response = client.get(f"/results/{token}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["game"]["type"] == "escape_room"
    assert body["game"]["mode"] == "team"
    assert body["game"]["team_size"] == 2
    assert body["questions"] == []

    assert len(body["escape_teams"]) == 1
    team = body["escape_teams"][0]
    assert team["code"] == created["code"]
    assert team["current_room"] == "r2"
    assert team["inventory"] == ["i1"]
    assert team["door_attempts"] == 1
    assert team["finished"] is False
    members = {member["seat"]: member for member in team["members"]}
    assert members["A"]["player_name"] == "Anna"
    assert members["A"]["solved"] == 1
    assert members["A"]["score"] == 3
    assert members["B"]["score"] == 3

    rooms = body["escape_rooms"]
    assert [room["id"] for room in rooms] == ["r1", "r2", "r3"]
    first = rooms[0]
    assert first["door_code"] == "47"
    assert first["item_name"] == "Gegenstand 1"
    entries = {entry["seat"]: entry for entry in first["questions"]}
    assert entries["A"]["clue_value"] == "4"
    assert entries["A"]["clue_text"] == "Ziffer 1 ist 4."
    # Der Fehlversuch überschreibt dieselbe Zeile und zählt als Versuch.
    assert entries["A"]["question"]["answered"] == 1
    assert entries["A"]["question"]["correct"] == 1
    assert entries["B"]["question"]["correct"] == 1
    assert entries["B"]["question"]["prompt"].startswith("Raum 1 Sitz B")

    players = {player["player_name"]: player for player in body["players"]}
    assert players["Anna"]["score"] == 3
    assert players["Anna"]["seat"] == "A"
    assert players["Anna"]["team_code"] == created["code"]
    assert players["Anna"]["current_room"] == "r2"
    assert players["Anna"]["inventory"] == ["i1"]
    anna_answer = next(
        entry for entry in players["Anna"]["answers"] if entry["ordinal"] == 11
    )
    assert anna_answer["attempts"] == 2
    assert anna_answer["correct"] is True

    csv_response = client.get(f"/results/{token}.csv")
    assert csv_response.status_code == 200
    csv_text = csv_response.content.decode("utf-8-sig")
    assert "Raum 1 Sitz A" in csv_text
    assert "Raum 1 Sitz B" in csv_text
    assert "Blatt" in csv_text

    # Team fertig spielen, dann öffnet die Rangliste mit dem Teambonus.
    codes = {"r2": "19", "r3": "25"}
    for room, code in codes.items():
        for player_id, seat, name in ((anna, "A", "Anna"), (ben, "B", "Ben")):
            _answer(
                client, game_id, player_id, f"{room}_{seat}", {"index": 2}, name=name
            )
        _answer(client, game_id, anna, f"{room}_door", {"code": code})
    board = client.get(
        f"/games/{game_id}/leaderboard", params={"player_id": str(anna)}
    )
    assert board.status_code == 200
    scores = {entry["player_name"]: entry["score"] for entry in board.json()["players"]}
    assert scores == {"Anna": 9, "Ben": 9}


def test_solo_escape_room_oeffnet_tueren_automatisch(test_app) -> None:
    client = test_app.client
    game_id, _ = test_app.create_game_row(
        game_type="escape_room", escape_mode="solo"
    )
    player_id = uuid4()

    state = client.get(
        f"/games/{game_id}/state", params={"player_id": str(player_id)}
    ).json()
    assert state["mode"] == "solo"
    assert state["seat"] is None
    assert len(state["game"]["rooms"][0]["questions"]) == 2
    assert "correct_index" not in state["game"]["rooms"][0]["questions"][0]

    first = _answer(client, game_id, player_id, "r1_q1", {"index": 2})
    assert first.json()["door_opened"] is False
    assert first.json()["clue"] is None

    second = _answer(client, game_id, player_id, "r1_q2", {"index": 2})
    body = second.json()
    assert body["door_opened"] is True
    assert body["item_gained"] == "i1"
    assert body["state"]["current_room"] == "r2"
    assert body["state"]["inventory"] == ["i1"]

    # Raum 2 ist offen, Raum 3 gesperrt, eine Türantwort gibt es nicht.
    assert _answer(client, game_id, player_id, "r2_q1", {"index": 2}).status_code == 200
    locked = _answer(client, game_id, player_id, "r3_q1", {"index": 2})
    assert locked.status_code == 409
    assert locked.json()["error"]["code"] == "room_locked"
    no_door = _answer(client, game_id, player_id, "r2_door", {"code": "19"})
    assert no_door.status_code == 404
