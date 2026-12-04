from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.types import Receive, Scope, Send

from app.core.middleware import RequestMiddleware


def test_error_before_response() -> None:
    app = FastAPI()
    app.add_middleware(RequestMiddleware)

    @app.get("/probe")
    async def probe() -> None:
        raise RuntimeError("private-probe-detail")

    with TestClient(app) as client:
        response = client.get("/probe")
    assert response.status_code == 500
    assert response.headers["content-type"] == "application/problem+json"
    assert response.headers["cache-control"] == "no-store"
    request_id = response.headers["x-request-id"]
    assert UUID(request_id).version == 4
    assert response.json() == {
        "type": "about:blank",
        "title": "Internal Server Error",
        "status": 500,
        "detail": "内部エラーが発生しました。",
        "code": "INTERNAL_ERROR",
        "request_id": request_id,
        "errors": [],
    }
    assert "private-probe-detail" not in response.text


def test_error_after_response_start() -> None:
    async def probe(scope: Scope, receive: Receive, send: Send) -> None:
        await send({"type": "http.response.start", "status": 200, "headers": []})
        raise RuntimeError("stream failure")

    client = TestClient(RequestMiddleware(probe))
    try:
        with pytest.raises(RuntimeError, match="stream failure"):
            client.get("/probe")
    finally:
        client.close()
