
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

## Run tests

```bash
uv run pytest
```
