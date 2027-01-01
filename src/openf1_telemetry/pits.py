"""Summarize OpenF1 pit-lane stops for one session."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# Pit-lane times at or above this are treated as red-flag or garage time.
EXCLUDED_PIT_DURATION = 120.0


@dataclass(frozen=True)
class PitStop:
    driver_number: int
    acronym: str
    stop_number: int
    lap_number: int | None
    pit_duration: float | None
    stop_duration: float | None
    excluded: bool
    flag: str | None


@dataclass(frozen=True)
class PitDriverSummary:
    driver_number: int
    acronym: str
    stop_count: int
    total_pit_duration: float | None
    fastest_stop: float | None


@dataclass(frozen=True)
class PitReport:
    stops: tuple[PitStop, ...]
    drivers: tuple[PitDriverSummary, ...]


def aggregate_pits(
    pits: list[dict[str, Any]],
    drivers: list[dict[str, Any]],
) -> PitReport:
    """Group pit stops by selected driver and compute totals.

    Every selected driver is listed, including those with no stops. A missing
    pit-lane time, and a pit-lane time of 120 seconds or more, stay on the
    stop list and are left out of that driver's total and fastest stop.
    """
    acronyms = _acronyms(drivers)
    grouped: dict[int, list[dict[str, Any]]] = {number: [] for number in acronyms}
    for row in pits:
        if not isinstance(row, dict):
            continue
        number = _as_int(row.get("driver_number"))
        if number is None or number not in acronyms:
            continue
        grouped[number].append(row)

    stops: list[PitStop] = []
    summaries: list[PitDriverSummary] = []
    for number, acronym in acronyms.items():
        ordered = sorted(grouped[number], key=_stop_sort_key)
        driver_stops: list[PitStop] = []
        counted: list[float] = []
        for index, row in enumerate(ordered, start=1):
            pit_duration = _pit_lane_seconds(row)
            excluded, flag = _exclusion(pit_duration)
            stop = PitStop(
                driver_number=number,
                acronym=acronym,
                stop_number=index,
                lap_number=_as_int(row.get("lap_number")),
                pit_duration=pit_duration,
                stop_duration=_as_float(row.get("stop_duration")),
                excluded=excluded,
                flag=flag,
            )
            driver_stops.append(stop)
            if not excluded and pit_duration is not None:
                counted.append(pit_duration)
        stops.extend(driver_stops)
        summaries.append(
            PitDriverSummary(
                driver_number=number,
                acronym=acronym,
                stop_count=len(driver_stops),
                total_pit_duration=sum(counted) if counted else None,
                fastest_stop=min(counted) if counted else None,
            )
        )

    stops.sort(key=lambda row: (row.acronym, row.stop_number, row.driver_number))
    summaries.sort(key=lambda row: (row.acronym, row.driver_number))
    return PitReport(stops=tuple(stops), drivers=tuple(summaries))


def format_seconds(seconds: float | None) -> str:
    """Format a pit time to one decimal second, or ``-`` when it is missing."""
    if seconds is None:
        return "-"
    return f"{float(seconds):.1f}"


def _exclusion(pit_duration: float | None) -> tuple[bool, str | None]:
    if pit_duration is None:
        return True, "missing"
    if pit_duration >= EXCLUDED_PIT_DURATION:
        return True, "excluded"
    return False, None


def _pit_lane_seconds(row: dict[str, Any]) -> float | None:
    """Return pit-lane time from ``pit_duration``, then ``lane_duration``."""
    duration = _as_float(row.get("pit_duration"))
    if duration is not None:
        return duration
    return _as_float(row.get("lane_duration"))


def _stop_sort_key(row: dict[str, Any]) -> tuple[int, int, str]:
    lap = _as_int(row.get("lap_number"))
    date = row.get("date")
    date_text = date if isinstance(date, str) else ""
    # Missing lap numbers sort after numbered laps, then by timestamp.
    return (1 if lap is None else 0, lap if lap is not None else 0, date_text)


def _acronyms(drivers: list[dict[str, Any]]) -> dict[int, str]:
    acronyms: dict[int, str] = {}
    for driver in drivers:
        number = _as_int(driver.get("driver_number"))
        if number is None:
            continue
        acronyms[number] = str(driver.get("name_acronym") or number)
    return acronyms


def _as_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
