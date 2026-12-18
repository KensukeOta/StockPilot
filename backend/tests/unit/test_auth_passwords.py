import pytest

from app.modules.auth.passwords import (
    DUMMY_HASH,
    hash_password,
    normalize_email,
    validate_login_password,
    validate_new_password,
    verify_password,
)


def test_email() -> None:
    assert normalize_email(" User@Example.COM ") == "user@example.com"
    for value in ("a..b@example.com", "a@-example.com", "あ@example.com"):
        with pytest.raises(ValueError):
            normalize_email(value)


def test_password_policy() -> None:
    weak = {"passwordpassword"}
    validate_new_password("  a long passphrase  ", "user@example.com", weak)
    validate_login_password("x")
    for value in ("short", "passwordpassword", "user@example.com", "x" * 129):
        with pytest.raises(ValueError):
            validate_new_password(value, "user@example.com", weak)
    with pytest.raises(ValueError):
        validate_new_password("a long passphrase", "user@example.com", set())


def test_hash() -> None:
    password = "  a long passphrase  "
    encoded = hash_password(password)
    assert encoded.startswith("$argon2id$v=19$m=19456,t=2,p=1$")
    assert encoded != hash_password(password)
    assert verify_password(encoded, password)
    assert not verify_password(encoded, password.strip())
    assert not verify_password(DUMMY_HASH, password)
    assert not verify_password("invalid", password)
