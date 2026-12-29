"""Run the installed kwi command against the real API process, over HTTP."""

import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2] / "backend"
KWI = Path(sys.executable).with_name("kwi")
STARTUP_SECONDS = 30


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def run_kwi(port: int, command: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "KWI_API_URL": f"http://127.0.0.1:{port}"}
    return subprocess.run(
        [KWI, command], env=env, capture_output=True, text=True, timeout=30
    )


@pytest.fixture(scope="module")
def backend_python() -> Path:
    """Install the locked backend dependencies in the backend's own environment."""
    env = {key: value for key, value in os.environ.items() if key != "VIRTUAL_ENV"}
    subprocess.run(["uv", "sync", "--locked"], cwd=BACKEND, env=env, check=True)
    return BACKEND / ".venv" / "bin" / "python"


@contextmanager
def running_api(python: Path, port: int) -> Iterator[None]:
    # Same command as the documented one; the port comes from the environment.
    process = subprocess.Popen(
        [python, "-m", "fastapi", "run", "app/main.py", "--host", "127.0.0.1"],
        cwd=BACKEND,
        env={**os.environ, "PORT": str(port)},
    )
    try:
        deadline = time.monotonic() + STARTUP_SECONDS
        while True:
            assert process.poll() is None, "the API process stopped during startup"
            try:
                socket.create_connection(("127.0.0.1", port), timeout=1).close()
                break
            except OSError:
                assert time.monotonic() < deadline, "the API did not start in time"
                time.sleep(0.1)
        yield
    finally:
        process.terminate()
        process.wait(timeout=15)


def test_commands_follow_the_api_process_lifecycle(backend_python: Path) -> None:
    port = free_port()

    with running_api(backend_python, port):
        status = run_kwi(port, "status")
        assert (status.returncode, status.stderr) == (0, "")
        assert status.stdout == f"API is live at http://127.0.0.1:{port}\n"

        version = run_kwi(port, "version")
        assert (version.returncode, version.stderr) == (0, "")
        assert version.stdout == "kwi 0.1.0\napi 0.1.0\n"

    for command in ("status", "version"):
        stopped = run_kwi(port, command)
        assert stopped.returncode == 3
        assert "cannot reach" in stopped.stderr
        assert "api " not in stopped.stdout
        assert "live" not in stopped.stdout
