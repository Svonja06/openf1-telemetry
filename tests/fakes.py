"""HTTP stand-in so tests never call the OpenF1 API."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import requests


class FakeResponse:
    def __init__(self, payload: Any, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            error = requests.HTTPError(f"HTTP {self.status_code}")
            error.response = self
            raise error

    def json(self) -> Any:
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


class FakeSession:
    def __init__(
        self,
        handler: Callable[[str, dict[str, Any], float | None], Any],
    ) -> None:
        self.handler = handler
        self.calls: list[dict[str, Any]] = []

    def get(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> FakeResponse:
        query = dict(params or {})
        self.calls.append({"url": url, "params": query, "timeout": timeout})
        outcome = self.handler(url, query, timeout)
        if isinstance(outcome, Exception):
            raise outcome
        if isinstance(outcome, FakeResponse):
            return outcome
        return FakeResponse(outcome)


def catalog_handler(
    catalog: dict[str, list[dict[str, Any]]],
) -> Callable[[str, dict[str, Any], float | None], Any]:
    """Case-sensitive stand-in for the OpenF1 query parameters used by the CLI."""

    def handler(url: str, params: dict[str, Any], timeout: float | None) -> Any:
        del timeout
        if url.endswith("/sessions"):
            rows = catalog["sessions"]
            if "session_key" in params:
                key = int(params["session_key"])
                return [row for row in rows if row["session_key"] == key]
            matched = rows
            if "year" in params:
                matched = [row for row in matched if row["year"] == int(params["year"])]
            if "country_name" in params:
                matched = [row for row in matched if row["country_name"] == params["country_name"]]
            if "session_name" in params:
                matched = [row for row in matched if row["session_name"] == params["session_name"]]
            return matched
        if url.endswith("/drivers"):
            return catalog["drivers"]
        if url.endswith("/laps"):
            return catalog["laps"]
        if url.endswith("/stints"):
            rows = list(catalog.get("stints", []))
            if "session_key" in params:
                key = int(params["session_key"])
                rows = [row for row in rows if row.get("session_key") == key]
            if "driver_number" in params:
                number = int(params["driver_number"])
                rows = [row for row in rows if row.get("driver_number") == number]
            return rows
        if url.endswith("/pit"):
            rows = list(catalog.get("pits", []))
            if "session_key" in params:
                key = int(params["session_key"])
                rows = [row for row in rows if row.get("session_key") == key]
            if "driver_number" in params:
                number = int(params["driver_number"])
                rows = [row for row in rows if row.get("driver_number") == number]
            return rows
        raise AssertionError(f"unexpected URL {url}")

    return handler
