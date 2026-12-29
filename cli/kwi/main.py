"""Entry point of the kwi command."""

import argparse
import os
import sys
from collections.abc import Sequence
from importlib.metadata import version

from kwi.client import (
    ApiResponseError,
    ApiUnreachable,
    InvalidApiUrl,
    get_text_field,
    normalize_api_url,
)

DEFAULT_API_URL = "http://127.0.0.1:8000"

# Documented in docs/contracts/local-process.md. Code 2 is also argparse's own.
EXIT_OK = 0
EXIT_USAGE = 2
EXIT_UNREACHABLE = 3
EXIT_BAD_RESPONSE = 4


def show_status(api_url: str) -> None:
    status = get_text_field(api_url, "/health", "status")
    if status != "ok":
        raise ApiResponseError(f"the API reported an unexpected status: {status!r}")
    print(f"API is live at {api_url}")


def show_version(api_url: str) -> None:
    print(f"kwi {version('kwi')}", flush=True)
    print(f"api {get_text_field(api_url, '/version', 'version')}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kwi", description="Command-line client for the KuberWeaver API."
    )
    parser.add_argument(
        "--api-url",
        default=os.environ.get("KWI_API_URL") or DEFAULT_API_URL,
        help=f"API base URL (env: KWI_API_URL, default: {DEFAULT_API_URL})",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "status", help="check that the API process answers over HTTP"
    ).set_defaults(run=show_status)
    commands.add_parser(
        "version", help="show the CLI version and the running API version"
    ).set_defaults(run=show_version)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        args.run(normalize_api_url(args.api_url))
    except InvalidApiUrl as error:
        return _fail(error, EXIT_USAGE)
    except ApiUnreachable as error:
        return _fail(error, EXIT_UNREACHABLE)
    except ApiResponseError as error:
        return _fail(error, EXIT_BAD_RESPONSE)
    return EXIT_OK


def _fail(error: Exception, code: int) -> int:
    print(f"kwi: error: {error}", file=sys.stderr)
    return code
