"""Ein Fehlerumschlag für die ganze API (``docs/api.md`` §2)."""

from __future__ import annotations

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.i18n import DEFAULT_LOCALE, locale_from_request, t


class ApiError(Exception):
    """Fehler mit stabilem ``code`` und übersetzbarem Text.

    ``key`` ist ein Schlüssel aus ``app.i18n.STRINGS`` und fällt auf ``code``
    zurück, wenn Code und Textschlüssel gleich heißen.
    """

    def __init__(
        self,
        status_code: int,
        code: str,
        key: str | None = None,
        /,
        *,
        headers: dict[str, str] | None = None,
        **kwargs: object,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.key = key or code
        self.kwargs = kwargs
        self.headers = headers or {}
        super().__init__(self.message)

    @property
    def message(self) -> str:
        """Deutscher Text — Fallback, wenn keine Request-Locale bekannt ist."""
        return t(self.key, DEFAULT_LOCALE, **self.kwargs)

    def localized(self, locale: str) -> str:
        return t(self.key, locale, **self.kwargs)


async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": exc.localized(locale_from_request(request)),
            }
        },
        headers=exc.headers,
    )


async def validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    details = [
        {"loc": list(error.get("loc", [])), "msg": error.get("msg", "")}
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "validation_error",
                "message": t("invalid_request_body", locale_from_request(request)),
                "details": details,
            }
        },
    )


async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    codes = {
        404: ("game_not_found", "game_not_found"),
        405: ("invalid_request", "method_not_allowed"),
    }
    code, key = codes.get(exc.status_code, ("invalid_request", None))
    message = (
        t(key, locale_from_request(request))
        if key is not None
        else str(exc.detail)
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": code, "message": message}},
    )
