"""Escape Room: Schema, Teams, verteilte Hinweise, Zustand und Auswertung."""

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


TOKENS: dict[str, str] = {}


def _remember_token(body: dict) -> None:
    if not isinstance(body, dict):
        return
    state = body.get("state") if isinstance(body.get("state"), dict) else body
    token = state.get("state_token")
    player_id = state.get("player_id")
    if token and player_id:
        TOKENS[str(player_id)] = token


def _state_token(player_id) -> dict:
    token = TOKENS.get(str(player_id))
    return {"state_token": token} if token else {}


def _answer(client, game_id, player_id, item, given, name="Anna"):
    response = client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(player_id),
            "player_name": name,
            "item_ref": item,
            "given": given,
            **_state_token(player_id),
        },
    )
    if response.status_code == 200:
        _remember_token(response.json())
    return response


def _get_state(client, game_id, player_id, **params):
    response = client.get(
        f"/games/{game_id}/state",
        params={"player_id": str(player_id), **_state_token(player_id), **params},
    )
    if response.status_code == 200:
        _remember_token(response.json())
    return response


def _create_team(client, game_id, name="Anna"):
    player_id = uuid4()
    response = client.post(
        f"/games/{game_id}/teams",
        json={"player_id": str(player_id), "player_name": name},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    _remember_token(body)
    return player_id, body


def _join_team(client, game_id, code, name="Ben"):
    player_id = uuid4()
    response = client.post(
        f"/games/{game_id}/teams/join",
        json={"player_id": str(player_id), "player_name": name, "code": code},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    _remember_token(body)
    return player_id, body


# -- Schema ------------------------------------------------------------------


def test_team_schema_baut_und_public_zeigt_nur_eigene_hinweise() -> None:
    game = EscapeRoomGame.model_validate(
        _team_game_dict(2, "123e4567-e89b-12d3-a456-426614174000")
    )
    public = game.to_public("A")

    room = public.rooms[0]
    assert room.puzzle is not None
    assert [entry.seat for entry in room.puzzle.clues] == ["A"]
    assert "Himmelsrichtungen" in room.puzzle.clues[0].lines[0]
    dumped = public.model_dump_json()
    assert "47" not in dumped
    assert "Wochentage" not in dumped
    assert "Himmelsrichtungen und sieben" not in dumped
    assert "answer" not in room.puzzle.model_dump()

    lobby = game.to_public(None)
    assert lobby.rooms[0].puzzle is not None
    assert lobby.rooms[0].puzzle.clues == []

    # Freigegebene Sitze werden mitgezeigt.
    released = game.to_public("A", ["B"])
    assert [entry.seat for entry in released.rooms[0].puzzle.clues] == ["A", "B"]


def test_team_schema_prueft_hinweise_und_raeume() -> None:
    data = _team_game_dict(2)
    data["rooms"][0]["puzzle"]["clues"][0]["lines"] = [
        "Die erste Ziffer ist die Zahl der Himmelsrichtungen.",
        "Die Lösung ist 47.",
        "Die zweite Ziffer ist die Zahl der Wochentage.",
    ]
    with pytest.raises(ValidationError, match="verrät die Lösung"):
        EscapeRoomGame.model_validate(data)

    data = _team_game_dict(2)
    data["rooms"][0]["puzzle"]["prompt"] = "Findet die Zahl 47 für das Schloss."
    with pytest.raises(ValidationError, match="Prompt darf die Lösung nicht"):
        EscapeRoomGame.model_validate(data)

    data = _team_game_dict(2)
    data["rooms"][0]["puzzle"]["clues"] = list(
        reversed(data["rooms"][0]["puzzle"]["clues"])
    )
    with pytest.raises(ValidationError, match="Sitze"):
        EscapeRoomGame.model_validate(data)

    data = _team_game_dict(2)
    data["rooms"][1]["puzzle"]["clues"][0]["lines"] = [
        "Eine geheime Botschaft.",
        "Sie hat vier Buchstaben.",
        "Sie beginnt mit P.",
    ]
    with pytest.raises(ValidationError, match="verschlüsselte Botschaft"):
        EscapeRoomGame.model_validate(data)

    data = _team_game_dict(2)
    data["rooms"][0]["puzzle"]["cipher_shift"] = 3
    with pytest.raises(ValidationError, match="cipher_shift"):
        EscapeRoomGame.model_validate(data)

    data = _team_game_dict(2)
    data["team_size"] = 4
    with pytest.raises(ValidationError):
        EscapeRoomGame.model_validate(data)


def test_team_schema_erzwingt_drei_bis_sechs_hinweiszeilen() -> None:
    data = _team_game_dict(2)
    data["rooms"][0]["puzzle"]["clues"][0]["lines"] = [
        "Die erste Ziffer ist die Zahl der Himmelsrichtungen.",
        "Die erste Ziffer ist gerade.",
    ]
    with pytest.raises(ValidationError):
        EscapeRoomGame.model_validate(data)

    data = _team_game_dict(2)
    data["rooms"][0]["puzzle"]["clues"][0]["lines"] = [
        "Die erste Ziffer ist die Zahl der Himmelsrichtungen.",
        "Die erste Ziffer ist gerade.",
        "Sie ist kleiner als fünf.",
        "Sie ist keine Null.",
        "Sie kommt vor der drei.",
        "Sie ist die Hälfte von acht.",
        "Noch eine Zeile zu viel.",
    ]
    with pytest.raises(ValidationError):
        EscapeRoomGame.model_validate(data)

    data = _team_game_dict(2)
    data["rooms"][0]["puzzle"]["clues"][0]["lines"] = [
        "Die erste Ziffer ist die Zahl der Himmelsrichtungen.",
        "Die erste Ziffer ist gerade.",
        "Sie ist kleiner als fünf.",
        "Sie ist keine Null.",
        "Sie kommt vor der drei.",
        "Sie ist die Hälfte von acht.",
    ]
    game = EscapeRoomGame.model_validate(data)
    assert len(game.rooms[0].puzzle.clues[0].lines) == 6


def test_cipher_loesung_darf_mehrere_woerter_haben() -> None:
    from schemas.game import caesar_encode

    data = _team_game_dict(2)
    puzzle = data["rooms"][1]["puzzle"]
    puzzle["answer"] = "DAS LICHT"
    puzzle["cipher_shift"] = 3
    puzzle["clues"][0]["lines"] = [
        "Die Botschaft lautet: GDV OLFKW",
        "Die Botschaft hat zwei Wörter.",
        "Es ist kein Name.",
    ]
    puzzle["clues"][1]["lines"] = [
        "Verschiebe jeden Buchstaben um 3 Stellen zurück.",
        "Das Alphabet beginnt bei A.",
        "Leerzeichen bleiben stehen.",
    ]
    game = EscapeRoomGame.model_validate(data)
    assert game.rooms[1].puzzle.answer == "DAS LICHT"
    assert caesar_encode("DAS LICHT", 3) == "GDV OLFKW"

    # Doppelte Leerzeichen und zu lange Lösungen sind ungültig.
    data = _team_game_dict(2)
    data["rooms"][1]["puzzle"]["answer"] = "DAS  LICHT"
    with pytest.raises(ValidationError):
        EscapeRoomGame.model_validate(data)

    data = _team_game_dict(2)
    data["rooms"][1]["puzzle"]["answer"] = "DAS LICHT KOMMT AUS DEM BLATT"
    with pytest.raises(ValidationError):
        EscapeRoomGame.model_validate(data)

    # Umlaute sind in Chiffre Lösungen nicht erlaubt, die Verschiebung ist ASCII.
    data = _team_game_dict(2)
    data["rooms"][1]["puzzle"]["answer"] = "GRÜN"
    with pytest.raises(ValidationError):
        EscapeRoomGame.model_validate(data)

    # Eine code-Lösung enthält keine Leerzeichen.
    data = _team_game_dict(2)
    data["rooms"][0]["puzzle"]["answer"] = "4 7"
    with pytest.raises(ValidationError, match="code-Lösung"):
        EscapeRoomGame.model_validate(data)

    # Der Prompt darf bis 600 Zeichen lang sein.
    data = _team_game_dict(2)
    data["rooms"][0]["puzzle"]["prompt"] = "A" * 601
    with pytest.raises(ValidationError):
        EscapeRoomGame.model_validate(data)


def test_generierungs_prompt_vertieft_raetsel_nach_schwierigkeit() -> None:
    from app.services.generation import GameContext, build_escape_room_prompt

    def prompt(difficulty: str) -> str:
        return build_escape_room_prompt(
            GameContext(
                topic="Photosynthese",
                grade_level="Klasse 7",
                content_language="de",
                question_count=6,
                game_type="escape_room",
                escape_mode="team",
                team_size=2,
                difficulty=difficulty,
            )
        )

    easy = prompt("easy")
    hard = prompt("hard")
    assert "3 bis 6 Hinweiszeilen" in easy
    assert "3 Hinweiszeilen je Sitz" in easy
    assert "5 bis 6 Hinweiszeilen je Sitz" in hard
    assert "Logikgitter" in hard
    assert "bis zu 24 Zeichen" in easy
    assert "Mehrschritt Rätsel" in hard


def test_solo_schema_baut_und_public_ohne_loesungen() -> None:
    game = EscapeRoomGame.model_validate(_solo_game_dict())
    public = game.to_public()
    assert len(public.rooms[0].questions) == 2
    assert public.rooms[0].puzzle is None
    dumped = public.model_dump_json()
    assert "correct_index" not in dumped
    assert "Erklärung Raum" not in dumped

    data = _solo_game_dict()
    data["rooms"][0]["puzzle"] = escape_team_rooms(2)[0]["puzzle"]
    with pytest.raises(ValidationError, match="questions"):
        EscapeRoomGame.model_validate(data)


# -- Teams und Zustand --------------------------------------------------------


def test_team_anlegen_beitreten_und_zustand(test_app) -> None:
    game_id, _ = test_app.create_game_row(game_type="escape_room")

    anna, created = _create_team(test_app.client, game_id)
    assert created["seat"] == "A"
    assert created["team_size"] == 2
    assert len(created["code"]) == 6
    room = created["state"]["game"]["rooms"][0]
    assert [entry["seat"] for entry in room["puzzle"]["clues"]] == ["A"]
    assert "Himmelsrichtungen" in room["puzzle"]["clues"][0]["lines"][0]

    again = test_app.client.post(
        f"/games/{game_id}/teams",
        json={"player_id": str(anna), "player_name": "Anna", **_state_token(anna)},
    )
    assert again.status_code == 201
    assert again.json()["team_id"] == created["team_id"]

    # Ohne Token ist ein fremder Spielstand nicht lesbar und wird nicht umbenannt.
    foreign_state = test_app.client.get(
        f"/games/{game_id}/state", params={"player_id": str(anna)}
    )
    assert foreign_state.status_code == 403
    assert foreign_state.json()["error"]["code"] == "state_forbidden"
    assert _get_state(test_app.client, game_id, anna).json()["seat"] == "A"

    ben, joined = _join_team(test_app.client, game_id, created["code"].lower())
    assert joined["seat"] == "B"
    assert joined["team_id"] == created["team_id"]
    assert joined["state"]["members"][0]["player_name"] == "Anna"
    assert joined["state"]["members"][1]["player_name"] == "Ben"
    clues = joined["state"]["game"]["rooms"][0]["puzzle"]["clues"]
    assert [entry["seat"] for entry in clues] == ["B"]
    assert "Wochentage" in clues[0]["lines"][0]
    assert "Himmelsrichtungen" not in str(clues)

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
    response = _get_state(test_app.client, game_id, player_id)
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "team"
    assert body["seat"] is None
    assert body["team_id"] is None
    assert all(
        room["puzzle"]["clues"] == [] for room in body["game"]["rooms"]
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


# -- Gemeinsames Rätsel -------------------------------------------------------


def test_gemeinsames_raetsel_oeffnet_die_tuer_fuer_das_team(test_app) -> None:
    client = test_app.client
    game_id, _ = test_app.create_game_row(game_type="escape_room")
    anna, created = _create_team(client, game_id)
    ben, _ = _join_team(client, game_id, created["code"])

    stranger = _answer(client, game_id, uuid4(), "r1_puzzle", {"text": "47"})
    assert stranger.status_code == 409
    assert stranger.json()["error"]["code"] == "team_required"

    foreign = _answer(client, game_id, anna, "r1_q1", {"text": "4"})
    assert foreign.status_code == 404
    old_seat_ref = _answer(client, game_id, anna, "r1_A", {"text": "4"})
    assert old_seat_ref.status_code == 422

    wrong_shape = _answer(client, game_id, anna, "r1_puzzle", {"index": 2})
    assert wrong_shape.status_code == 422

    locked = _answer(client, game_id, anna, "r3_puzzle", {"text": "25"})
    assert locked.status_code == 409
    assert locked.json()["error"]["code"] == "room_locked"

    wrong = _answer(client, game_id, anna, "r1_puzzle", {"text": "00"})
    assert wrong.status_code == 200
    body = wrong.json()
    assert body["correct"] is False
    assert body["door_opened"] is False
    assert body["points"] == 0
    assert body["state"]["door_attempts"] == 1
    assert body["state"]["current_room"] == "r1"

    opened = _answer(client, game_id, ben, "r1_puzzle", {"text": "47"})
    assert opened.status_code == 200
    door = opened.json()
    assert door["correct"] is True
    assert door["points"] == 2
    assert door["door_opened"] is True
    assert door["item_gained"] == "i1"
    assert door["total_score"] == 2
    assert "Himmelsrichtungen" in door["explanation"]
    assert door["state"]["current_room"] == "r2"
    assert door["state"]["unlocked_rooms"] == ["r1", "r2"]
    assert door["state"]["inventory"] == ["i1"]
    assert door["state"]["solved_items"] == ["r1_puzzle"]
    assert door["finished"] is False

    # Beide Mitglieder bekommen die Punkte und den Fortschritt.
    anna_state = _get_state(client, game_id, anna).json()
    assert anna_state["current_room"] == "r2"
    assert anna_state["members"][0]["solved_count"] == 1
    assert anna_state["members"][1]["solved_count"] == 1
    anna_clues = anna_state["game"]["rooms"][1]["puzzle"]["clues"]
    assert [entry["seat"] for entry in anna_clues] == ["A"]
    assert "PRQG" in anna_clues[0]["lines"][0]

    # Wiederholung derselben Lösung ist idempotent.
    repeat = _answer(client, game_id, ben, "r1_puzzle", {"text": "47"})
    assert repeat.status_code == 200
    assert repeat.json()["correct"] is True
    assert repeat.json()["door_opened"] is False
    assert repeat.json()["state"]["current_room"] == "r2"


def test_letztes_raetsel_beendet_das_spiel(test_app) -> None:
    client = test_app.client
    game_id, _ = test_app.create_game_row(game_type="escape_room")
    anna, created = _create_team(client, game_id)
    ben, _ = _join_team(client, game_id, created["code"])

    for ref, answer in (
        ("r1_puzzle", "47"),
        ("r2_puzzle", "mond"),
        ("r3_puzzle", "25"),
    ):
        response = _answer(client, game_id, anna, ref, {"text": answer})
        assert response.status_code == 200, response.text
        assert response.json()["correct"] is True

    final = response.json()
    assert final["finished"] is True
    assert final["state"]["current_room"] == "exit"
    assert final["state"]["inventory"] == ["i1", "i2", "i3"]

    after = _answer(client, game_id, ben, "r3_puzzle", {"text": "25"})
    assert after.status_code == 409
    assert after.json()["error"]["code"] == "game_finished"


def test_sitz_freigeben_zeigt_hinweise_des_sitzes(test_app) -> None:
    client = test_app.client
    game_id, _ = test_app.create_game_row(game_type="escape_room")
    anna, created = _create_team(client, game_id)
    _join_team(client, game_id, created["code"])

    own = client.post(
        f"/games/{game_id}/teams/release-seat",
        json={"player_id": str(anna), "seat": "A", **_state_token(anna)},
    )
    assert own.status_code == 409
    assert own.json()["error"]["code"] == "own_seat"

    released = client.post(
        f"/games/{game_id}/teams/release-seat",
        json={"player_id": str(anna), "seat": "B", **_state_token(anna)},
    )
    assert released.status_code == 200
    assert released.json()["released_seats"] == ["B"]

    clues = released.json()["game"]["rooms"][0]["puzzle"]["clues"]
    assert [entry["seat"] for entry in clues] == ["A", "B"]
    assert "Wochentage" in clues[1]["lines"][0]


def test_auswertung_und_rangliste_fuer_den_gruppenmodus(test_app) -> None:
    client = test_app.client
    game_id, token = test_app.create_game_row(game_type="escape_room")
    anna, created = _create_team(client, game_id, "Anna")
    ben, _ = _join_team(client, game_id, created["code"], "Ben")

    _answer(client, game_id, anna, "r1_puzzle", {"text": "00"})
    opened = _answer(client, game_id, anna, "r1_puzzle", {"text": "47"})
    assert opened.json()["door_opened"] is True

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
    assert members["A"]["score"] == 2
    assert members["B"]["score"] == 2

    rooms = body["escape_rooms"]
    assert [room["id"] for room in rooms] == ["r1", "r2", "r3"]
    first = rooms[0]
    assert first["questions"] == []
    puzzle = first["puzzle"]
    assert puzzle["answer"] == "47"
    assert puzzle["solved"] == 1
    assert [entry["seat"] for entry in puzzle["clues"]] == ["A", "B"]
    assert "Himmelsrichtungen" in puzzle["clues"][0]["lines"][0]

    players = {player["player_name"]: player for player in body["players"]}
    assert players["Anna"]["score"] == 2
    assert players["Anna"]["seat"] == "A"
    assert players["Anna"]["team_code"] == created["code"]
    assert players["Anna"]["current_room"] == "r2"
    assert players["Anna"]["inventory"] == ["i1"]
    anna_answer = next(
        entry for entry in players["Anna"]["answers"] if entry["ordinal"] == 19
    )
    assert anna_answer["given_text"] == "47"
    assert anna_answer["correct"] is True

    csv_response = client.get(f"/results/{token}.csv")
    assert csv_response.status_code == 200
    csv_text = csv_response.content.decode("utf-8-sig")
    assert "Raum 1 Rätsel" in csv_text
    assert "zweiteilige Zahl" in csv_text

    for ref, answer in (("r2_puzzle", "MOND"), ("r3_puzzle", "25")):
        _answer(client, game_id, anna, ref, {"text": answer}, name="Anna")
    board = client.get(
        f"/games/{game_id}/leaderboard", params={"player_id": str(anna)}
    )
    assert board.status_code == 200
    scores = {entry["player_name"]: entry["score"] for entry in board.json()["players"]}
    assert scores == {"Anna": 6, "Ben": 6}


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
    for room in game["rooms"]:
        assert room["puzzle"]["clues"] == []
        assert "answer" not in room["puzzle"]
        assert "explanation" not in room["puzzle"]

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


def test_generierung_setzt_cipher_botschaft_aus_klartext() -> None:
    from schemas.game import GeneratedEscapeRoomGame, assemble_escape_room_game

    def room(ordinal: int) -> dict:
        return {
            "id": f"r{ordinal}",
            "ordinal": ordinal,
            "name": f"Kammer {ordinal}",
            "intro": f"Du betrittst Kammer {ordinal} und siehst eine Pflanze.",
            "puzzle": {
                "kind": "cipher",
                "prompt": f"Entschlüsselt die Botschaft für Kammer {ordinal}.",
                "answer": "MOND",
                "explanation": "Mit Verschiebung drei ergibt sich MOND.",
                "cipher_shift": 3,
                "clues": [
                    {
                        "seat": "A",
                        "lines": [
                            "Die Botschaft lautet: {{encoded}}",
                            "Die Botschaft hat vier Buchstaben.",
                            "Es ist kein Name.",
                        ],
                    },
                    {
                        "seat": "B",
                        "lines": [
                            "Verschiebe jeden Buchstaben um 3 zurück.",
                            "Das Alphabet beginnt bei A.",
                            "Ziffern bleiben unverändert.",
                        ],
                    },
                ],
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
    clues = game.rooms[0].puzzle.clues
    assert clues[0].lines[0] == "Die Botschaft lautet: PRQG"
    assert "{{encoded}}" not in clues[0].lines[0]

    bad = GeneratedEscapeRoomGame.model_validate(
        {
            "rooms": [room(ordinal) for ordinal in (1, 2, 3)],
            "exit": escape_exit_payload(),
        }
    )
    bad.rooms[0].puzzle.clues[0].lines = [
        "Keine Botschaft hier.",
        "Auch hier steht nichts.",
        "Und diese Zeile bleibt leer.",
    ]
    with pytest.raises(ValueError, match="encoded"):
        assemble_escape_room_game(
            uuid4(),
            title="Die drei Kammern",
            content_language="de",
            ui_language="de",
            grade_level="Klasse 7",
            mode="team",
            team_size=2,
            generated=bad,
        )


def test_solo_escape_room_oeffnet_tueren_automatisch(test_app) -> None:
    client = test_app.client
    game_id, _ = test_app.create_game_row(
        game_type="escape_room", escape_mode="solo"
    )
    player_id = uuid4()

    state = _get_state(client, game_id, player_id).json()
    assert state["mode"] == "solo"
    assert state["seat"] is None
    assert len(state["game"]["rooms"][0]["questions"]) == 2
    assert "correct_index" not in state["game"]["rooms"][0]["questions"][0]

    first = _answer(client, game_id, player_id, "r1_q1", {"index": 2})
    assert first.json()["door_opened"] is False
    assert first.json()["state"]["score"] == 1
    reloaded = _get_state(client, game_id, player_id).json()
    assert reloaded["score"] == 1

    second = _answer(client, game_id, player_id, "r1_q2", {"index": 2})
    body = second.json()
    assert body["door_opened"] is True
    assert body["item_gained"] == "i1"
    assert body["state"]["current_room"] == "r2"
    assert body["state"]["inventory"] == ["i1"]

    assert _answer(client, game_id, player_id, "r2_q1", {"index": 2}).status_code == 200
    locked = _answer(client, game_id, player_id, "r3_q1", {"index": 2})
    assert locked.status_code == 409
    assert locked.json()["error"]["code"] == "room_locked"
    no_puzzle = _answer(client, game_id, player_id, "r2_puzzle", {"text": "19"})
    assert no_puzzle.status_code == 404


def test_escape_room_mit_gewaehlter_raumzahl(test_app) -> None:
    client = test_app.client
    created = client.post(
        "/games",
        json={
            "type": "escape_room",
            "mode": "team",
            "team_size": 2,
            "room_count": 4,
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "content_language": "de",
            "ui_language": "de",
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["expected_question_count"] == 8
    game_id = body["game_id"]
    snapshot = test_app.wait_status(game_id)
    assert [room["id"] for room in snapshot["game"]["rooms"]] == [
        "r1",
        "r2",
        "r3",
        "r4",
    ]

    anna, team = _create_team(client, game_id)
    _join_team(client, game_id, team["code"])
    for ordinal, answer in ((1, "47"), (2, "MOND"), (3, "25"), (4, "44")):
        response = _answer(
            client, game_id, anna, f"r{ordinal}_puzzle", {"text": answer}
        )
        assert response.status_code == 200, response.text
        assert response.json()["correct"] is True
    final = response.json()
    assert final["finished"] is True
    assert final["state"]["current_room"] == "exit"
    assert final["state"]["inventory"] == ["i1", "i2", "i3", "i4"]

    too_many = client.post(
        "/games",
        json={
            "type": "escape_room",
            "mode": "team",
            "team_size": 2,
            "room_count": 7,
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "content_language": "de",
            "ui_language": "de",
        },
    )
    assert too_many.status_code == 422

    quiz_rooms = client.post(
        "/games",
        json={
            "type": "quiz_race",
            "room_count": 4,
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "content_language": "de",
            "ui_language": "de",
        },
    )
    assert quiz_rooms.status_code == 422

    data = _team_game_dict(2)
    data["rooms"] = data["rooms"][:2]
    with pytest.raises(ValidationError):
        EscapeRoomGame.model_validate(data)

def test_solo_falsche_antwort_verraet_nichts(test_app) -> None:
    client = test_app.client
    game_id, _ = test_app.create_game_row(
        game_type="escape_room", escape_mode="solo"
    )
    player_id = uuid4()
    _get_state(client, game_id, player_id)

    wrong = _answer(client, game_id, player_id, "r1_q1", {"index": 0})
    assert wrong.status_code == 200
    body = wrong.json()
    assert body["correct"] is False
    assert body["correct_index"] is None
    assert body["correct_indices"] is None
    assert body["explanation"] == "Das ist noch nicht richtig. Versuch es noch einmal."
    assert body["points"] == 0
    assert "Erklärung Raum" not in str(body)

    retry = _answer(client, game_id, player_id, "r1_q1", {"index": 2})
    assert retry.status_code == 200
    assert retry.json()["correct"] is True
    assert retry.json()["correct_index"] == 2


def test_geloestes_raetsel_lehnt_andere_antwort_ab(test_app) -> None:
    client = test_app.client
    game_id, _ = test_app.create_game_row(game_type="escape_room")
    anna, created = _create_team(client, game_id)
    ben, _ = _join_team(client, game_id, created["code"])

    opened = _answer(client, game_id, anna, "r1_puzzle", {"text": "47"})
    assert opened.status_code == 200
    again = _answer(client, game_id, ben, "r1_puzzle", {"text": "00"})
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "answer_already_submitted"


def test_spaeter_beitritt_setzt_fortschritt_nicht_zurueck(test_app) -> None:
    client = test_app.client
    game_id, token = test_app.create_game_row(
        game_type="escape_room", team_size=3
    )
    anna, created = _create_team(client, game_id, "Anna")
    _join_team(client, game_id, created["code"], "Ben")

    opened = _answer(client, game_id, anna, "r1_puzzle", {"text": "47"})
    assert opened.json()["state"]["current_room"] == "r2"

    cleo, joined = _join_team(client, game_id, created["code"], "Cleo")
    assert joined["seat"] == "C"
    assert joined["state"]["current_room"] == "r2"

    again = _answer(client, game_id, cleo, "r1_puzzle", {"text": "47"})
    assert again.status_code == 200
    assert again.json()["state"]["current_room"] == "r2"
    assert again.json()["door_opened"] is False

    view = client.get(f"/results/{token}").json()
    anna_answers = next(
        player["answers"] for player in view["players"] if player["player_name"] == "Anna"
    )
    puzzle_answer = next(
        entry for entry in anna_answers if entry["ordinal"] == 19
    )
    assert puzzle_answer["given_text"] == "47"


def test_sitz_freigeben_gibt_sitz_wieder_frei(test_app) -> None:
    client = test_app.client
    game_id, _ = test_app.create_game_row(game_type="escape_room")
    anna, created = _create_team(client, game_id, "Anna")
    ben, _ = _join_team(client, game_id, created["code"], "Ben")

    released = client.post(
        f"/games/{game_id}/teams/release-seat",
        json={"player_id": str(anna), "seat": "B", **_state_token(anna)},
    )
    assert released.status_code == 200
    body = released.json()
    assert body["released_seats"] == ["B"]
    assert body["members"][1]["occupied"] is False

    blocked = _answer(client, game_id, ben, "r1_puzzle", {"text": "47"})
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "team_required"

    cleo, rejoined = _join_team(client, game_id, created["code"], "Cleo")
    assert rejoined["seat"] == "B"
    assert rejoined["state"]["released_seats"] == []


def test_fehlversuche_zaehlen_je_raum(test_app) -> None:
    client = test_app.client
    game_id, token = test_app.create_game_row(game_type="escape_room")
    anna, created = _create_team(client, game_id)
    ben, _ = _join_team(client, game_id, created["code"])

    first = _answer(client, game_id, anna, "r1_puzzle", {"text": "00"})
    second = _answer(client, game_id, ben, "r1_puzzle", {"text": "01"})
    assert first.json()["state"]["door_attempts"] == 1
    assert second.json()["state"]["door_attempts"] == 2

    opened = _answer(client, game_id, anna, "r1_puzzle", {"text": "47"})
    assert opened.json()["state"]["current_room"] == "r2"
    assert opened.json()["state"]["door_attempts"] == 0

    wrong_r2 = _answer(client, game_id, anna, "r2_puzzle", {"text": "XXX"})
    assert wrong_r2.json()["state"]["door_attempts"] == 1

    view = client.get(f"/results/{token}").json()
    team = view["escape_teams"][0]
    assert team["door_attempts"] == 3


def test_escape_endpunkte_fehlerfaelle(test_app) -> None:
    client = test_app.client
    game_id, _ = test_app.create_game_row(game_type="escape_room")
    anna, created = _create_team(client, game_id, "Anna")
    ben, _ = _join_team(client, game_id, created["code"], "Ben")

    # Fremde player_id ohne Token wird abgelehnt.
    foreign = client.post(
        f"/games/{game_id}/teams/join",
        json={"player_id": str(anna), "player_name": "X", "code": created["code"]},
    )
    assert foreign.status_code == 403
    assert foreign.json()["error"]["code"] == "state_forbidden"

    # Falsches Token auf /answers.
    bad_token = client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(anna),
            "player_name": "Anna",
            "state_token": "falsch",
            "item_ref": "r1_puzzle",
            "given": {"text": "47"},
        },
    )
    assert bad_token.status_code == 403

    # Schon in einem anderen Team.
    other_id, other = _create_team(client, game_id, "Other")
    already = client.post(
        f"/games/{game_id}/teams/join",
        json={
            "player_id": str(ben),
            "player_name": "Ben",
            "code": other["code"],
            **_state_token(ben),
        },
    )
    assert already.status_code == 409
    assert already.json()["error"]["code"] == "already_in_team"

    # Sitz außerhalb der Teamgröße.
    seat = client.post(
        f"/games/{game_id}/teams/release-seat",
        json={"player_id": str(anna), "seat": "C", **_state_token(anna)},
    )
    assert seat.status_code == 404
    assert seat.json()["error"]["code"] == "seat_not_found"

    # Teamcode hat immer sechs Zeichen.
    short_code = client.post(
        f"/games/{game_id}/teams/join",
        json={"player_id": str(uuid4()), "player_name": "Cleo", "code": "ABCD"},
    )
    assert short_code.status_code == 422


def test_anlegen_mit_vielen_raeumen_und_quiz_grenze(test_app) -> None:
    client = test_app.client
    solo = client.post(
        "/games",
        json={
            "type": "escape_room",
            "mode": "solo",
            "room_count": 6,
            "question_count": 12,
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "content_language": "de",
            "ui_language": "de",
        },
    )
    assert solo.status_code == 201, solo.text
    team = client.post(
        "/games",
        json={
            "type": "escape_room",
            "mode": "team",
            "team_size": 3,
            "room_count": 6,
            "question_count": 18,
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "content_language": "de",
            "ui_language": "de",
        },
    )
    assert team.status_code == 201, team.text
    too_many = client.post(
        "/games",
        json={
            "topic": "Photosynthese",
            "grade_level": "Klasse 7",
            "question_count": 11,
            "content_language": "de",
            "ui_language": "de",
        },
    )
    assert too_many.status_code == 422
