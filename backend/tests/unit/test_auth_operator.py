import getpass
from pathlib import Path
from unittest.mock import Mock

import pytest
from argon2.exceptions import HashingError

from app.modules.auth import cleanup_cli, cli


def mock_cli(monkeypatch: pytest.MonkeyPatch, action: str) -> tuple[Mock, Mock, Mock]:
    monkeypatch.setattr("sys.argv", ["auth-cli", action])
    monkeypatch.setattr(
        "builtins.input", Mock(return_value=" Fixture@Example.INVALID ")
    )
    engine = Mock()
    monkeypatch.setattr(cli, "Settings", Mock())
    monkeypatch.setattr(cli, "database_url", Mock(return_value=Mock()))
    monkeypatch.setattr(cli, "build_engine", Mock(return_value=engine))
    monkeypatch.setattr(cli, "database_ready", Mock(return_value=True))
    create = Mock(return_value=1)
    change = Mock(return_value=1)
    monkeypatch.setattr(cli, "create_account", create)
    monkeypatch.setattr(cli, "change_account", change)
    return engine, create, change


@pytest.mark.parametrize("action", ["create", "password", "disable", "enable"])
def test_account_cli(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, action: str
) -> None:
    engine, create, change = mock_cli(monkeypatch, action)
    password = "synthetic passphrase"
    if action in {"create", "password"}:
        path = tmp_path / "fixture.txt"
        path.write_text("weak fixture\n", encoding="utf-8")
        monkeypatch.setattr("sys.argv", ["auth-cli", action, "--weak-list", str(path)])
        monkeypatch.setattr(getpass, "getpass", Mock(return_value=password))
    logger = Mock()
    monkeypatch.setattr(cli, "log_security", logger)
    assert cli.main() == 0
    engine.dispose.assert_called_once()
    if action == "create":
        create.assert_called_once_with(
            engine, "fixture@example.invalid", password, frozenset({"weak fixture"})
        )
        change.assert_not_called()
    elif action == "password":
        change.assert_called_once_with(
            engine,
            "fixture@example.invalid",
            action,
            password=password,
            weak=frozenset({"weak fixture"}),
        )
        create.assert_not_called()
    else:
        change.assert_called_once_with(engine, "fixture@example.invalid", action)
        create.assert_not_called()
    assert logger.call_args.args[0] == f"account_{action}"
    assert logger.call_args.kwargs == {"account_id": 1}
    assert password not in str(logger.call_args)


def test_missing_list(monkeypatch: pytest.MonkeyPatch) -> None:
    engine, create, change = mock_cli(monkeypatch, "create")
    assert cli.main() == 1
    create.assert_not_called()
    change.assert_not_called()
    engine.dispose.assert_not_called()


def test_password_confirmation(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    engine, create, _ = mock_cli(monkeypatch, "create")
    path = tmp_path / "fixture.txt"
    path.write_text("weak fixture\n", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["auth-cli", "create", "--weak-list", str(path)])
    monkeypatch.setattr(getpass, "getpass", Mock(side_effect=["first", "second"]))
    assert cli.main() == 1
    create.assert_not_called()
    engine.dispose.assert_not_called()


def test_cleanup_runs_batches(monkeypatch: pytest.MonkeyPatch) -> None:
    batch = Mock(side_effect=[100, 5, 0])
    monkeypatch.setattr(cleanup_cli, "cleanup_batch", batch)
    engine = Mock()
    assert cleanup_cli.run_cleanup(engine) == 105
    assert batch.call_count == 3
    batch.assert_called_with(engine, limit=100)


def test_cleanup_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    batch = Mock(return_value=100)
    monkeypatch.setattr(cleanup_cli, "cleanup_batch", batch)
    monkeypatch.setattr(cleanup_cli, "MAX_BATCHES", 2)
    with pytest.raises(RuntimeError, match="budget"):
        cleanup_cli.run_cleanup(Mock())
    assert batch.call_count == 2


@pytest.mark.parametrize("ready", [True, False])
def test_cleanup_command(monkeypatch: pytest.MonkeyPatch, ready: bool) -> None:
    engine = Mock()
    monkeypatch.setattr(cleanup_cli, "Settings", Mock())
    monkeypatch.setattr(cleanup_cli, "database_url", Mock(return_value=Mock()))
    monkeypatch.setattr(cleanup_cli, "build_engine", Mock(return_value=engine))
    monkeypatch.setattr(cleanup_cli, "database_ready", Mock(return_value=ready))
    run = Mock(return_value=2)
    monkeypatch.setattr(cleanup_cli, "run_cleanup", run)
    assert cleanup_cli.main() == (0 if ready else 1)
    engine.dispose.assert_called_once()
    if ready:
        run.assert_called_once_with(engine)
    else:
        run.assert_not_called()


def test_hash_failure_is_sanitized(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    engine, create, _ = mock_cli(monkeypatch, "create")
    path = tmp_path / "fixture.txt"
    path.write_text("weak fixture\n", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["auth-cli", "create", "--weak-list", str(path)])
    monkeypatch.setattr(getpass, "getpass", Mock(return_value="synthetic passphrase"))
    create.side_effect = HashingError("private hash detail")
    assert cli.main() == 1
    engine.dispose.assert_called_once()
    captured = capsys.readouterr()
    assert "private hash detail" not in captured.out + captured.err
