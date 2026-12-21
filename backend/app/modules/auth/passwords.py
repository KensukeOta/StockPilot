"""Credential validation and hashing; never include input values in errors."""

import re
from collections.abc import Collection
from pathlib import Path

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerificationError

HASHER = PasswordHasher(
    time_cost=2,
    memory_cost=19456,
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)
MAX_WEAK_LIST_BYTES = 16 * 1024 * 1024
EMAIL_LOCAL = re.compile(
    r"[a-z0-9!#$%&'*+/=?^_`{|}~-]+"
    r"(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*"
)
DOMAIN_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def normalize_email(value: str) -> str:
    value = value.strip()
    if not value.isascii() or len(value) > 254 or value.count("@") != 1:
        raise ValueError("Invalid email address")
    value = value.lower()
    local, domain = value.split("@")
    labels = domain.split(".")
    if (
        len(local) > 64
        or not EMAIL_LOCAL.fullmatch(local)
        or len(labels) < 2
        or not all(DOMAIN_LABEL.fullmatch(x) for x in labels)
    ):
        raise ValueError("Invalid email address")
    return value


def validate_login_password(password: str) -> None:
    try:
        valid = 1 <= len(password) <= 128 and len(password.encode("utf-8")) <= 512
    except UnicodeError:
        valid = False
    if not valid:
        raise ValueError("Invalid password length or encoding")


def load_weak_passwords(path: Path) -> frozenset[str]:
    with path.open("rb") as stream:
        data = stream.read(MAX_WEAK_LIST_BYTES + 1)
    if len(data) > MAX_WEAK_LIST_BYTES:
        raise ValueError("Weak password list exceeds size limit")
    values = frozenset(
        line.casefold() for line in data.decode("utf-8").splitlines() if line.strip()
    )
    if not values:
        raise ValueError("Weak password list is empty")
    return values


def validate_new_password(password: str, email: str, weak: Collection[str]) -> None:
    validate_login_password(password)
    if len(password) < 15:
        raise ValueError("Password must contain at least 15 characters")
    if not weak:
        raise ValueError("Weak password list is required")
    identifier = normalize_email(email)
    if password.casefold() in weak or password.casefold() in {
        identifier,
        identifier.split("@")[0],
    }:
        raise ValueError("Password is not permitted")


def hash_password(password: str) -> str:
    return HASHER.hash(password)


def verify_password(encoded: str, password: str) -> bool:
    try:
        return HASHER.verify(encoded, password)
    except (VerificationError, ValueError):
        return False


# Fixed dummy hash of a discarded random secret, using the same cost.
DUMMY_HASH = (
    "$argon2id$v=19$m=19456,t=2,p=1$r7905L7MLZv4Wd"
    "ueUOlQ6w$4z549SXacFdKbbmrCOaXcwDpH+rsXs2Cbc9ejHtuTTM"
)
