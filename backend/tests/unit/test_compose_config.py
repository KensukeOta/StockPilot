import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import Settings
from app.infrastructure.database import database_url
from app.infrastructure.redis import redis_url


def test_compose_addresses() -> None:
    settings = Settings(
        _env_file=None,
        app_runtime="compose",
        app_env="development",
        database_url=SecretStr(
            "postgresql+psycopg://stockpilot_app:fake@db:5432/stockpilot_dev"
        ),
        redis_url=SecretStr("redis://default:fake@redis:6379/0"),
    )
    url = database_url(settings)
    assert url is not None and url.host == "db"
    assert redis_url(settings) is not None
    settings.app_runtime = "local"
    with pytest.raises(ValueError):
        database_url(settings)
    with pytest.raises(ValueError):
        redis_url(settings)


def test_compose_test_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_runtime="compose", app_env="test")
