from unittest.mock import Mock

import pytest
from redis import Redis
from redis.exceptions import ConnectionError

from app.infrastructure.rate_limit import Decision, Rule, check_rate_limit

SECRET = bytes.fromhex("a" * 64)


@pytest.mark.parametrize(
    "rule",
    [
        Rule("INVALID", "a", 1, 1),
        Rule("a" * 65, "a", 1, 1),
        Rule("probe", "", 1, 1),
        Rule("probe", "a", 0, 1),
        Rule("probe", "a", 10001, 1),
        Rule("probe", "a", 1, 0),
        Rule("probe", "a", 1, 3601),
    ],
)
def test_invalid_rule(rule: Rule) -> None:
    client = Mock(spec=Redis)
    with pytest.raises(ValueError, match="Invalid rate limit rule"):
        check_rate_limit(client, SECRET, [rule])
    client.eval.assert_not_called()


def test_empty_rules() -> None:
    with pytest.raises(ValueError, match="At least one rule required"):
        check_rate_limit(None, None, [])


def test_duplicate_key() -> None:
    client = Mock(spec=Redis)
    with pytest.raises(ValueError, match="Duplicate rate limit key"):
        check_rate_limit(
            client, SECRET, [Rule("probe", "a", 1, 1), Rule("probe", "a", 2, 1)]
        )
    client.eval.assert_not_called()


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        ([1, 0], Decision(True, 200)),
        ([0, 2], Decision(False, 429, 2)),
        (None, Decision(False, 503)),
        ([1], Decision(False, 503)),
        ([0, 0], Decision(False, 503)),
        ([0, "2"], Decision(False, 503)),
        ([2, 0], Decision(False, 503)),
    ],
)
def test_redis_response(result: object, expected: Decision) -> None:
    client = Mock(spec=Redis)
    client.eval.return_value = result
    assert check_rate_limit(client, SECRET, [Rule("probe", "a", 1, 1)]) == expected


def test_redis_error() -> None:
    client = Mock(spec=Redis)
    client.eval.side_effect = ConnectionError("probe")
    assert check_rate_limit(client, SECRET, [Rule("probe", "a", 1, 1)]) == Decision(
        False, 503
    )
