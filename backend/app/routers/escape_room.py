"""Escape Room: Teams, Sitz und Zustand — ``docs/escape-room-konzept.md`` §8."""

from __future__ import annotations

import secrets
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.deps import load_game
from app.errors import ApiError
from app.models import Answer, Game, PlayerState, Team, TeamProgress
from app.views import escape_game
from schemas.api import (
    EscapeState,
    EscapeTeamMember,
    ReleaseSeat,
    TeamCreate,
    TeamJoin,
    TeamView,
)
from schemas.game import EscapeRoom, EscapeRoomGame, SeatLetter

router = APIRouter(tags=["escape_room"])

TEAM_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
TEAM_CODE_LENGTH = 6
SEAT_ORDER: tuple[SeatLetter, ...] = ("A", "B", "C")


def _new_state_secret() -> str:
    return secrets.token_urlsafe(24)


def verify_state_token(state: PlayerState, token: str | None) -> None:
    """Schützt einen bestehenden Spielstand vor fremdem Zugriff über player_id."""
    if state.secret is None:
        state.secret = _new_state_secret()
        return
    if not token or not secrets.compare_digest(state.secret, token):
        raise ApiError(403, "state_forbidden", "escape_state_forbidden")


async def _locked_player_state(
    session: AsyncSession, game_id: UUID, player_id: UUID
) -> PlayerState | None:
    return (
        await session.execute(
            select(PlayerState)
            .where(
                PlayerState.game_id == game_id,
                PlayerState.player_id == player_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()


def require_escape_team(game: Game, escape: EscapeRoomGame) -> None:
    if game.type != "escape_room" or escape.mode != "team":
        raise ApiError(409, "mode_not_supported", "escape_no_team_mode")
    if game.status != "ready":
        raise ApiError(409, "game_not_ready", "escape_not_ready")


def seat_letters(escape: EscapeRoomGame) -> list[str]:
    return list(SEAT_ORDER[: escape.team_size or 0])


def room_ready_solo(room: EscapeRoom, solved: list[str]) -> bool:
    return all(
        f"r{room.ordinal}_q{question.ordinal}" in solved
        for question in (room.questions or [])
    )


def next_room(room: EscapeRoom, room_count: int) -> str:
    return "exit" if room.ordinal >= room_count else f"r{room.ordinal + 1}"


async def ensure_player_state(
    session: AsyncSession, game: Game, player_id: UUID, player_name: str
) -> PlayerState:
    """Lädt oder legt den Zustand an; ein vorhandener Name wird nicht überschrieben."""
    state = await _locked_player_state(session, game.id, player_id)
    if state is not None:
        if state.secret is None:
            state.secret = _new_state_secret()
        return state
    state = PlayerState(
        game_id=game.id,
        player_id=player_id,
        player_name=player_name or "Spieler",
        secret=_new_state_secret(),
        current_room="r1",
        unlocked_rooms=["r1"],
        solved_items=[],
        inventory=[],
        attempts={},
    )
    try:
        async with session.begin_nested():
            session.add(state)
            await session.flush()
    except IntegrityError:
        fresh = await _locked_player_state(session, game.id, player_id)
        if fresh is None:
            raise
        if fresh.secret is None:
            fresh.secret = _new_state_secret()
        return fresh
    return state


async def _state_with_token(
    session: AsyncSession,
    game: Game,
    player_id: UUID,
    player_name: str,
    token: str | None,
) -> PlayerState:
    existing = await _locked_player_state(session, game.id, player_id)
    if existing is not None:
        verify_state_token(existing, token)
        return existing
    return await ensure_player_state(session, game, player_id, player_name)


async def _ensure_progress(
    session: AsyncSession, game_id: UUID, team_id: UUID
) -> TeamProgress:
    progress = (
        await session.execute(
            select(TeamProgress)
            .where(
                TeamProgress.game_id == game_id,
                TeamProgress.team_id == team_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if progress is not None:
        if progress.room_attempts is None:
            progress.room_attempts = {}
        return progress
    progress = TeamProgress(
        game_id=game_id,
        team_id=team_id,
        current_room="r1",
        unlocked_rooms=["r1"],
        solved_items=[],
        released_seats=[],
        inventory=[],
        door_attempts=0,
        room_attempts={},
    )
    try:
        async with session.begin_nested():
            session.add(progress)
            await session.flush()
    except IntegrityError:
        fresh = (
            await session.execute(
                select(TeamProgress)
                .where(
                    TeamProgress.game_id == game_id,
                    TeamProgress.team_id == team_id,
                )
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if fresh is None:
            raise
        if fresh.room_attempts is None:
            fresh.room_attempts = {}
        return fresh
    return progress


async def _team_members(
    session: AsyncSession,
    game_id: UUID,
    team_id: UUID,
    *,
    lock: bool = False,
) -> list[PlayerState]:
    query = select(PlayerState).where(
        PlayerState.game_id == game_id,
        PlayerState.team_id == team_id,
    )
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return list((await session.execute(query)).scalars().all())


def _members_view(
    escape: EscapeRoomGame,
    progress: TeamProgress,
    members: list[PlayerState],
) -> list[EscapeTeamMember]:
    solved = list(progress.solved_items or [])
    solved_rooms = sum(1 for item in solved if item.endswith("_puzzle"))
    result: list[EscapeTeamMember] = []
    for seat in seat_letters(escape):
        member = next((entry for entry in members if entry.seat == seat), None)
        result.append(
            EscapeTeamMember(
                seat=seat,
                player_name=member.player_name if member else None,
                occupied=member is not None,
                solved_count=solved_rooms if member is not None else 0,
                current_room=progress.current_room if member else None,
            )
        )
    return result


async def _player_score(
    session: AsyncSession, game_id: UUID, player_id: UUID
) -> int:
    rows = (
        await session.execute(
            select(Answer.points).where(
                Answer.game_id == game_id,
                Answer.player_id == player_id,
            )
        )
    ).scalars().all()
    return sum(rows)


async def build_escape_state(
    session: AsyncSession,
    game: Game,
    escape: EscapeRoomGame,
    state: PlayerState,
    *,
    include_game: bool = True,
) -> EscapeState:
    """Zustand bauen; im Gruppenmodus aus dem gemeinsamen Teamfortschritt."""
    if escape.mode == "team" and state.team_id is not None:
        team = await session.get(Team, state.team_id)
        progress = await _ensure_progress(session, game.id, state.team_id)
        members = await _team_members(session, game.id, state.team_id)
        current_room = progress.current_room
        room_attempts = progress.room_attempts or {}
        current_attempts = (
            0 if current_room == "exit" else int(room_attempts.get(current_room, 0))
        )
        return EscapeState(
            game_id=game.id,
            player_id=state.player_id,
            state_token=state.secret,
            score=await _player_score(session, game.id, state.player_id),
            mode="team",
            seat=state.seat,
            team_id=state.team_id,
            team_code=team.code if team else None,
            team_size=escape.team_size,
            current_room=current_room,
            unlocked_rooms=list(progress.unlocked_rooms or ["r1"]),
            solved_items=list(progress.solved_items or []),
            released_seats=list(progress.released_seats or []),
            inventory=list(progress.inventory or []),
            attempts={},
            door_attempts=current_attempts,
            room_ready=current_room == "exit",
            finished=current_room == "exit",
            members=_members_view(escape, progress, members),
            game=(
                escape.to_public(
                    state.seat, list(progress.released_seats or [])
                )
                if include_game
                else None
            ),
        )

    current_room = state.current_room
    room = next((r for r in escape.rooms if r.id == current_room), None)
    ready = (
        True
        if current_room == "exit"
        else bool(room) and room_ready_solo(room, list(state.solved_items or []))
    )
    return EscapeState(
        game_id=game.id,
        player_id=state.player_id,
        state_token=state.secret,
        score=await _player_score(session, game.id, state.player_id),
        mode=escape.mode,
        seat=state.seat,
        team_id=state.team_id,
        team_size=escape.team_size,
        current_room=current_room,
        unlocked_rooms=list(state.unlocked_rooms or ["r1"]),
        solved_items=list(state.solved_items or []),
        released_seats=[],
        inventory=list(state.inventory or []),
        attempts=dict(state.attempts or {}),
        door_attempts=0,
        room_ready=ready,
        finished=current_room == "exit",
        members=[],
        game=escape.to_public() if include_game else None,
    )


async def _team_view(
    session: AsyncSession,
    game: Game,
    escape: EscapeRoomGame,
    team: Team,
    state: PlayerState,
) -> TeamView:
    await _ensure_progress(session, game.id, team.id)
    return TeamView(
        game_id=game.id,
        team_id=team.id,
        code=team.code,
        seat=state.seat or "A",
        team_size=escape.team_size or 2,
        state=await build_escape_state(session, game, escape, state),
    )


def _escape_for_teams(game: Game) -> EscapeRoomGame:
    if game.type != "escape_room":
        raise ApiError(409, "mode_not_supported", "escape_no_team_mode")
    if not game.rooms or not game.escape_exit:
        raise ApiError(409, "game_not_ready", "escape_not_ready")
    escape = escape_game(game)
    require_escape_team(game, escape)
    return escape


async def _new_team_code(session: AsyncSession, game_id: UUID) -> str:
    for _ in range(10):
        code = "".join(
            secrets.choice(TEAM_CODE_ALPHABET) for _ in range(TEAM_CODE_LENGTH)
        )
        exists = (
            await session.execute(
                select(Team.id).where(Team.game_id == game_id, Team.code == code)
            )
        ).first()
        if exists is None:
            return code
    raise ApiError(503, "upstream_unavailable", "escape_team_code_failed")


@router.post("/games/{game_id}/teams", status_code=201, response_model=TeamView)
async def create_team(
    game_id: UUID,
    payload: TeamCreate,
    session: AsyncSession = Depends(get_session),
) -> TeamView:
    game = await load_game(session, game_id)
    escape = _escape_for_teams(game)
    state = await _state_with_token(
        session, game, payload.player_id, payload.player_name, payload.state_token
    )
    if state.team_id is not None:
        team = await session.get(Team, state.team_id)
        if team is not None:
            await session.commit()
            return await _team_view(session, game, escape, team, state)

    team = Team(
        id=uuid4(), game_id=game.id, code=await _new_team_code(session, game.id)
    )
    session.add(team)
    state.team_id = team.id
    state.seat = "A"
    state.current_room = "r1"
    state.unlocked_rooms = ["r1"]
    try:
        async with session.begin_nested():
            await session.flush()
    except IntegrityError:
        await session.rollback()
        game = await load_game(session, game_id)
        escape = _escape_for_teams(game)
        state = await ensure_player_state(
            session, game, payload.player_id, payload.player_name
        )
        team = await session.get(Team, state.team_id) if state.team_id else None
        if team is None:
            raise ApiError(
                409, "team_not_found", "escape_team_create_failed"
            ) from None
        return await _team_view(session, game, escape, team, state)
    await session.commit()
    return await _team_view(session, game, escape, team, state)


@router.post("/games/{game_id}/teams/join", response_model=TeamView)
async def join_team(
    game_id: UUID,
    payload: TeamJoin,
    session: AsyncSession = Depends(get_session),
) -> TeamView:
    game = await load_game(session, game_id)
    escape = _escape_for_teams(game)
    code = payload.code.strip().upper()
    team = (
        await session.execute(
            select(Team)
            .where(Team.game_id == game.id, Team.code == code)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if team is None:
        raise ApiError(404, "team_not_found", "escape_team_not_found")
    state = await _state_with_token(
        session, game, payload.player_id, payload.player_name, payload.state_token
    )
    if state.team_id == team.id:
        await session.commit()
        return await _team_view(session, game, escape, team, state)
    if state.team_id is not None:
        raise ApiError(409, "already_in_team", "escape_already_in_team")
    progress = await _ensure_progress(session, game.id, team.id)
    members = await _team_members(session, game.id, team.id, lock=True)
    taken = {member.seat for member in members if member.seat}
    free = [seat for seat in seat_letters(escape) if seat not in taken]
    if not free:
        raise ApiError(409, "team_full", "escape_team_full")
    seat = free[0]
    state.team_id = team.id
    state.seat = seat
    state.current_room = progress.current_room
    state.unlocked_rooms = list(progress.unlocked_rooms or ["r1"])
    released = list(progress.released_seats or [])
    if seat in released:
        released.remove(seat)
        progress.released_seats = released
    try:
        async with session.begin_nested():
            await session.flush()
    except IntegrityError:
        await session.rollback()
        raise ApiError(409, "seat_taken", "escape_seat_taken") from None
    await session.commit()
    return await _team_view(session, game, escape, team, state)


@router.post("/games/{game_id}/teams/release-seat", response_model=EscapeState)
async def release_seat(
    game_id: UUID,
    payload: ReleaseSeat,
    session: AsyncSession = Depends(get_session),
) -> EscapeState:
    game = await load_game(session, game_id)
    escape = _escape_for_teams(game)
    state = await _locked_player_state(session, game.id, payload.player_id)
    if state is None:
        raise ApiError(409, "team_required", "escape_team_required")
    verify_state_token(state, payload.state_token)
    if state.team_id is None or state.seat is None:
        raise ApiError(409, "team_required", "escape_team_required")
    if payload.seat not in seat_letters(escape):
        raise ApiError(404, "seat_not_found", "escape_seat_not_found")
    if payload.seat == state.seat:
        raise ApiError(409, "own_seat", "escape_own_seat")
    progress = await _ensure_progress(session, game.id, state.team_id)
    member = (
        await session.execute(
            select(PlayerState)
            .where(
                PlayerState.game_id == game.id,
                PlayerState.team_id == state.team_id,
                PlayerState.seat == payload.seat,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if member is not None:
        member.team_id = None
        member.seat = None
    released = list(progress.released_seats or [])
    if payload.seat not in released:
        released.append(payload.seat)
        progress.released_seats = released
    await session.commit()
    return await build_escape_state(session, game, escape, state)


@router.get("/games/{game_id}/state", response_model=EscapeState)
async def escape_state(
    game_id: UUID,
    player_id: UUID = Query(...),
    player_name: str = Query(default="", max_length=40),
    state_token: str | None = Query(default=None, max_length=128),
    session: AsyncSession = Depends(get_session),
) -> EscapeState:
    game = await load_game(session, game_id)
    if game.type != "escape_room":
        raise ApiError(400, "state_not_supported", "escape_state_not_supported")
    if game.status != "ready" or not game.rooms or not game.escape_exit:
        raise ApiError(409, "game_not_ready", "escape_not_ready")
    escape = escape_game(game)
    state = await _state_with_token(
        session, game, player_id, player_name, state_token
    )
    await session.commit()
    return await build_escape_state(session, game, escape, state)
