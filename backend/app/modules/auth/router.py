"""API-001--003. Business routes must opt in to the authentication dependency."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field
from redis import Redis
from sqlalchemy import Engine

from app.api.errors import ApiError
from app.api.types import Identifier, InputModel
from app.core.config import Settings
from app.core.time import utc_now
from app.infrastructure.rate_limit import Rule, check_rate_limit
from app.modules.auth.passwords import normalize_email, validate_login_password
from app.modules.auth.sessions import (
    ABSOLUTE_AGE,
    Identity,
    authenticate,
    login,
    logout,
    token_digest,
)

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginInput(InputModel):
    email: Annotated[str, Field(repr=False)]
    password: Annotated[str, Field(repr=False)]


class AccountResponse(BaseModel):
    id: Identifier
    email: str


@dataclass(frozen=True)
class CookiePolicy:
    name: str
    secure: bool


def cookie_policy(settings: Settings) -> CookiePolicy:
    if settings.app_env in {"development", "test"} and settings.app_origin.startswith(
        "http://"
    ):
        return CookiePolicy("stockpilot_session_dev", False)
    return CookiePolicy("__Host-stockpilot_session", True)


def _engine(request: Request) -> Engine:
    engine: Engine | None = request.app.state.db_engine
    if engine is None:
        raise ApiError("SERVICE_UNAVAILABLE")
    return engine


def _source(request: Request) -> str:
    # Only the ASGI transport peer. Local launchers disable proxy headers.
    # No X-Forwarded-For/Forwarded parsing in the application.
    return request.client.host if request.client and request.client.host else "unknown"


def _limit(request: Request, rules: list[Rule]) -> None:
    client: Redis | None = request.app.state.redis_client
    secret: bytes | None = request.app.state.rate_limit_secret
    result = check_rate_limit(client, secret, rules)
    if not result.allowed:
        if result.status == 429:
            raise ApiError("RATE_LIMITED", retry_after=result.retry_after)
        raise ApiError("SERVICE_UNAVAILABLE")


def _current_digest(request: Request) -> bytes | None:
    policy = cookie_policy(request.app.state.settings)
    return token_digest(request.cookies.get(policy.name))


def _ordinary_limit(
    request: Request, digest: bytes | None, *, session_rule: bool
) -> None:
    rules = [Rule("api-source", _source(request), 600, 60)]
    if session_rule and digest is not None:
        rules.append(Rule("api-session", digest.hex(), 120, 60))
    _limit(request, rules)


def current_identity(request: Request) -> Identity:
    """Use for protected routes that must not extend the idle deadline."""
    digest = _current_digest(request)
    _ordinary_limit(request, digest, session_rule=True)
    return authenticate(_engine(request), digest)


def interactive_identity(request: Request) -> Identity:
    """Only for explicitly approved business routes, never for auth/session."""
    digest = _current_digest(request)
    _ordinary_limit(request, digest, session_rule=True)
    return authenticate(
        _engine(request),
        digest,
        extend_idle=request.headers.getlist("x-stockpilot-activity") == ["user"],
    )


def _public(identity: Identity) -> AccountResponse:
    return AccountResponse(id=str(identity.account_id), email=identity.email)


@router.post("/login", response_model=AccountResponse)
def login_route(
    body: LoginInput, request: Request, response: Response
) -> AccountResponse:
    rules = [Rule("login-source", _source(request), 30, 300)]
    try:
        email = normalize_email(body.email)
        validate_login_password(body.password)
    except ValueError:
        _limit(request, rules)
        raise ApiError("VALIDATION_ERROR") from None
    rules.append(Rule("login-email", email, 10, 300))
    _limit(request, rules)
    result = login(_engine(request), email, body.password, _current_digest(request))
    policy = cookie_policy(request.app.state.settings)
    remaining = int((result.expires_at - utc_now()).total_seconds())
    max_age = max(0, min(int(ABSOLUTE_AGE.total_seconds()), remaining))
    response.set_cookie(
        policy.name,
        result.token,
        max_age=max_age,
        path="/",
        secure=policy.secure,
        httponly=True,
        samesite="lax",
    )
    request.state.auth_account_id = result.identity.account_id
    return _public(result.identity)


@router.post("/logout", status_code=204, response_class=Response)
def logout_route(request: Request) -> Response:
    _ordinary_limit(request, None, session_rule=False)
    logout(_engine(request), _current_digest(request))
    policy = cookie_policy(request.app.state.settings)
    response = Response(status_code=204)
    response.delete_cookie(
        policy.name,
        path="/",
        secure=policy.secure,
        httponly=True,
        samesite="lax",
    )
    return response


@router.get("/session", response_model=AccountResponse)
def session_route(request: Request) -> AccountResponse:
    identity = current_identity(request)
    request.state.auth_account_id = identity.account_id
    return _public(identity)
