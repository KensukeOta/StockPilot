import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.infrastructure.database import database_ready, database_url


def test_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert database_url(Settings(_env_file=None)) is None
    assert not database_ready(None)


def test_wrong_database() -> None:
    settings = Settings(
        _env_file=None,
        app_env="test",
        database_url=SecretStr(
            "postgresql+psycopg://stockpilot_app:local@127.0.0.1:15432/stockpilot_dev"
        ),
    )
    with pytest.raises(ValueError, match="Invalid local database configuration"):
        database_url(settings)
