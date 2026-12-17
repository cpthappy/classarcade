"""Vorlagen: feste Spiele ohne Modellaufruf — ``docs/api.md`` §4.9."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.errors import ApiError
from app.routers.games import EXPIRY_DAYS
from app.services.templates import (
    create_copy,
    get_template,
    list_templates,
)
from schemas.api import GameCreated, TemplateListResponse, TemplateSummary

router = APIRouter(tags=["templates"])


@router.get("/templates", response_model=TemplateListResponse)
async def templates() -> TemplateListResponse:
    return TemplateListResponse(
        templates=[
            TemplateSummary(
                id=template.id,
                title=template.title,
                topic=template.topic,
                grade_level=template.grade_level,
                content_language=template.content_language,
                question_count=len(template.questions),
                description=template.description,
            )
            for template in list_templates()
        ]
    )


@router.post("/templates/{template_id}/copy", status_code=201, response_model=GameCreated)
async def copy_template(
    template_id: str,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> GameCreated:
    template = get_template(template_id)
    if template is None:
        raise ApiError(404, "template_not_found", "Diese Vorlage gibt es nicht.")

    game = await create_copy(session, template, expiry_days=EXPIRY_DAYS)
    response.headers["Location"] = f"/api/games/{game.id}/play"
    return GameCreated(
        game_id=game.id,
        status="ready",
        result_token=game.result_token,
        expected_question_count=game.question_count,
        difficulty=game.difficulty or "medium",
        compact=bool(game.compact),
        stimulus=bool(game.stimulus),
        time_limit_seconds=game.time_limit_seconds or 20,
        created_at=game.created_at,
        expires_at=game.expires_at,
    )
