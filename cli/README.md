# KuberWeaver CLI

`kwi` is the command-line client for the KuberWeaver API. It only sends HTTP requests to the API and never contacts an infrastructure provider.

It currently checks that the API is running and shows versions. Requesting deployments is not available yet.

## Requirements

- Python 3.13+
- uv

## Installation

From the `cli/` directory:

```bash
uv sync
```

## Usage

Start the API as described in the [backend README](../backend/README.md), then run:

```bash
uv run kwi status
uv run kwi version
```

Expected output:

```text
API is live at http://127.0.0.1:8000
```

```text
kwi 0.1.0
api 0.1.0
```

To use another address, set `KWI_API_URL` or pass `--api-url` before the command:

```bash
KWI_API_URL=http://127.0.0.1:9000 uv run kwi status
uv run kwi --api-url http://127.0.0.1:9000 status
```

Results go to standard output and errors to standard error. The exit codes are listed in the [local process contract](../docs/contracts/local-process.md).

## Run tests

```bash
uv run pytest
```

The tests start the real API from `../backend` on a free port, so `uv` must be on the `PATH`. They run on Linux and macOS.
