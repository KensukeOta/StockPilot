"""Supervise the Next.js and FastAPI processes for the local deployment PoC."""

import os
import signal
import subprocess
import time

SHUTDOWN_TIMEOUT = 15.0
POLL_INTERVAL = 0.2
KILL_TIMEOUT = 3.0

stop_requested = False


def request_stop(signum: int, frame: object) -> None:
    global stop_requested
    stop_requested = True


def log(message: str) -> None:
    print(f"[supervisor] {message}", flush=True)


def start_backend() -> subprocess.Popen[bytes]:
    env = os.environ.copy()
    env["APP_RUNTIME"] = "compose"

    return subprocess.Popen(
        [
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
        ],
        cwd="/app/backend",
        env=env,
        start_new_session=True,
    )


def start_frontend() -> subprocess.Popen[bytes]:
    env = os.environ.copy()
    env["APP_RUNTIME"] = "local"
    env["BACKEND_ORIGIN"] = "http://127.0.0.1:8000"

    for name in (
        "DATABASE_URL",
        "MIGRATION_DATABASE_URL",
        "REDIS_URL",
        "RATE_LIMIT_HMAC_KEY",
        "MODEL_MANIFEST_PATH",
    ):
        env.pop(name, None)

    return subprocess.Popen(
        [
            "node",
            "/app/frontend/node_modules/next/dist/bin/next",
            "start",
            "--hostname",
            "0.0.0.0",
            "--port",
            "3000",
        ],
        cwd="/app/frontend",
        env=env,
        start_new_session=True,
    )


def signal_process_group(
    process: subprocess.Popen[bytes],
    signum: int,
) -> None:
    try:
        os.killpg(process.pid, signum)
    except ProcessLookupError:
        pass
    except PermissionError:
        log(f"Cannot signal process group {process.pid}: signal={signum}")


def group_alive(process: subprocess.Popen[bytes]) -> bool:
    process.poll()  # Reap the direct child before checking its group.
    try:
        os.killpg(process.pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        # EPERM is not proof that the group has disappeared.
        return True
    return True


def wait_for_groups(
    processes: dict[str, subprocess.Popen[bytes]], timeout: float
) -> dict[str, subprocess.Popen[bytes]]:
    deadline = time.monotonic() + timeout
    while True:
        remaining = {
            name: process for name, process in processes.items() if group_alive(process)
        }
        delay = deadline - time.monotonic()
        if not remaining or delay <= 0:
            return remaining
        time.sleep(min(POLL_INTERVAL, delay))


def shutdown(processes: dict[str, subprocess.Popen[bytes]]) -> bool:
    log("Stopping child processes")
    for process in processes.values():
        signal_process_group(process, signal.SIGTERM)

    remaining = wait_for_groups(processes, SHUTDOWN_TIMEOUT)
    forced = bool(remaining)
    for name, process in remaining.items():
        log(f"{name} exceeded shutdown timeout")
        signal_process_group(process, signal.SIGKILL)

    if remaining:
        remaining = wait_for_groups(remaining, KILL_TIMEOUT)

    for name, process in processes.items():
        process.poll()
        log(f"{name} exited with code {process.returncode}")
    if remaining:
        log("Process groups remain after forced shutdown")
        return False
    log("Shutdown complete")
    return not forced


def main() -> int:
    global stop_requested
    stop_requested = False
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    processes: dict[str, subprocess.Popen[bytes]] = {}
    exit_code = 0

    try:
        processes["backend"] = start_backend()
        log(f"Backend started: pid={processes['backend'].pid}")

        if not stop_requested:
            processes["frontend"] = start_frontend()
            log(f"Frontend started: pid={processes['frontend'].pid}")

        while not stop_requested:
            for name, process in processes.items():
                returncode = process.poll()

                if returncode is not None:
                    log(f"Unexpected child exit: {name}, code={returncode}")
                    exit_code = 1
                    break

            if exit_code:
                break
            time.sleep(POLL_INTERVAL)

    except Exception as exc:
        log(f"Supervisor failure: {type(exc).__name__}")
        exit_code = 1

    finally:
        graceful = shutdown(processes)
        if not graceful:
            exit_code = 1

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
