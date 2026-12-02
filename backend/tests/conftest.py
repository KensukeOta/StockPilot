from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)
    with TestClient(create_app(Settings(_env_file=None, app_env="test"))) as client:
        yield client
