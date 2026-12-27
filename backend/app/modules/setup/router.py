"""API-004/005, using the existing auth and idempotency dependencies."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import ValidationError

from app.api.errors import ERRORS, ApiError
from app.modules.auth.router import _engine, interactive_identity
from app.modules.auth.sessions import Identity
from app.modules.operations.service import parse_request_key
from app.modules.setup.schemas import SetupInput, SetupResponse
from app.modules.setup.service import read_setup, update_setup

router = APIRouter(prefix="/setup", tags=["setup"])


@router.get("", response_model=SetupResponse)
def get_setup(
    request: Request, identity: Annotated[Identity, Depends(interactive_identity)]
) -> SetupResponse:
    request.state.auth_account_id = identity.account_id
    return read_setup(_engine(request))


@router.put(
    "",
    response_model=SetupResponse,
    openapi_extra={
        "parameters": [
            {
                "name": "Idempotency-Key",
                "in": "header",
                "required": True,
                "schema": {"type": "string", "format": "uuid"},
            }
        ]
    },
)
def put_setup(
    body: SetupInput,
    request: Request,
    identity: Annotated[Identity, Depends(interactive_identity)],
) -> SetupResponse:
    request.state.auth_account_id = identity.account_id
    key = parse_request_key(request.headers.getlist("idempotency-key"))
    outcome = update_setup(_engine(request), identity, key, body)
    result = outcome.result
    if result.http_status != 200:
        code = result.body.get("code")
        if isinstance(code, str) and code in ERRORS:
            if ERRORS[code][0] == result.http_status:
                raise ApiError(code)
        raise ApiError("INTERNAL_ERROR")
    try:
        return SetupResponse.model_validate(result.body)
    except ValidationError:
        raise ApiError("INTERNAL_ERROR") from None
