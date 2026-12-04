from urllib.parse import urlsplit

from redis import Redis
from redis.exceptions import RedisError

from app.core.config import Settings


def redis_url(settings: Settings) -> str | None:
    secret = settings.redis_url
    if secret is None or not secret.get_secret_value():
        return None
    value = secret.get_secret_value()
    try:
        parts = urlsplit(value)
        port = 16380 if settings.app_env == "test" else 16379
        host = "127.0.0.1"
        if settings.app_runtime == "compose":
            host = "redis-test" if settings.app_env == "test" else "redis"
            port = 6379
        if (
            parts.scheme != "redis"
            or parts.hostname != host
            or parts.port != port
            or parts.username != "default"
            or not parts.password
            or parts.path != "/0"
            or parts.query
            or parts.fragment
        ):
            raise ValueError
    except ValueError:
        raise ValueError("Invalid local Redis configuration") from None
    return value


def build_redis(url: str) -> Redis:
    return Redis.from_url(
        url,
        socket_connect_timeout=2,
        socket_timeout=2,
        max_connections=10,
        decode_responses=True,
    )


def redis_ready(client: Redis | None) -> bool:
    if client is None:
        return False
    try:
        return bool(client.ping())
    except RedisError:
        return False
