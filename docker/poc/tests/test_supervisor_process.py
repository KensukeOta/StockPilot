import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

import supervisor as sup

# Run the real supervisor in a separate interpreter with lightweight children.
HARNESS = '''
import os, signal, subprocess, sys, time
from pathlib import Path
import supervisor as sup
root = Path(sys.argv[1])
mode = sys.argv[2]
sup.SHUTDOWN_TIMEOUT = 0.6
sup.KILL_TIMEOUT = 3.0
sup.POLL_INTERVAL = 0.02
child = """
import signal, subprocess, sys, time
from pathlib import Path
root, name, mode = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
if mode == 'force' and name == 'backend':
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
if mode == 'descendant' and name == 'backend':
    p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
    def stop(*args):
        p.wait(timeout=3)
        sys.exit(0)
    signal.signal(signal.SIGTERM, stop)
    (root / 'descendant').write_text(str(p.pid))
(root / (name + '.ready')).write_text('ready')
while True:
    if (root / (name + '.exit')).exists():
        sys.exit(int((root / (name + '.exit')).read_text()))
    time.sleep(0.02)
"""
def start(name):
    p = subprocess.Popen([sys.executable, '-c', child, str(root), name, mode],
                         start_new_session=True)
    (root / (name + '.pid')).write_text(str(p.pid))
    return p
sup.start_backend = lambda: start('backend')
sup.start_frontend = lambda: start('frontend')
sys.exit(sup.main())
'''


def wait_ready(root: Path, process: subprocess.Popen[bytes]) -> None:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        assert process.poll() is None
        if all((root / f"{name}.ready").exists() for name in ("backend", "frontend")):
            return
        time.sleep(0.02)
    pytest.fail("Children did not become ready")


@pytest.mark.parametrize(
    ("mode", "action", "expected"),
    [
        ("normal", "term", 0),
        ("normal", "int", 0),
        ("normal", "backend", 1),
        ("normal", "frontend", 1),
        ("normal", "zero", 1),
        ("force", "term", 1),
        ("descendant", "term", 0),
    ],
)
def test_real_supervisor(
    tmp_path: Path,
    mode: str,
    action: str,
    expected: int,
    capfd: pytest.CaptureFixture[str],
) -> None:
    process = subprocess.Popen(
        [sys.executable, "-c", HARNESS, str(tmp_path), mode],
        cwd=Path(sup.__file__).resolve().parent,
        start_new_session=True,
    )
    completed = False
    try:
        wait_ready(tmp_path, process)
        if action in ("term", "int"):
            process.send_signal(signal.SIGTERM if action == "term" else signal.SIGINT)
        else:
            name = "backend" if action == "zero" else action
            (tmp_path / f"{name}.exit").write_text("0" if action == "zero" else "7")
        assert process.wait(timeout=10) == expected
        output = capfd.readouterr()
        assert "Traceback" not in output.err
        assert "Shutdown complete" in output.out
        if mode == "force":
            assert "backend exceeded shutdown timeout" in output.out
        if action in ("backend", "frontend", "zero"):
            assert "Unexpected child exit" in output.out
        for path in tmp_path.glob("*.pid"):
            with pytest.raises(ProcessLookupError):
                os.killpg(int(path.read_text()), 0)
        if mode == "descendant":
            with pytest.raises(ProcessLookupError):
                os.kill(int((tmp_path / "descendant").read_text()), 0)
        completed = True
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)
        if not completed:
            for path in tmp_path.glob("*.pid"):
                try:
                    os.killpg(int(path.read_text()), signal.SIGKILL)
                except ProcessLookupError:
                    pass
