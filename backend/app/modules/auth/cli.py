"""Restricted operator CLI. Run only in an authorized terminal."""

import argparse
import getpass
import warnings
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.infrastructure.database import build_engine, database_ready, database_url
from app.modules.auth.accounts import change_account, create_account
from app.modules.auth.passwords import load_weak_passwords, normalize_email


def main() -> int:
    parser = argparse.ArgumentParser(description="StockPilot account administration")
    parser.add_argument("action", choices=("create", "password", "disable", "enable"))
    parser.add_argument("--weak-list", type=Path)
    args = parser.parse_args()
    try:
        email = normalize_email(input("Account email: "))
        password = None
        weak: frozenset[str] = frozenset()
        if args.action in {"create", "password"}:
            if args.weak_list is None:
                raise ValueError("Weak password list required")
            weak = load_weak_passwords(args.weak_list)
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                password = getpass.getpass("New password: ")
                if password != getpass.getpass("Confirm password: "):
                    raise ValueError("Password confirmation mismatch")
        url = database_url(Settings())
        if url is None:
            raise ValueError("Database configuration required")
        engine = build_engine(url)
        try:
            if not database_ready(engine):
                raise ValueError("Database not ready")
            if args.action == "create" and password is not None:
                account_id = create_account(engine, email, password, weak)
            elif args.action == "password":
                account_id = change_account(
                    engine, email, "password", password=password, weak=weak
                )
            elif args.action == "disable":
                account_id = change_account(engine, email, "disable")
            else:
                account_id = change_account(engine, email, "enable")
        finally:
            engine.dispose()
    except (
        ValueError,
        OSError,
        EOFError,
        KeyboardInterrupt,
        SQLAlchemyError,
        getpass.GetPassWarning,
    ):
        print("Account operation failed; check configuration and input.")
        return 1
    print(f"Account operation succeeded: account_id={account_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
