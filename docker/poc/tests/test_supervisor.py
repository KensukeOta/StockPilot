import os
import signal
import subprocess
from unittest.mock import Mock, patch

import pytest

import supervisor as sup


def test_backend_command() -> None:
    with patch.object(subprocess, "Popen") as popen:
        sup.start_backend()
    args, kwargs = popen.call_args
    assert args[0] == [
        "/opt/venv/bin/python",
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8000",
        "--no-proxy-headers",
        "--no-access-log",
    ]
    assert kwargs["cwd"] == "/app/backend"
    assert kwargs["start_new_session"] is True
    assert kwargs["env"]["APP_RUNTIME"] == "compose"


def test_frontend_command() -> None:
    with patch.object(subprocess, "Popen") as popen:
        sup.start_frontend()
    args, kwargs = popen.call_args
    assert args[0] == [
        "node",
        "/app/frontend/node_modules/next/dist/bin/next",
        "start",
        "--hostname",
        "0.0.0.0",
        "--port",
        "3000",
    ]
    assert kwargs["cwd"] == "/app/frontend"
    assert kwargs["start_new_session"] is True
    assert kwargs["env"]["APP_RUNTIME"] == "local"
    assert kwargs["env"]["BACKEND_ORIGIN"] == "http://127.0.0.1:8000"


def test_frontend_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    names = (
        "DATABASE_URL",
        "MIGRATION_DATABASE_URL",
        "REDIS_URL",
        "RATE_LIMIT_HMAC_KEY",
        "MODEL_MANIFEST_PATH",
    )
    for name in names:
        monkeypatch.setenv(name, "test-only")
    with patch.object(subprocess, "Popen") as popen:
        sup.start_frontend()
    assert all(name not in popen.call_args.kwargs["env"] for name in names)


def test_missing_group() -> None:
    process = Mock(pid=123)
    with patch.object(os, "killpg", side_effect=ProcessLookupError):
        sup.signal_process_group(process, signal.SIGTERM)
        assert not sup.group_alive(process)


def test_group_survives_leader() -> None:
    process = Mock(pid=123, returncode=0)
    with patch.object(os, "killpg") as killpg:
        assert sup.group_alive(process)
        killpg.assert_called_once_with(123, 0)


@pytest.mark.parametrize("failed", ["backend", "frontend"])
def test_start_failure(failed: str) -> None:
    backend = Mock()
    with (
        patch.object(signal, "signal"),
        patch.object(sup, "start_backend", return_value=backend) as start_b,
        patch.object(sup, "start_frontend") as start_f,
        patch.object(sup, "shutdown", return_value=True) as shutdown,
    ):
        (start_b if failed == "backend" else start_f).side_effect = OSError
        assert sup.main() == 1
        shutdown.assert_called_once_with(
            {} if failed == "backend" else {"backend": backend}
        )
        if failed == "backend":
            start_f.assert_not_called()


def test_stop_state_reset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sup, "stop_requested", True)
    backend = Mock()

    def start() -> Mock:
        assert not sup.stop_requested
        sup.request_stop(signal.SIGTERM, None)
        return backend

    with (
        patch.object(signal, "signal"),
        patch.object(sup, "start_backend", side_effect=start),
        patch.object(sup, "start_frontend") as frontend,
        patch.object(sup, "shutdown", return_value=True),
    ):
        assert sup.main() == 0
        frontend.assert_not_called()


def test_permission_error_is_not_group_exit() -> None:
    process = Mock(pid=123)
    with patch.object(os, "killpg", side_effect=PermissionError):
        assert sup.group_alive(process)
        sup.signal_process_group(process, signal.SIGTERM)


def test_transient_permission_error() -> None:
    process = Mock(pid=123)
    with patch.object(os, "killpg", side_effect=[PermissionError, ProcessLookupError]):
        assert sup.wait_for_groups({"backend": process}, 1.0) == {}
