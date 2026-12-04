"""Supervise the Next.js and FastAPI processes for the local deployment PoC."""

import os
import signal
import subprocess
import time

SHUTDOWN_TIMEOUT = 15.0
POLL_INTERVAL = 0.2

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


def shutdown(
    processes: dict[str, subprocess.Popen[bytes]],
) -> bool:
    log("Stopping child processes")

    for process in processes.values():
        signal_process_group(process, signal.SIGTERM)

    deadline = time.monotonic() + SHUTDOWN_TIMEOUT
    forced = False

    for name, process in processes.items():
        remaining = max(0.0, deadline - time.monotonic())

        try:
            process.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            log(f"{name} exceeded shutdown timeout")
            signal_process_group(process, signal.SIGKILL)
            forced = True

    for name, process in processes.items():
        process.wait()
        log(f"{name} exited with code {process.returncode}")

    log("Shutdown complete")
    return not forced


def main() -> int:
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
                    return exit_code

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
