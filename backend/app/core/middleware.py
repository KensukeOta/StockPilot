from time import perf_counter
from uuid import uuid4

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.errors import problem_response
from app.core.logging import log_request, log_security

AUTH_EVENTS = {
    ("POST", "/api/v1/auth/login"): "auth_login",
    ("POST", "/api/v1/auth/logout"): "auth_logout",
    ("GET", "/api/v1/auth/session"): "auth_session",
}


class RequestMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid4())
        scope.setdefault("state", {})["request_id"] = request_id
        started = perf_counter()
        status = 500
        response_started = False

        async def send_response(message: Message) -> None:
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                headers["Cache-Control"] = "no-store"
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, send_response)
        except Exception:
            if response_started:
                raise
            response = problem_response(request_id, "INTERNAL_ERROR")
            await response(scope, receive, send_response)
        finally:
            duration = (perf_counter() - started) * 1000
            log_request(request_id, status, duration)
            event = AUTH_EVENTS.get((scope["method"], scope["path"].rstrip("/")))
            if status == 403 and scope["state"].get("csrf_rejected") is True:
                event = "csrf_rejected"
            elif status == 429:
                event = "rate_limited"
            if event is not None:
                log_security(
                    event,
                    request_id,
                    "success" if 200 <= status < 300 else "error",
                    duration,
                    status=status,
                    account_id=scope["state"].get("auth_account_id"),
                )
