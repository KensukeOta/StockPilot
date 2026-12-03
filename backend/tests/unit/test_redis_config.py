import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.infrastructure.rate_limit import Rule, check_rate_limit, hmac_key
from app.infrastructure.redis import redis_ready, redis_url


def test_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.delenv("RATE_LIMIT_HMAC_KEY", raising=False)
    settings = Settings(_env_file=None, app_env="test")
    assert redis_url(settings) is None
    assert hmac_key(settings) is None
    assert not redis_ready(None)
    assert check_rate_limit(None, None, [Rule("test", "a", 1, 1)]).status == 503


def test_wrong_port() -> None:
    settings = Settings(
        _env_file=None,
        app_env="test",
        redis_url=SecretStr("redis://default:fake@127.0.0.1:16379/0"),
    )
    with pytest.raises(ValueError, match="Invalid local Redis"):
        redis_url(settings)


def test_key() -> None:
    settings = Settings(_env_file=None, rate_limit_hmac_key=SecretStr("a" * 64))
    assert hmac_key(settings) == bytes.fromhex("a" * 64)
    settings.rate_limit_hmac_key = SecretStr("bad")
    with pytest.raises(ValueError, match="Invalid rate limit"):
        hmac_key(settings)
