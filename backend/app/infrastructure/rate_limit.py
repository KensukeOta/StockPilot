import hashlib
import hmac
import re
from dataclasses import dataclass
from uuid import uuid4

from redis import Redis
from redis.exceptions import RedisError

from app.core.config import Settings

# All keys are checked before any request is admitted.
SLIDING_WINDOW = """
local t = redis.call('TIME')
local now = tonumber(t[1]) * 1000 + math.floor(tonumber(t[2]) / 1000)
local wait = 0
for i, key in ipairs(KEYS) do
    local limit = tonumber(ARGV[2*i])
    local window = tonumber(ARGV[2*i+1])
    redis.call('ZREMRANGEBYSCORE', key, '-inf', now-window)
    if redis.call('ZCARD', key) >= limit then
        local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
        wait = math.max(wait, tonumber(oldest[2])+window-now)
    end
end
if wait > 0 then return {0, math.ceil(wait/1000)} end
for i, key in ipairs(KEYS) do
    redis.call('ZADD', key, now, ARGV[1])
    redis.call('PEXPIRE', key, tonumber(ARGV[2*i+1]))
end
return {1, 0}
"""


@dataclass(frozen=True)
class Rule:
    scope: str
    subject: str
    limit: int
    window_seconds: int


@dataclass(frozen=True)
class Decision:
    allowed: bool
    status: int
    retry_after: int | None = None


def hmac_key(settings: Settings) -> bytes | None:
    secret = settings.rate_limit_hmac_key
    if secret is None or not secret.get_secret_value():
        return None
    value = secret.get_secret_value()
    if not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("Invalid rate limit HMAC configuration")
    return bytes.fromhex(value)


def check_rate_limit(
    client: Redis | None, secret: bytes | None, rules: list[Rule]
) -> Decision:
    if not rules:
        raise ValueError("At least one rule required")
    if client is None or secret is None:
        return Decision(False, 503)
    keys: list[str] = []
    args: list[str] = [uuid4().hex]
    for rule in rules:
        if (
            not re.fullmatch(r"[a-z0-9_-]{1,64}", rule.scope)
            or not rule.subject
            or not 1 <= rule.limit <= 10000
            or not 1 <= rule.window_seconds <= 3600
        ):
            raise ValueError("Invalid rate limit rule")
        digest = hmac.new(secret, rule.subject.encode(), hashlib.sha256).hexdigest()
        key = f"stockpilot:rl:{rule.scope}:{digest}"
        if key in keys:
            raise ValueError("Duplicate rate limit key")
        keys.append(key)
        args.extend([str(rule.limit), str(rule.window_seconds * 1000)])
    try:
        result = client.eval(SLIDING_WINDOW, len(keys), *keys, *args)
        if not isinstance(result, list) or len(result) != 2:
            return Decision(False, 503)
        if result == [1, 0]:
            return Decision(True, 200)
        if result[0] == 0 and isinstance(result[1], int) and result[1] > 0:
            return Decision(False, 429, result[1])
        return Decision(False, 503)
    except RedisError:
        return Decision(False, 503)
