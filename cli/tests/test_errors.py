"""Error paths, using a local stub server for answers the real API never gives."""

import socket
import threading
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from kwi import client
from kwi.main import main

StartStub = Callable[[int, bytes], tuple[str, list[str]]]


@pytest.fixture
def start_stub() -> Iterator[StartStub]:
    servers: list[HTTPServer] = []

    def start(status: int, body: bytes) -> tuple[str, list[str]]:
        requests: list[str] = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                requests.append(self.path)
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args: object) -> None:
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        servers.append(server)
        threading.Thread(target=server.serve_forever, args=(0.01,)).start()
        return f"http://127.0.0.1:{server.server_port}", requests

    yield start

    for server in servers:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("command", ["status", "version"])
@pytest.mark.parametrize(
    ("status", "body"),
    [
        (500, b'{"status": "ok", "version": "0.1.0"}'),
        (404, b'{"detail": "Not Found"}'),
        (200, b"<html>another service</html>"),
        (200, b"\xff\xfe\xfd"),
        (200, b'["ok"]'),
        (200, b"{}"),
        (200, b'{"status": 1, "version": null}'),
    ],
)
def test_unexpected_response_exits_4(
    start_stub: StartStub,
    capsys: pytest.CaptureFixture[str],
    command: str,
    status: int,
    body: bytes,
) -> None:
    url, _ = start_stub(status, body)

    assert main(["--api-url", url, command]) == 4
    assert capsys.readouterr().err.startswith("kwi: error: ")


def test_status_other_than_ok_exits_4(start_stub: StartStub) -> None:
    url, _ = start_stub(200, b'{"status": "degraded"}')

    assert main(["--api-url", url, "status"]) == 4


def test_api_that_never_answers_exits_3(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(client, "TIMEOUT_SECONDS", 0.2)
    with socket.create_server(("127.0.0.1", 0)) as silent:
        url = f"http://127.0.0.1:{silent.getsockname()[1]}"
        assert main(["--api-url", url, "status"]) == 3
    assert "timed out" in capsys.readouterr().err


def test_option_overrides_environment_and_keeps_path_prefix(
    start_stub: StartStub, monkeypatch: pytest.MonkeyPatch
) -> None:
    ignored_url, ignored_requests = start_stub(500, b"")
    url, requests = start_stub(200, b'{"status": "ok"}')
    monkeypatch.setenv("KWI_API_URL", ignored_url)

    assert main(["--api-url", f"{url}/api/", "status"]) == 0
    assert requests == ["/api/health"]
    assert ignored_requests == []


@pytest.mark.parametrize(
    "url",
    [
        "127.0.0.1:8000",
        "file:///etc/hosts",
        "http://",
        "http://127.0.0.1:port",
        "http://[::1",
        "http://127.0.0.1:8000/?a=b",
        "http://127.0.0.1:8000/a b",
        "http://operator:hunter2@127.0.0.1:8000",
    ],
)
def test_invalid_api_url_exits_2_without_repeating_it(
    capsys: pytest.CaptureFixture[str], url: str
) -> None:
    assert main(["--api-url", url, "status"]) == 2
    error = capsys.readouterr().err
    assert error.startswith("kwi: error: ")
    assert "hunter2" not in error


@pytest.mark.parametrize("arguments", [[], ["unknown"]])
def test_missing_or_unknown_command_exits_2(arguments: list[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(arguments)
    assert exit_info.value.code == 2
