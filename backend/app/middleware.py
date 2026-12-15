"""ASGI-Middleware als DoS-Schutz: Request-Limit pro IP und Body-Größenlimit.

Health-Endpunkte sind vom Limit ausgenommen, damit Probes/Deploy-Checks nicht
in fremde Limits laufen.
"""

from __future__ import annotations

from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from app.config import get_settings


def _client_ip(scope: dict, headers: Headers) -> str:
    forwarded = headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    client = scope.get("client")
    return client[0] if client else "unknown"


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
                            "message": "Zu viele Anfragen. Bitte kurz warten.",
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
                        "message": "Die Anfrage ist zu groß.",
                    }
                },
            )
            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)
