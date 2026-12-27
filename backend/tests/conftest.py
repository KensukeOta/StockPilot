import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    for item in items:
        path = item.path.relative_to(config.rootpath)
        if path.parts[:2] == ("tests", "unit"):
            item.add_marker(pytest.mark.unit)
        elif path.as_posix() == "tests/integration/test_health.py":
            item.add_marker(pytest.mark.api)
        elif path.as_posix() in (
            "tests/integration/test_database_integration.py",
            "tests/integration/test_operations_integration.py",
            "tests/integration/test_setup_api_integration.py",
        ):
            item.add_marker(pytest.mark.integration)
            item.add_marker(pytest.mark.database)
        elif path.as_posix() == "tests/integration/test_redis_integration.py":
            item.add_marker(pytest.mark.integration)
            item.add_marker(pytest.mark.redis)
        else:
            raise pytest.UsageError(f"Unclassified test: {path}")


def clear_settings_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    names = {name.casefold() for name in Settings.model_fields}
    names.update({"stockpilot_db_test", "stockpilot_redis_test"})
    for name in tuple(os.environ):
        if name.casefold() in names:
            monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def isolate_test_environment(
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if any(request.node.get_closest_marker(m) for m in ("unit", "api")):
        clear_settings_environment(monkeypatch)


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    clear_settings_environment(monkeypatch)
    with TestClient(create_app(Settings(_env_file=None, app_env="test"))) as client:
        yield client
