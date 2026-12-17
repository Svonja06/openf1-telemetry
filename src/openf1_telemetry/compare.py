"""Resolve one OpenF1 session and aggregate clean lap times."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any

from openf1_telemetry.client import OpenF1Client
from openf1_telemetry.errors import OpenF1Error


@dataclass(frozen=True)
class DriverSummary:
    driver_number: int
    acronym: str
    best_lap: float
    average_lap: float
    lap_count: int
    gap_to_fastest: float


def resolve_session(
    client: OpenF1Client,
    *,
    year: int | None,
    country: str | None,
    session_name: str | None,
    session_key: int | None,
) -> dict[str, Any]:
    """Find one session by key, or by year, country, and session name."""
    if session_key is not None:
        rows = client.get("sessions", {"session_key": session_key})
        if not rows:
            raise OpenF1Error(f"No OpenF1 session found for session key {session_key}.")
        return rows[0]

    year, country, session_name = _require_lookup(year, country, session_name)
    rows = client.get(
        "sessions",
        {"year": year, "country_name": country, "session_name": session_name},
    )
    if len(rows) == 1:
        return rows[0]
    if len(rows) > 1:
        raise _ambiguous(rows, year, country, session_name)

    catalog = client.get("sessions", {"year": year})
    matches = [
        row
        for row in catalog
        if _same(row.get("country_name"), country) and _session_matches(row, session_name)
    ]
    if not matches:
        matches = [
            row
            for row in catalog
            if (
                _same(row.get("location"), country) or _same(row.get("circuit_short_name"), country)
            )
            and _session_matches(row, session_name)
        ]
    if not matches:
        raise OpenF1Error(
            f"No OpenF1 session matched year={year}, country={country!r}, session={session_name!r}."
        )
    if len(matches) > 1:
        raise _ambiguous(matches, year, country, session_name)
    return matches[0]


def resolve_latest_session(
    client: OpenF1Client,
    *,
    session_name: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Return the most recent completed session of one type.

    ``session_name`` defaults to Race. A session is completed when it is not
    cancelled and its ``date_end`` is at or before ``now``. The newest end
    time wins. Equal end times keep the higher session key.

    OpenF1's ``session_key=latest`` value is the current session of any type,
    including one that has not finished, so this filters ``/sessions`` and
    picks the newest past ``date_end`` instead.
    """
    name = (session_name or "").strip() or "Race"
    moment = _as_utc(now if now is not None else _utcnow())
    rows = client.get("sessions", {"session_name": name})
    chosen = _latest_completed(rows, name, moment)
    if chosen is not None:
        return chosen
    if rows:
        raise _no_completed(name)

    # The exact session name missed (for example "race" or "Practice").
    catalog = client.get("sessions")
    chosen = _latest_completed(catalog, name, moment)
    if chosen is None:
        raise _no_completed(name)
    return chosen


def select_drivers(drivers: list[dict[str, Any]], spec: str | None) -> list[dict[str, Any]]:
    """Keep drivers named by acronym or car number. An empty spec keeps everyone."""
    if spec is None or not spec.strip():
        return drivers
    tokens = [part.strip() for part in spec.split(",") if part.strip()]
    if not tokens:
        return drivers

    wanted = {token.casefold() for token in tokens}
    matched: set[str] = set()
    seen: set[int] = set()
    chosen: list[dict[str, Any]] = []
    for driver in drivers:
        acronym = str(driver.get("name_acronym") or "").casefold()
        number = str(driver.get("driver_number") or "").casefold()
        if acronym not in wanted and number not in wanted:
            continue
        if acronym in wanted:
            matched.add(acronym)
        if number in wanted:
            matched.add(number)
        raw_number = driver.get("driver_number")
        if raw_number is None:
            continue
        number_key = int(raw_number)
        if number_key in seen:
            continue
        seen.add(number_key)
        chosen.append(driver)

    missing = wanted - matched
    if missing:
        shown = ", ".join(token for token in tokens if token.casefold() in missing)
        raise OpenF1Error(
            f"Unknown driver(s) for this session: {shown}. "
            "Use a three-letter acronym (VER) or a car number (1)."
        )
    return chosen


def is_clean_lap(lap: dict[str, Any]) -> bool:
    """Return True when a lap counts toward best, average, and lap count.

    Pit-out laps and laps with a missing, non-numeric, or non-positive duration
    are excluded.
    """
    if lap.get("is_pit_out_lap") is True:
        return False
    duration = lap.get("lap_duration")
    if duration is None:
        return False
    try:
        seconds = float(duration)
    except (TypeError, ValueError):
        return False
    return seconds > 0


def aggregate_laps(
    laps: list[dict[str, Any]],
    drivers: list[dict[str, Any]],
) -> list[DriverSummary]:
    """Summarize clean laps for the given drivers, fastest best-lap first."""
    acronyms: dict[int, str] = {}
    for driver in drivers:
        raw_number = driver.get("driver_number")
        if raw_number is None:
            continue
        number = int(raw_number)
        acronyms[number] = str(driver.get("name_acronym") or number)

    durations: dict[int, list[float]] = {}
    for lap in laps:
        if not is_clean_lap(lap):
            continue
        raw_number = lap.get("driver_number")
        if raw_number is None:
            continue
        number = int(raw_number)
        if number not in acronyms:
            continue
        durations.setdefault(number, []).append(float(lap["lap_duration"]))

    if not durations:
        raise OpenF1Error(
            "No clean laps found for this session. "
            "Pit-out laps and laps with no duration are excluded."
        )

    summaries = [
        DriverSummary(
            driver_number=number,
            acronym=acronyms[number],
            best_lap=min(times),
            average_lap=sum(times) / len(times),
            lap_count=len(times),
            gap_to_fastest=0.0,
        )
        for number, times in durations.items()
    ]
    fastest = min(row.best_lap for row in summaries)
    summaries = [replace(row, gap_to_fastest=row.best_lap - fastest) for row in summaries]
    summaries.sort(key=lambda row: (row.best_lap, row.acronym))
    return summaries


def limit_fastest(rows: list[DriverSummary], count: int) -> list[DriverSummary]:
    """Keep the N drivers with the fastest best lap.

    ``rows`` must already be ordered by best lap, then acronym, as
    ``aggregate_laps`` returns them. A tie on the cutoff keeps the earlier
    acronym. A count larger than the field keeps every driver.
    """
    if count < 1:
        raise OpenF1Error("--fastest must be a positive integer.")
    return list(rows[:count])


def load_session_data(
    client: OpenF1Client,
    *,
    year: int | None,
    country: str | None,
    session_name: str | None,
    session_key: int | None,
    drivers: str | None,
    latest: bool = False,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[Any]]:
    """Load one session, the selected drivers, and the raw laps for that session."""
    if latest:
        session = resolve_latest_session(client, session_name=session_name)
    else:
        session = resolve_session(
            client,
            year=year,
            country=country,
            session_name=session_name,
            session_key=session_key,
        )
    key = session.get("session_key")
    if key is None:
        raise OpenF1Error("OpenF1 session is missing a session key.")
    driver_rows = client.get("drivers", {"session_key": key})
    if not driver_rows:
        raise OpenF1Error(f"No drivers found for OpenF1 session {key}.")
    selected = select_drivers(driver_rows, drivers)
    laps = client.get("laps", {"session_key": key})
    return session, selected, laps


def build_comparison(
    client: OpenF1Client,
    *,
    year: int | None,
    country: str | None,
    session_name: str | None,
    session_key: int | None,
    drivers: str | None,
) -> tuple[dict[str, Any], list[DriverSummary]]:
    """Load one session and return its metadata plus per-driver lap summaries."""
    session, selected, laps = load_session_data(
        client,
        year=year,
        country=country,
        session_name=session_name,
        session_key=session_key,
        drivers=drivers,
    )
    return session, aggregate_laps(laps, selected)


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _as_utc(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        return moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC)


def _parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    return _as_utc(parsed)


def _session_key_value(row: dict[str, Any]) -> int:
    raw = row.get("session_key")
    try:
        return int(raw)
    except (TypeError, ValueError):
        return -1


def _latest_completed(
    rows: list[Any],
    session_name: str,
    now: datetime,
) -> dict[str, Any] | None:
    best_end: datetime | None = None
    best_key = -1
    chosen: dict[str, Any] | None = None
    for row in rows:
        if not isinstance(row, dict) or row.get("is_cancelled") is True:
            continue
        if not _session_matches(row, session_name):
            continue
        end = _parse_timestamp(row.get("date_end"))
        if end is None or end > now:
            continue
        key = _session_key_value(row)
        if best_end is None or end > best_end or (end == best_end and key > best_key):
            best_end = end
            best_key = key
            chosen = row
    return chosen


def _no_completed(session_name: str) -> OpenF1Error:
    return OpenF1Error(
        f"No completed OpenF1 {session_name} session found. "
        "A session counts once its end time is in the past."
    )


def _require_lookup(
    year: int | None,
    country: str | None,
    session_name: str | None,
) -> tuple[int, str, str]:
    missing: list[str] = []
    if year is None:
        missing.append("--year")
    if not country or not country.strip():
        missing.append("--country")
    if not session_name or not session_name.strip():
        missing.append("--session")
    if missing or year is None or country is None or session_name is None:
        raise OpenF1Error(
            "Provide --session-key, or all of --year, --country, and --session. "
            f"Missing {', '.join(missing)}."
        )
    return year, country.strip(), session_name.strip()


def _session_matches(row: dict[str, Any], session_name: str) -> bool:
    return _same(row.get("session_name"), session_name) or _same(
        row.get("session_type"), session_name
    )


def _same(left: Any, right: str) -> bool:
    return str(left or "").casefold() == right.casefold()


def _ambiguous(
    rows: list[dict[str, Any]],
    year: int,
    country: str,
    session_name: str,
) -> OpenF1Error:
    lines = [
        (
            f"Several OpenF1 sessions matched year={year}, "
            f"country={country!r}, session={session_name!r}:"
        )
    ]
    for row in rows:
        lines.append(
            f"  {row.get('session_key')}  {row.get('session_name')}  {row.get('date_start', '')}"
        )
    lines.append("Pass --session-key to choose one.")
    return OpenF1Error("\n".join(lines))
