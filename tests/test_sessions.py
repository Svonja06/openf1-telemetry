"""Session lookup against recorded OpenF1 session responses."""

import pytest

from openf1_telemetry.client import OpenF1Client
from openf1_telemetry.compare import resolve_session
from openf1_telemetry.errors import OpenF1Error
from tests.fakes import FakeResponse, FakeSession, catalog_handler


def test_exact_country_and_session_name(client):
    session = resolve_session(
        client,
        year=2025,
        country="Monaco",
        session_name="Race",
        session_key=None,
    )
    assert session["session_key"] == 9979
    assert session["session_name"] == "Race"
    assert session["country_name"] == "Monaco"


def test_exact_query_does_not_scan_the_season(client, http):
    resolve_session(
        client,
        year=2025,
        country="Monaco",
        session_name="Qualifying",
        session_key=None,
    )
    assert len(http.calls) == 1
    assert http.calls[0]["params"] == {
        "year": 2025,
        "country_name": "Monaco",
        "session_name": "Qualifying",
    }


def test_case_insensitive_fallback(catalog):
    http = FakeSession(catalog_handler(catalog))
    client = _client(http)
    session = resolve_session(
        client,
        year=2025,
        country="monaco",
        session_name="race",
        session_key=None,
    )
    assert session["session_key"] == 9979
    assert len(http.calls) == 2
    assert "country_name" not in http.calls[1]["params"]


def test_case_insensitive_fallback_when_exact_query_is_not_found(catalog):
    def handler(url, params, timeout):
        if params.get("country_name") or params.get("session_name"):
            return FakeResponse({"detail": "No results found."}, status_code=404)
        return catalog_handler(catalog)(url, params, timeout)

    session = resolve_session(
        _client(FakeSession(handler)),
        year=2025,
        country="monaco",
        session_name="race",
        session_key=None,
    )
    assert session["session_key"] == 9979


def test_circuit_name_fallback(catalog):
    http = FakeSession(catalog_handler(catalog))
    session = resolve_session(
        _client(http),
        year=2025,
        country="Monte Carlo",
        session_name="Race",
        session_key=None,
    )
    assert session["session_key"] == 9979


def test_session_key_lookup(client):
    session = resolve_session(
        client,
        year=None,
        country=None,
        session_name=None,
        session_key=9975,
    )
    assert session["session_name"] == "Qualifying"


def test_unknown_session_key(client):
    with pytest.raises(OpenF1Error, match="session key 123"):
        resolve_session(
            client,
            year=None,
            country=None,
            session_name=None,
            session_key=123,
        )


def test_no_session_match(client):
    with pytest.raises(OpenF1Error, match="No OpenF1 session matched"):
        resolve_session(
            client,
            year=2025,
            country="Italy",
            session_name="Race",
            session_key=None,
        )


def test_ambiguous_session_lists_keys(catalog):
    race = dict(catalog["sessions"][0])
    other = dict(race)
    other["session_key"] = 9999
    custom = {
        "sessions": [race, other],
        "drivers": [],
        "laps": [],
    }
    with pytest.raises(OpenF1Error, match="Pass --session-key") as exc:
        resolve_session(
            _client(FakeSession(catalog_handler(custom))),
            year=2025,
            country="Monaco",
            session_name="Race",
            session_key=None,
        )
    message = str(exc.value)
    assert "9979" in message
    assert "9999" in message


def test_missing_lookup_fields(client):
    with pytest.raises(OpenF1Error, match="--country"):
        resolve_session(
            client,
            year=2025,
            country=None,
            session_name="Race",
            session_key=None,
        )


def _client(http: FakeSession) -> OpenF1Client:
    return OpenF1Client(session=http, timeout=5)
