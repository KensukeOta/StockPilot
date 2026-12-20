"""Enforce the same-origin mutation contract before body parsing."""

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from app.api.errors import problem_response
from app.core.config import Settings


class CSRFMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] in {
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
        }:
            settings: Settings = scope["app"].state.settings
            headers = Headers(scope=scope)
            if headers.getlist("origin") != [settings.app_origin] or headers.getlist(
                "x-stockpilot-csrf"
            ) != ["1"]:
                scope["state"]["csrf_rejected"] = True
                response = problem_response(
                    scope["state"]["request_id"], "CSRF_REJECTED"
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
