import pytest
from pydantic import SecretStr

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


@pytest.mark.parametrize("environment", ["development", "test"])
def test_compose_environment_isolation(environment: str) -> None:
    is_test = environment == "test"
    db_host = "db-test" if is_test else "db"
    db_name = "stockpilot_test" if is_test else "stockpilot_dev"
    redis_host = "redis-test" if is_test else "redis"
    settings = Settings(
        _env_file=None,
        app_runtime="compose",
        app_env="test" if is_test else "development",
        database_url=SecretStr(
            f"postgresql+psycopg://stockpilot_app:fake@{db_host}:5432/{db_name}"
        ),
        migration_database_url=SecretStr(
            f"postgresql+psycopg://stockpilot_owner:fake@{db_host}:5432/{db_name}"
        ),
        redis_url=SecretStr(f"redis://default:fake@{redis_host}:6379/0"),
    )
    assert database_url(settings) is not None
    assert database_url(settings, migration=True) is not None
    assert redis_url(settings) is not None
    settings.app_env = "development" if is_test else "test"
    with pytest.raises(ValueError):
        database_url(settings)
    with pytest.raises(ValueError):
        database_url(settings, migration=True)
    with pytest.raises(ValueError):
        redis_url(settings)
