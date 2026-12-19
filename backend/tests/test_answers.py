"""Antworten: Bewertung, Idempotenz, Fehlerfälle."""

from __future__ import annotations

from uuid import uuid4


def _answer(client, game_id, *, player_id=None, item="q1", index=2, name="Anna"):
    return client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(player_id or uuid4()),
            "player_name": name,
            "item_ref": item,
            "given": {"index": index},
        },
    )


def test_richtige_antwort_liefert_feedback(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)

    response = _answer(test_app.client, game_id, index=2)

    assert response.status_code == 200
    assert response.json() == {
        "correct": True,
        "correct_index": 2,
        "correct_indices": None,
        "correct_order": None,
        "solution": None,
        "correct_value": None,
        "accepted_answers": None,
        "tolerance": None,
        "correct_blanks": None,
        "blank_results": None,
        "correct_right_id": None,
        "correct_hotspot": None,
        "explanation": "Erklärung zu Frage 1.",
        "points": 1,
        "total_score": 1,
        "clue": None,
        "door_opened": False,
        "item_gained": None,
        "room_ready": False,
        "finished": False,
        "state": None,
    }


def test_falsche_antwort_zaehlt_null(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)

    body = _answer(test_app.client, game_id, index=0).json()

    assert body["correct"] is False
    assert body["points"] == 0
    assert body["total_score"] == 0


def test_gleicher_body_ist_idempotent(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)
    player_id = uuid4()

    first = _answer(test_app.client, game_id, player_id=player_id, index=2)
    second = _answer(test_app.client, game_id, player_id=player_id, index=2)

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json() == first.json()


def test_andere_antwort_ist_409(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)
    player_id = uuid4()

    _answer(test_app.client, game_id, player_id=player_id, index=2)
    response = _answer(test_app.client, game_id, player_id=player_id, index=0)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "answer_already_submitted"


def test_punkte_summieren_sich(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)
    player_id = uuid4()

    _answer(test_app.client, game_id, player_id=player_id, item="q1", index=2)
    second = _answer(test_app.client, game_id, player_id=player_id, item="q2", index=2)

    assert second.json()["total_score"] == 2


def test_abgelaufen_ist_410(test_app) -> None:
    game_id, _ = test_app.create_game_row(expires_days=-1)

    response = _answer(test_app.client, game_id)

    assert response.status_code == 410
    assert response.json()["error"]["code"] == "game_expired"


def test_unbekanntes_spiel_ist_404(test_app) -> None:
    response = _answer(test_app.client, uuid4())

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "game_not_found"


def test_ordinal_ausserhalb_ist_404(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)

    response = _answer(test_app.client, game_id, item="q9")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "question_not_found"


def test_frage_noch_nicht_da_ist_409(test_app) -> None:
    game_id, _ = test_app.create_game_row(status="generating", count=2, with_questions=False)

    response = _answer(test_app.client, game_id)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "game_not_ready"


def test_index_ausserhalb_ist_422(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)

    response = _answer(test_app.client, game_id, index=9)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def _answer_multi(client, game_id, *, player_id=None, item="q1", indices=(0, 1, 3)):
    return client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(player_id or uuid4()),
            "player_name": "Anna",
            "item_ref": item,
            "given": {"indices": list(indices)},
        },
    )


def test_multi_select_richtig_liefert_indices(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["multi_select"])

    response = _answer_multi(test_app.client, game_id, indices=(0, 1, 3))

    assert response.status_code == 200
    body = response.json()
    assert body["correct"] is True
    assert body["points"] == 1
    assert body["correct_indices"] == [0, 1, 3]
    assert body["correct_index"] is None


def test_multi_select_teilweise_falsch_zaehlt_null(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["multi_select"])

    body = _answer_multi(test_app.client, game_id, indices=(0, 1)).json()

    assert body["correct"] is False
    assert body["points"] == 0


def test_multi_select_reihenfolge_egal_bei_idempotenz(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["multi_select"])
    player_id = uuid4()

    first = _answer_multi(test_app.client, game_id, player_id=player_id, indices=(0, 1, 3))
    second = _answer_multi(test_app.client, game_id, player_id=player_id, indices=(3, 0, 1))

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json() == first.json()


def test_multi_select_lehnt_einzelindex_ab(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["multi_select"])

    response = _answer(test_app.client, game_id, index=0)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_single_choice_lehnt_indices_ab(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1)

    response = _answer_multi(test_app.client, game_id, indices=(0, 1))

    assert response.status_code == 422


def test_multi_select_doppelte_indices_422(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["multi_select"])

    response = _answer_multi(test_app.client, game_id, indices=(0, 0))

    assert response.status_code == 422


def test_multi_select_negative_indices_422(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["multi_select"])

    response = _answer_multi(test_app.client, game_id, indices=(-1, 0))

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_multi_select_index_ausserhalb_ist_422(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=1, question_types=["multi_select"])

    response = _answer_multi(test_app.client, game_id, indices=(0, 99))

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_anagram_leere_antwort_nach_normalisierung_ist_422() -> None:
    import pytest

    from app.errors import ApiError
    from app.routers.answers import _validated_given
    from schemas.api import GivenText
    from schemas.game import QuizQuestion

    question = QuizQuestion.model_validate(
        {
            "ordinal": 1,
            "type": "anagram",
            "prompt": "Welches Wort?",
            "solution": "Licht",
            "explanation": "Weil.",
        }
    )
    given = GivenText.model_construct(text="   ")

    with pytest.raises(ApiError) as exc:
        _validated_given(question, given, uuid4(), 1)
    assert exc.value.status_code == 422
    assert exc.value.code == "validation_error"


def test_p_item_ref_auf_quiz_ist_404(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=2)

    response = _answer(test_app.client, game_id, item="p1")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "question_not_found"


def test_q_item_ref_auf_match_pairs_ist_404(test_app) -> None:
    game_id, _ = test_app.create_game_row(count=3, game_type="match_pairs")

    response = test_app.client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(uuid4()),
            "player_name": "Anna",
            "item_ref": "q1",
            "given": {"right_id": "r1"},
        },
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "pair_not_found"


def _match_pairs_rights(game_id):
    from schemas.game import MatchPair, match_pairs_public_rights

    pairs = [
        MatchPair.model_validate(pair)
        for pair in [
            {"id": "p1", "left": "Chloroplast", "right": "Ort der Photosynthese"},
            {"id": "p2", "left": "Stomata", "right": "Aufnahme von CO2"},
            {"id": "p3", "left": "Glucose", "right": "Produkt der Photosynthese"},
        ]
    ]
    return match_pairs_public_rights(game_id, pairs, ["Zellkern"])


def test_match_pairs_tagesbudget_ist_429(test_app) -> None:
    from app.config import Settings, get_settings
    from app.deps import get_daily_answers_budget
    from app.ratelimit import DailyBudget

    game_id, _ = test_app.create_game_row(count=3, game_type="match_pairs")
    tiny = Settings(
        database_url=test_app.settings.database_url,
        fireworks_api_key="test",
        rate_limit_answers_per_hour=10_000,
        budget_answers_per_day=1,
    )
    budget = DailyBudget()
    test_app.client.app.dependency_overrides[get_settings] = lambda: tiny
    test_app.client.app.dependency_overrides[get_daily_answers_budget] = lambda: budget
    player_id = uuid4()

    def answer(item: str, right_id: str, player=None):
        return test_app.client.post(
            "/answers",
            json={
                "game_id": str(game_id),
                "player_id": str(player or player_id),
                "player_name": "Anna",
                "item_ref": item,
                "given": {"right_id": right_id},
            },
        )

    rights = _match_pairs_rights(game_id)
    correct_p1 = next(public_id for public_id, _text, index in rights if index == 0)
    wrong_p1 = next(public_id for public_id, _text, index in rights if index != 0)

    assert answer("p1", wrong_p1).status_code == 200
    # Wiederholung eines falschen Versuchs und eine neue Antwort kosten Budget.
    retry = answer("p1", correct_p1)
    assert retry.status_code == 429
    assert retry.json()["error"]["code"] == "rate_limited"
    assert "Tagesbudget" in retry.json()["error"]["message"]

    fresh = answer("p2", correct_p1, player=uuid4())
    assert fresh.status_code == 429
    assert fresh.json()["error"]["code"] == "rate_limited"
    assert "Tagesbudget" in fresh.json()["error"]["message"]


def _simulate_commit_race(
    test_app, monkeypatch, *, winner_given: dict, winner_correct: bool, winner_points: int
) -> None:
    """Erster Commit verliert gegen eine parallel gespeicherte Antwort."""
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.models import Answer

    original_commit = AsyncSession.commit
    calls = {"count": 0}

    async def fake_commit(self):
        calls["count"] += 1
        if calls["count"] == 1:
            pending = [item for item in self.new if isinstance(item, Answer)]
            assert len(pending) == 1
            losing = pending[0]
            async with test_app.factory() as other:
                other.add(
                    Answer(
                        game_id=losing.game_id,
                        player_id=losing.player_id,
                        player_name=losing.player_name,
                        item_ref=losing.item_ref,
                        given=winner_given,
                        correct=winner_correct,
                        points=winner_points,
                        attempts=1,
                    )
                )
                await original_commit(other)
            raise IntegrityError("INSERT", {}, Exception("uq_answers_item"))
        return await original_commit(self)

    monkeypatch.setattr(AsyncSession, "commit", fake_commit)


def test_paralleler_commit_quiz_gleiche_antwort_ist_idempotent(test_app, monkeypatch) -> None:
    game_id, _ = test_app.create_game_row(count=1)
    player_id = uuid4()
    _simulate_commit_race(
        test_app, monkeypatch, winner_given={"index": 2}, winner_correct=True, winner_points=1
    )

    response = _answer(test_app.client, game_id, player_id=player_id, index=2)

    assert response.status_code == 200
    assert response.json()["correct"] is True
    assert response.json()["total_score"] == 1


def test_paralleler_commit_quiz_andere_antwort_ist_409(test_app, monkeypatch) -> None:
    game_id, _ = test_app.create_game_row(count=1)
    player_id = uuid4()
    _simulate_commit_race(
        test_app, monkeypatch, winner_given={"index": 0}, winner_correct=False, winner_points=0
    )

    response = _answer(test_app.client, game_id, player_id=player_id, index=2)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "answer_already_submitted"


def test_paralleler_commit_match_pairs_gleiche_antwort_ist_idempotent(
    test_app, monkeypatch
) -> None:
    game_id, _ = test_app.create_game_row(count=3, game_type="match_pairs")
    rights = _match_pairs_rights(game_id)
    correct_p1 = next(public_id for public_id, _text, index in rights if index == 0)
    _simulate_commit_race(
        test_app,
        monkeypatch,
        winner_given={"right_id": correct_p1},
        winner_correct=True,
        winner_points=1,
    )

    response = test_app.client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(uuid4()),
            "player_name": "Anna",
            "item_ref": "p1",
            "given": {"right_id": correct_p1},
        },
    )

    assert response.status_code == 200
    assert response.json()["correct"] is True
    assert response.json()["total_score"] == 1


def test_paralleler_commit_match_pairs_andere_antwort_ist_409(test_app, monkeypatch) -> None:
    game_id, _ = test_app.create_game_row(count=3, game_type="match_pairs")
    rights = _match_pairs_rights(game_id)
    correct_p1 = next(public_id for public_id, _text, index in rights if index == 0)
    wrong_p1 = next(public_id for public_id, _text, index in rights if index != 0)
    _simulate_commit_race(
        test_app,
        monkeypatch,
        winner_given={"right_id": wrong_p1},
        winner_correct=False,
        winner_points=0,
    )

    response = test_app.client.post(
        "/answers",
        json={
            "game_id": str(game_id),
            "player_id": str(uuid4()),
            "player_name": "Anna",
            "item_ref": "p1",
            "given": {"right_id": correct_p1},
        },
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "answer_already_submitted"
