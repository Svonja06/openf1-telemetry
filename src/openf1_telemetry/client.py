"""HTTP client for the public OpenF1 API."""

from __future__ import annotations

from typing import Any

import requests

from openf1_telemetry import __version__
from openf1_telemetry.errors import OpenF1Error

DEFAULT_BASE_URL = "https://api.openf1.org/v1"
DEFAULT_TIMEOUT = 20.0
USER_AGENT = f"openf1-telemetry/{__version__}"


class OpenF1Client:
    """GET JSON lists from OpenF1 with a timeout and short failure messages."""

    def __init__(
        self,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
        session: Any | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        if session is None:
            session = requests.Session()
            session.headers["User-Agent"] = USER_AGENT
        self._http = session

    def get(self, path: str, params: dict[str, Any] | None = None) -> list[Any]:
        url = f"{self.base_url}/{path.lstrip('/')}"
        try:
            response = self._http.get(url, params=params, timeout=self.timeout)
            # OpenF1 answers an empty filter with HTTP 404 {"detail": "No results found."}.
            if response.status_code == 404:
                return []
            response.raise_for_status()
        except requests.Timeout as exc:
            raise OpenF1Error(
                "The OpenF1 API timed out. Check your connection and try again."
            ) from exc
        except requests.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else "error"
            raise OpenF1Error(f"The OpenF1 API request failed (HTTP {status}).") from exc
        except requests.RequestException as exc:
            raise OpenF1Error(
                "The OpenF1 API request failed. Check your connection and try again."
            ) from exc

        try:
            payload = response.json()
        except ValueError as exc:
            raise OpenF1Error("The OpenF1 API returned an unreadable response.") from exc
        if not isinstance(payload, list):
            raise OpenF1Error("The OpenF1 API returned an unexpected response.")
        return payload
