# Local process contract

How to start the API and check it with `kwi`. Packaging (#29) and CI (#6) can rely on the commands, settings and exit codes below.

## API process

From `backend/`:

```bash
uv sync --locked
uv run fastapi run app/main.py --host 127.0.0.1
```

| Setting | How to set it | Default |
| --- | --- | --- |
| Listen port | `PORT` environment variable or `--port` | `8000` |
| Listen address | `--host` | `0.0.0.0` with `fastapi run`, `127.0.0.1` with `fastapi dev` |

`PORT` is read by the `fastapi` command. When starting `uvicorn` directly, pass `--port` instead.

| Endpoint | Response | Meaning |
| --- | --- | --- |
| `GET /health` | `200 {"status": "ok"}` | Liveness: the process answers HTTP requests. |
| `GET /version` | `200 {"version": "0.1.0"}` | Version of the running API. |

Liveness is not readiness. Neither endpoint checks a database or a provider.

## `kwi` process

From `cli/`:

```bash
uv sync --locked
uv run kwi status
uv run kwi version
```

| Setting | How to set it | Default |
| --- | --- | --- |
| API base URL | `--api-url`, otherwise `KWI_API_URL` | `http://127.0.0.1:8000` |

The base URL may include a path prefix, for example `http://127.0.0.1:8080/api` behind a reverse proxy. It must not contain credentials. Each network operation times out after 5 seconds.

| Exit code | Meaning |
| --- | --- |
| `0` | The API answered as expected. |
| `2` | Invalid command, option or API URL. No request was sent. |
| `3` | The API is unreachable: connection refused, unknown host or timeout. |
| `4` | A server answered, but with an HTTP error or an unexpected response. |

Results go to standard output and errors to standard error. `kwi version` prints the CLI version even when the API cannot be reached, but still exits with a nonzero code.
