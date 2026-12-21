from pathlib import Path

import pytest

from app.modules.auth import passwords
from app.modules.auth.passwords import (
    DUMMY_HASH,
    hash_password,
    load_weak_passwords,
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


def test_weak_list(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "fixture.txt"
    path.write_text("  \nWeak Fixture\n  exact spaces  \n", encoding="utf-8")
    assert load_weak_passwords(path) == {"weak fixture", "  exact spaces  "}
    path.write_text(" \n\t\n", encoding="utf-8")
    with pytest.raises(ValueError, match="empty"):
        load_weak_passwords(path)
    path.write_bytes(b"\xff")
    with pytest.raises(ValueError):
        load_weak_passwords(path)
    monkeypatch.setattr(passwords, "MAX_WEAK_LIST_BYTES", 4)
    path.write_bytes(b"abcde")
    with pytest.raises(ValueError, match="size"):
        load_weak_passwords(path)
