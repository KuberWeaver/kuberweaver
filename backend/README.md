
# KuberWeaver Backend

The KuberWeaver backend is built with FastAPI.

## Requirements

- Python 3.13+
- uv

## Installation

```bash
uv sync
```

## Run the development server

```bash
uv run fastapi dev app/main.py
```

The server listens on port 8000 by default. Set `PORT` to use another one:

```bash
PORT=9000 uv run fastapi dev app/main.py
```

The [local process contract](../docs/contracts/local-process.md) describes the settings and endpoints that other tools can rely on.

The API documentation is available at:

http://127.0.0.1:8000/docs

## Health check

```bash
curl http://127.0.0.1:8000/health
```

Expected response:

```json
{
  "status": "ok"
}
```

This only shows that the process answers, not that a database or provider is ready. To check it with the CLI, see the [CLI README](../cli/README.md).

## Run tests

```bash
uv run pytest
```

The PostgreSQL repositories, migration rules and real-database test setup are documented in the [PostgreSQL storage boundary](../docs/storage/postgresql.md). Without `TEST_DATABASE_URL`, the regular suite skips the PostgreSQL integration tests.
