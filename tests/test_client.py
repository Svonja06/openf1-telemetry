"""OpenF1 client failures: timeouts, HTTP errors, and unreadable payloads."""

import pytest
import requests

from openf1_telemetry.client import OpenF1Client
from openf1_telemetry.errors import OpenF1Error
from tests.fakes import FakeResponse, FakeSession


def test_timeout_is_reported():
    def handler(url, params, timeout):
        raise requests.Timeout("timed out")

    client = OpenF1Client(session=FakeSession(handler), timeout=3)
    with pytest.raises(OpenF1Error, match="timed out"):
        client.get("sessions", {"session_key": 1})


def test_timeout_is_forwarded():
    seen = {}

    def handler(url, params, timeout):
        seen["timeout"] = timeout
        seen["url"] = url
        return []

    client = OpenF1Client(session=FakeSession(handler), timeout=3)
    assert client.get("laps", {"session_key": 9979}) == []
    assert seen["timeout"] == 3
    assert seen["url"] == "https://api.openf1.org/v1/laps"


def test_not_found_is_an_empty_result():
    def handler(url, params, timeout):
        return FakeResponse({"detail": "No results found."}, status_code=404)

    client = OpenF1Client(session=FakeSession(handler))
    assert client.get("sessions", {"year": 1999}) == []


def test_http_error_is_reported():
    def handler(url, params, timeout):
        return FakeResponse({"detail": "nope"}, status_code=503)

    client = OpenF1Client(session=FakeSession(handler))
    with pytest.raises(OpenF1Error, match=r"request failed \(HTTP 503\)"):
        client.get("sessions", {"year": 2025})


def test_connection_error_is_reported():
    def handler(url, params, timeout):
        raise requests.ConnectionError("dns failed")

    client = OpenF1Client(session=FakeSession(handler))
    with pytest.raises(OpenF1Error, match="request failed"):
        client.get("drivers", {"session_key": 1})


def test_unreadable_json_is_reported():
    def handler(url, params, timeout):
        return FakeResponse(ValueError("not json"))

    client = OpenF1Client(session=FakeSession(handler))
    with pytest.raises(OpenF1Error, match="unreadable"):
        client.get("sessions")


def test_unexpected_payload_is_reported():
    def handler(url, params, timeout):
        return {"detail": "nope"}

    client = OpenF1Client(session=FakeSession(handler))
    with pytest.raises(OpenF1Error, match="unexpected"):
        client.get("sessions")
