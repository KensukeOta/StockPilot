"""Bound small mutation bodies before FastAPI parses them."""

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.errors import problem_response

AUTH_BODY_LIMIT = 8192
AUTH_MUTATIONS = {
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/logout"),
    ("PUT", "/api/v1/setup"),
}


class AuthBodyLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or (scope["method"], scope["path"].rstrip("/")) not in AUTH_MUTATIONS
        ):
            await self.app(scope, receive, send)
            return

        async def reject(code: str) -> None:
            response = problem_response(scope["state"]["request_id"], code)
            await response(scope, receive, send)

        lengths = Headers(scope=scope).getlist("content-length")
        digits = "0"
        if lengths:
            if (
                len(lengths) != 1
                or not lengths[0].isascii()
                or not lengths[0].isdigit()
            ):
                await reject("MALFORMED_REQUEST")
                return
            # Avoid converting arbitrarily long decimal strings.
            digits = lengths[0].lstrip("0") or "0"
            if len(digits) > 4 or int(digits) > AUTH_BODY_LIMIT:
                await reject("FILE_TOO_LARGE")
                return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > AUTH_BODY_LIMIT:
                await reject("FILE_TOO_LARGE")
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        if lengths and len(body) != int(digits):
            await reject("MALFORMED_REQUEST")
            return

        # JSON only for API-001 and API-005. CSRF, size and length checks
        # precede media-type validation; logout has no request body contract.
        if scope["path"].rstrip("/") in {"/api/v1/auth/login", "/api/v1/setup"}:
            types = Headers(scope=scope).getlist("content-type")
            if (
                len(types) != 1
                or types[0].split(";", 1)[0].strip().lower() != "application/json"
            ):
                await reject("UNSUPPORTED_MEDIA_TYPE")
                return

        consumed = False

        async def replay() -> Message:
            nonlocal consumed
            if not consumed:
                consumed = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, replay, send)
