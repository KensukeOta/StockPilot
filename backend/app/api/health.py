from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from app.infrastructure.database import database_ready
from app.infrastructure.redis import redis_ready

router = APIRouter(prefix="/health", tags=["health"])


class Health(BaseModel):
    status: Literal["ok", "unavailable"]


@router.get("/live", response_model=Health)
async def live() -> Health:
    return Health(status="ok")


@router.get("/ready", response_model=Health, responses={503: {"model": Health}})
def ready(request: Request, response: Response) -> Health:
    db_ok = database_ready(request.app.state.db_engine)
    redis_ok = redis_ready(request.app.state.redis_client)
    if db_ok and redis_ok and request.app.state.rate_limit_secret is not None:
        return Health(status="ok")
    response.status_code = 503
    return Health(status="unavailable")
