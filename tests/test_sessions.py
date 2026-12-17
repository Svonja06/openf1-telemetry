"""Session lookup against recorded OpenF1 session responses."""

from datetime import UTC, datetime

import pytest
import requests

from openf1_telemetry.client import OpenF1Client
from openf1_telemetry.compare import resolve_latest_session, resolve_session
from openf1_telemetry.errors import OpenF1Error
from tests.fakes import FakeResponse, FakeSession, catalog_handler

NOW = datetime(2026, 6, 1, tzinfo=UTC)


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


def test_latest_race_is_the_newest_completed_session():
    sessions = [
        _session(session_key=100, date_end="2024-03-02T15:00:00+00:00", country_name="Bahrain"),
        _session(session_key=200, date_end="2025-05-25T15:00:00+00:00", country_name="Monaco"),
        _session(
            session_key=300,
            session_name="Qualifying",
            date_end="2026-05-01T15:00:00+00:00",
            country_name="Miami",
        ),
        _session(
            session_key=400,
            date_end="2099-12-01T15:00:00+00:00",
            country_name="Abu Dhabi",
        ),
    ]
    client, http = _catalog(sessions)
    session = resolve_latest_session(client, session_name="Race", now=NOW)
    assert session["session_key"] == 200
    assert session["country_name"] == "Monaco"
    assert http.calls[0]["params"] == {"session_name": "Race"}
    assert len(http.calls) == 1


def test_latest_defaults_to_race():
    sessions = [
        _session(session_key=1, session_name="Qualifying", date_end="2026-05-01T15:00:00+00:00"),
        _session(session_key=2, session_name="Race", date_end="2026-05-02T15:00:00+00:00"),
    ]
    client, _http = _catalog(sessions)
    session = resolve_latest_session(client, now=NOW)
    assert session["session_key"] == 2


def test_latest_blank_session_name_defaults_to_race():
    client, http = _catalog([_session(session_key=2)])
    session = resolve_latest_session(client, session_name="  ", now=NOW)
    assert session["session_key"] == 2
    assert http.calls[0]["params"] == {"session_name": "Race"}


def test_latest_session_type_filter():
    sessions = [
        _session(session_key=1, session_name="Race", date_end="2026-05-02T15:00:00+00:00"),
        _session(
            session_key=9,
            session_name="Qualifying",
            date_end="2026-05-01T15:00:00+00:00",
        ),
    ]
    client, _http = _catalog(sessions)
    session = resolve_latest_session(client, session_name="Qualifying", now=NOW)
    assert session["session_key"] == 9


def test_latest_includes_a_session_ending_now_and_skips_a_later_one():
    ending = datetime(2026, 6, 1, 12, 0, tzinfo=UTC)
    sessions = [
        _session(session_key=1, date_end="2026-06-01T12:00:00+00:00"),
        _session(session_key=2, date_end="2026-06-01T12:00:01+00:00", country_name="Spain"),
    ]
    client, _http = _catalog(sessions)
    session = resolve_latest_session(client, session_name="Race", now=ending)
    assert session["session_key"] == 1


def test_latest_tie_keeps_the_higher_session_key():
    sessions = [
        _session(session_key=5, date_end="2026-05-02T15:00:00+00:00", country_name="Miami"),
        _session(session_key=18, date_end="2026-05-02T15:00:00Z", country_name="Imola"),
    ]
    client, _http = _catalog(sessions)
    session = resolve_latest_session(client, session_name="Race", now=NOW)
    assert session["session_key"] == 18


def test_latest_skips_cancelled_and_unreadable_end_times():
    sessions = [
        _session(session_key=1, date_end="2026-05-01T15:00:00+00:00", country_name="Bahrain"),
        _session(
            session_key=2,
            date_end="2026-05-20T15:00:00+00:00",
            country_name="Spain",
            is_cancelled=True,
        ),
        _session(session_key=3, date_end="not-a-date", country_name="Monaco"),
    ]
    client, _http = _catalog(sessions)
    session = resolve_latest_session(client, session_name="Race", now=NOW)
    assert session["session_key"] == 1


def test_latest_no_past_session():
    sessions = [
        _session(session_key=1, date_end="2099-01-01T15:00:00+00:00"),
        _session(session_key=2, session_name="Qualifying", date_end="2020-01-01T15:00:00+00:00"),
    ]
    client, http = _catalog(sessions)
    with pytest.raises(OpenF1Error, match="No completed OpenF1 Race session"):
        resolve_latest_session(client, session_name="Race", now=NOW)
    assert len(http.calls) == 1


def test_latest_no_sessions_at_all():
    client, http = _catalog([])
    with pytest.raises(OpenF1Error, match="No completed OpenF1 Race session"):
        resolve_latest_session(client, session_name="Race", now=NOW)
    assert len(http.calls) == 2
    assert http.calls[1]["params"] == {}


def test_latest_case_insensitive_fallback():
    client, http = _catalog(
        [_session(session_key=9979, date_end="2025-05-25T15:00:00+00:00")]
    )
    session = resolve_latest_session(client, session_name="race", now=NOW)
    assert session["session_key"] == 9979
    assert http.calls[0]["params"] == {"session_name": "race"}
    assert http.calls[1]["params"] == {}


def test_latest_uses_the_current_time_when_now_is_omitted(monkeypatch):
    monkeypatch.setattr(
        "openf1_telemetry.compare._utcnow",
        lambda: datetime(2025, 5, 25, 14, 0, tzinfo=UTC),
    )
    client, _http = _catalog([_session(session_key=9979, date_end="2025-05-25T15:00:00+00:00")])
    with pytest.raises(OpenF1Error, match="No completed"):
        resolve_latest_session(client, session_name="Race")

    monkeypatch.setattr(
        "openf1_telemetry.compare._utcnow",
        lambda: datetime(2025, 5, 25, 15, 0, tzinfo=UTC),
    )
    session = resolve_latest_session(client, session_name="Race")
    assert session["session_key"] == 9979


def test_latest_timeout_is_reported():
    def handler(url, params, timeout):
        raise requests.Timeout("slow")

    with pytest.raises(OpenF1Error, match="timed out"):
        resolve_latest_session(_client(FakeSession(handler)), session_name="Race", now=NOW)


def test_latest_http_error_is_reported():
    def handler(url, params, timeout):
        return FakeResponse("down", status_code=502)

    with pytest.raises(OpenF1Error, match=r"HTTP 502"):
        resolve_latest_session(_client(FakeSession(handler)), session_name="Race", now=NOW)


def test_latest_fallback_http_error_is_reported():
    def handler(url, params, timeout):
        if params.get("session_name"):
            return []
        return FakeResponse("down", status_code=500)

    with pytest.raises(OpenF1Error, match=r"HTTP 500"):
        resolve_latest_session(_client(FakeSession(handler)), session_name="race", now=NOW)


def test_latest_naive_now_is_treated_as_utc():
    client, _http = _catalog([_session(session_key=7, date_end="2026-06-01T11:00:00+00:00")])
    session = resolve_latest_session(
        client,
        session_name="Race",
        now=datetime(2026, 6, 1, 12, 0),
    )
    assert session["session_key"] == 7


def _client(http: FakeSession) -> OpenF1Client:
    return OpenF1Client(session=http, timeout=5)


def _catalog(sessions: list[dict]) -> tuple[OpenF1Client, FakeSession]:
    http = FakeSession(catalog_handler({"sessions": sessions, "drivers": [], "laps": []}))
    return _client(http), http


def _session(
    *,
    session_key: int,
    session_name: str = "Race",
    date_end: str = "2025-05-25T15:00:00+00:00",
    country_name: str = "Monaco",
    is_cancelled: bool = False,
) -> dict:
    return {
        "session_key": session_key,
        "session_name": session_name,
        "session_type": session_name,
        "date_start": "2025-05-25T13:00:00+00:00",
        "date_end": date_end,
        "country_name": country_name,
        "location": country_name,
        "year": 2025,
        "is_cancelled": is_cancelled,
    }
