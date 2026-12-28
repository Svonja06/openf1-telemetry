"""Join OpenF1 tyre stints with lap times."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from openf1_telemetry.compare import is_clean_lap
from openf1_telemetry.errors import OpenF1Error

KNOWN_COMPOUNDS = {
    "SOFT": "SOFT",
    "MEDIUM": "MEDIUM",
    "HARD": "HARD",
    "INTERMEDIATE": "INTERMEDIATE",
    "INTER": "INTERMEDIATE",
    "WET": "WET",
    "FULL WET": "WET",
    "FULLWET": "WET",
    "WETS": "WET",
}


@dataclass(frozen=True)
class StintSummary:
    driver_number: int
    acronym: str
    stint_number: int
    compound: str
    tyre_age_at_start: int | None
    lap_start: int | None
    lap_end: int | None
    lap_count: int
    timed_laps: int
    best_lap: float | None
    average_lap: float | None


def normalize_compound(value: Any) -> str:
    """Return a canonical compound name, or ``UNKNOWN`` when it is missing."""
    if value is None:
        return "UNKNOWN"
    text = " ".join(str(value).strip().upper().split())
    if not text:
        return "UNKNOWN"
    mapped = KNOWN_COMPOUNDS.get(text) or KNOWN_COMPOUNDS.get(text.replace(" ", ""))
    if mapped is not None:
        return mapped
    return text


def aggregate_stints(
    stints: list[dict[str, Any]],
    laps: list[dict[str, Any]],
    drivers: list[dict[str, Any]],
) -> list[StintSummary]:
    """Summarize each selected driver's stints using clean laps in that range.

    Pit-out laps and laps with a missing, non-numeric, or non-positive duration
    stay in the lap range and the total lap count, and they are left out of
    the timed-lap count, the best lap, and the average. A stint with no clean
    laps is kept, with those times unset.
    """
    acronyms = _acronyms(drivers)
    laps_by_driver = _laps_by_driver(laps, acronyms)
    summaries: list[StintSummary] = []
    for stint in stints:
        if not isinstance(stint, dict):
            continue
        number = _as_int(stint.get("driver_number"))
        stint_number = _as_int(stint.get("stint_number"))
        if number is None or stint_number is None or number not in acronyms:
            continue
        driver_laps = laps_by_driver.get(number, [])
        lap_start = _as_int(stint.get("lap_start"))
        lap_end = _as_int(stint.get("lap_end"))
        if lap_end is None:
            lap_end = _open_stint_end(driver_laps, lap_start)
        in_range = _laps_in_range(driver_laps, lap_start, lap_end)
        timed = [float(lap["lap_duration"]) for lap in in_range if is_clean_lap(lap)]
        summaries.append(
            StintSummary(
                driver_number=number,
                acronym=acronyms[number],
                stint_number=stint_number,
                compound=normalize_compound(stint.get("compound")),
                tyre_age_at_start=_as_int(stint.get("tyre_age_at_start")),
                lap_start=lap_start,
                lap_end=lap_end,
                lap_count=_lap_count(lap_start, lap_end, in_range),
                timed_laps=len(timed),
                best_lap=min(timed) if timed else None,
                average_lap=(sum(timed) / len(timed)) if timed else None,
            )
        )

    if not summaries:
        raise OpenF1Error("No stints found for this session.")
    summaries.sort(key=lambda row: (row.acronym, row.stint_number, row.driver_number))
    return summaries


def format_lap_range(lap_start: int | None, lap_end: int | None) -> str:
    """Format a stint's inclusive lap range."""
    if lap_start is None and lap_end is None:
        return "-"
    if lap_start is None:
        return f"?-{lap_end}"
    if lap_end is None:
        return f"{lap_start}-?"
    return f"{lap_start}-{lap_end}"


def _acronyms(drivers: list[dict[str, Any]]) -> dict[int, str]:
    acronyms: dict[int, str] = {}
    for driver in drivers:
        number = _as_int(driver.get("driver_number"))
        if number is None:
            continue
        acronyms[number] = str(driver.get("name_acronym") or number)
    return acronyms


def _laps_by_driver(
    laps: list[dict[str, Any]],
    acronyms: dict[int, str],
) -> dict[int, list[dict[str, Any]]]:
    grouped: dict[int, list[dict[str, Any]]] = {number: [] for number in acronyms}
    for lap in laps:
        if not isinstance(lap, dict):
            continue
        number = _as_int(lap.get("driver_number"))
        if number is None or number not in acronyms:
            continue
        grouped[number].append(lap)
    return grouped


def _laps_in_range(
    laps: list[dict[str, Any]],
    lap_start: int | None,
    lap_end: int | None,
) -> list[dict[str, Any]]:
    matched: list[dict[str, Any]] = []
    for lap in laps:
        lap_number = _as_int(lap.get("lap_number"))
        if lap_number is None:
            continue
        if lap_start is not None and lap_number < lap_start:
            continue
        if lap_end is not None and lap_number > lap_end:
            continue
        matched.append(lap)
    return matched


def _open_stint_end(laps: list[dict[str, Any]], lap_start: int | None) -> int | None:
    numbers = [
        lap_number
        for lap in laps
        if (lap_number := _as_int(lap.get("lap_number"))) is not None
        and (lap_start is None or lap_number >= lap_start)
    ]
    if not numbers:
        return lap_start
    return max(numbers)


def _lap_count(
    lap_start: int | None,
    lap_end: int | None,
    in_range: list[dict[str, Any]],
) -> int:
    if lap_start is not None and lap_end is not None and lap_end >= lap_start:
        return lap_end - lap_start + 1
    return len(in_range)


def _as_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
