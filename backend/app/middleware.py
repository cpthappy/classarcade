"""ASGI-Middleware als DoS-Schutz: Request-Limit pro IP und Body-Größenlimit.

Health-Endpunkte sind vom Limit ausgenommen, damit Probes/Deploy-Checks nicht
in fremde Limits laufen.
"""

from __future__ import annotations

from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from app.clientip import resolve_client_ip
from app.config import get_settings
from app.i18n import resolve_locale, t


class BodyTooLarge(BaseException):
    """Interner Abbruch, sobald ein Body das Limit überschreitet.

    ``BaseException``, damit FastAPIs Body-Parser die Ausnahme nicht in ein
    generisches 400 umwandelt, sondern die Middleware 413 antworten kann.
    """


def _client_ip(scope: dict, headers: Headers) -> str:
    client = scope.get("client")
    return resolve_client_ip(
        headers.get("x-forwarded-for"),
        client[0] if client else None,
    )


class RequestGuardMiddleware:
    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        state = getattr(scope.get("app"), "state", None)
        settings = getattr(state, "settings", None) or get_settings()
        limiter = getattr(state, "request_limiter", None)
        headers = Headers(scope=scope)
        locale = resolve_locale(headers.get("accept-language"))
        path = scope.get("path", "")

        if limiter is not None and not path.startswith("/health"):
            allowed, retry_after = limiter.allow(
                f"req:{_client_ip(scope, headers)}",
                settings.rate_limit_requests_per_minute,
            )
            if not allowed:
                response = JSONResponse(
                    status_code=429,
                    content={
                        "error": {
                            "code": "rate_limited",
                            "message": t("rate_limited", locale),
                        }
                    },
                    headers={"Retry-After": str(retry_after)},
                )
                await response(scope, receive, send)
                return

        length = headers.get("content-length")
        if length and length.isdigit() and int(length) > settings.max_request_bytes:
            response = JSONResponse(
                status_code=413,
                content={
                    "error": {
                        "code": "request_too_large",
                        "message": t("request_too_large", locale),
                    }
                },
            )
            await response(scope, receive, send)
            return

        received = 0

        async def limited_receive() -> dict:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > settings.max_request_bytes:
                    raise BodyTooLarge
            return message

        try:
            await self.app(scope, limited_receive, send)
        except BodyTooLarge:
            response = JSONResponse(
                status_code=413,
                content={
                    "error": {
                        "code": "request_too_large",
                        "message": t("request_too_large", locale),
                    }
                },
            )
            await response(scope, receive, send)
