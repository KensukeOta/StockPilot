from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.api.errors import ApiError, register_error_handlers
from app.api.types import InputModel, Quantity
from app.core.middleware import RequestMiddleware


class Probe(InputModel):
    quantity: Quantity


def test_error_contract() -> None:
    app = FastAPI()
    register_error_handlers(app)
    app.add_middleware(RequestMiddleware)

    @app.post("/probe")
    def probe(body: Probe) -> None:
        raise ApiError("VERSION_CONFLICT")

    @app.get("/limited")
    def limited() -> None:
        raise ApiError("RATE_LIMITED", retry_after=30)

    @app.get("/private")
    def private() -> None:
        raise HTTPException(404, detail="private-probe-detail")

    with TestClient(app) as client:
        for response, status, code in (
            (client.post("/probe", json={"quantity": 1}), 409, "VERSION_CONFLICT"),
            (
                client.post("/probe", json={"quantity": "private-probe-detail"}),
                422,
                "VALIDATION_ERROR",
            ),
            (
                client.post(
                    "/probe", content="{", headers={"Content-Type": "application/json"}
                ),
                400,
                "MALFORMED_REQUEST",
            ),
            (client.get("/missing"), 404, "NOT_FOUND"),
            (client.get("/private"), 404, "NOT_FOUND"),
            (client.get("/probe"), 405, "METHOD_NOT_ALLOWED"),
            (client.get("/limited"), 429, "RATE_LIMITED"),
        ):
            assert response.status_code == status
            assert response.headers["content-type"] == "application/problem+json"
            assert response.headers["cache-control"] == "no-store"
            assert response.json()["code"] == code
            assert response.json()["request_id"] == response.headers["x-request-id"]
            assert "private-probe-detail" not in response.text
        assert client.get("/limited").headers["retry-after"] == "30"
        assert "POST" in client.get("/probe").headers["allow"]
