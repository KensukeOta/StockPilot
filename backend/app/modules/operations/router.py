"""API-053. Polling never extends the session idle deadline."""

from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ValidationError

from app.api.errors import ERRORS, ApiError
from app.modules.auth.router import _engine, current_identity
from app.modules.auth.sessions import Identity
from app.modules.operations.service import lookup_operation, parse_request_key
from app.modules.setup.schemas import SetupResponse

router = APIRouter(prefix="/operations", tags=["operations"])


class OperationResponse(BaseModel):
    request_key: UUID
    status: Literal["pending", "success", "failed"]
    http_status: int | None
    result: dict[str, Any] | None


@router.get("/{request_key}", response_model=OperationResponse)
def get_operation(
    request_key: str,
    request: Request,
    identity: Annotated[Identity, Depends(current_identity)],
) -> OperationResponse:
    request.state.auth_account_id = identity.account_id
    key = parse_request_key([request_key])
    saved = lookup_operation(_engine(request), identity, key)
    result = saved.result
    body: dict[str, Any] | None = None
    status: int | None = None
    if result is not None:
        status = result.http_status
        if saved.status == "success" and status == 200:
            # Setup is the sole admitted operation type in revision 0003.
            try:
                body = SetupResponse.model_validate(result.body).model_dump(mode="json")
            except ValidationError:
                raise ApiError("INTERNAL_ERROR") from None
        elif saved.status == "failed":
            code = result.body.get("code")
            if not isinstance(code, str) or code not in ERRORS:
                raise ApiError("INTERNAL_ERROR")
            if ERRORS[code][0] != status:
                raise ApiError("INTERNAL_ERROR")
            body = {"code": code}
        else:
            raise ApiError("INTERNAL_ERROR")
    return OperationResponse(
        request_key=key, status=saved.status, http_status=status, result=body
    )
