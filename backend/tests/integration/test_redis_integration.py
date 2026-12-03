import os
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from redis import Redis
from redis.exceptions import ConnectionError

from app.core.config import Settings
from app.infrastructure.rate_limit import Rule, check_rate_limit, hmac_key
from app.infrastructure.redis import build_redis, redis_ready, redis_url


@pytest.fixture
def store() -> Iterator[tuple[Redis, bytes]]:
    if os.getenv("STOCKPILOT_REDIS_TEST") != "1":
        pytest.skip("Explicit Redis test opt-in required")
    settings = Settings(_env_file=None, app_env="test")
    url = redis_url(settings)
    secret = hmac_key(settings)
    assert url is not None and secret is not None
    client = build_redis(url)
    try:
        yield client, secret
    finally:
        client.close()
        client.connection_pool.disconnect()


def test_window(store: tuple[Redis, bytes]) -> None:
    client, secret = store
    assert redis_ready(client)
    rule = Rule("probe", uuid4().hex, 2, 1)
    assert check_rate_limit(client, secret, [rule]).allowed
    assert check_rate_limit(client, secret, [rule]).allowed
    denied = check_rate_limit(client, secret, [rule])
    assert denied.status == 429 and denied.retry_after == 1
    time.sleep(1.1)
    assert check_rate_limit(client, secret, [rule]).allowed


def test_parallel(store: tuple[Redis, bytes]) -> None:
    client, secret = store
    rule = Rule("probe", uuid4().hex, 5, 10)

    def attempt(_: int) -> bool:
        return check_rate_limit(client, secret, [rule]).allowed

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(attempt, range(20))) == 5


def test_multiple(store: tuple[Redis, bytes]) -> None:
    client, secret = store
    a = Rule("probe-a", uuid4().hex, 1, 10)
    b = Rule("probe-b", uuid4().hex, 1, 10)
    assert check_rate_limit(client, secret, [a]).allowed
    assert check_rate_limit(client, secret, [a, b]).status == 429
    assert check_rate_limit(client, secret, [b]).allowed


def test_failure(store: tuple[Redis, bytes], monkeypatch: pytest.MonkeyPatch) -> None:
    client, secret = store

    def fail(*args: object, **kwargs: object) -> None:
        raise ConnectionError("probe")

    monkeypatch.setattr(client, "eval", fail)
    monkeypatch.setattr(client, "ping", fail)
    assert not redis_ready(client)
    assert check_rate_limit(client, secret, [Rule("probe", "a", 1, 1)]).status == 503
