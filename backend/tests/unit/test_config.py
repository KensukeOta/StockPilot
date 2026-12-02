import pytest
from pydantic import ValidationError

from app.core.config import Settings


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)


def test_defaults() -> None:
    settings = Settings(_env_file=None)
    assert settings.app_env == "development"
    assert settings.app_origin == "http://localhost:3000"
    assert not settings.demo_mode


def test_environment_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    assert Settings(_env_file=None).app_env == "test"


@pytest.mark.parametrize(
    "origin",
    [
        "*",
        "https://example.com/path",
        "ftp://host",
        "http://user:secret@host",
        "http://host:bad",
    ],
)
def test_invalid_origin(origin: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_origin=origin)


def test_production_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_demo_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, demo_mode=True)


def test_secret_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "dummy-secret-value")
    assert "dummy-secret-value" not in repr(Settings(_env_file=None))
