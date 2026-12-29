"""HTTP access to the KuberWeaver API. The CLI talks to nothing else."""

import http.client
import json
import urllib.error
import urllib.request
from urllib.parse import urlsplit

TIMEOUT_SECONDS = 5.0


class InvalidApiUrl(ValueError):
    """The configured API URL cannot be used."""


class ApiUnreachable(Exception):
    """No HTTP response was received from the API."""


class ApiResponseError(Exception):
    """The server answered, but not with the expected response."""


def normalize_api_url(value: str) -> str:
    """Validate the API base URL. It may carry a path prefix such as /api."""
    try:
        parts = urlsplit(value)
        parts.port  # Raises ValueError when the port is not valid.
    except ValueError as error:
        raise InvalidApiUrl("the API URL is malformed") from error

    # Messages never repeat the URL here, because it may contain credentials.
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise InvalidApiUrl("the API URL must look like http://host:port")
    if parts.username is not None or parts.password is not None:
        raise InvalidApiUrl("the API URL must not contain credentials")
    if parts.query or parts.fragment:
        raise InvalidApiUrl("the API URL must not contain a query or fragment")
    if any(char.isspace() or not char.isprintable() for char in value):
        raise InvalidApiUrl("the API URL must not contain whitespace")
    return value.rstrip("/")


def get_text_field(api_url: str, path: str, field: str) -> str:
    """GET a JSON object from the API and return one of its text fields."""
    url = f"{api_url}{path}"
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            body = response.read()
    except urllib.error.HTTPError as error:
        error.close()
        raise ApiResponseError(f"{url} returned HTTP {error.code}") from error
    except urllib.error.URLError as error:
        raise ApiUnreachable(f"cannot reach {url}: {error.reason}") from error
    except (OSError, http.client.HTTPException) as error:
        reason = str(error) or type(error).__name__
        raise ApiUnreachable(f"cannot reach {url}: {reason}") from error

    try:
        payload = json.loads(body)
    except ValueError as error:
        raise ApiResponseError(f"{url} did not return JSON") from error

    value = payload.get(field) if isinstance(payload, dict) else None
    if not isinstance(value, str):
        raise ApiResponseError(f"{url} did not return the expected '{field}' field")
    return value
