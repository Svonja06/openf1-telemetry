"""Plain-text and Markdown tables for lap comparisons, tyre stints, and pit stops."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from openf1_telemetry.compare import DriverSummary
from openf1_telemetry.pits import PitDriverSummary, PitStop, format_seconds
from openf1_telemetry.stints import StintSummary, format_lap_range

HEADERS = ("Driver", "Best", "Average", "Laps", "Gap")
STINT_HEADERS = (
    "Driver",
    "Stint",
    "Compound",
    "Age",
    "Laps",
    "Count",
    "Timed",
    "Best",
    "Average",
)
PIT_HEADERS = (
    "Driver",
    "Stop",
    "Lap",
    "Pit",
    "Stationary",
    "Note",
)
PIT_SUMMARY_HEADERS = (
    "Driver",
    "Stops",
    "Total",
    "Fastest",
)


def format_lap_time(seconds: float) -> str:
    """Format a lap time as ``m:ss.mmm`` or ``ss.mmm``."""
    total_ms = int(round(float(seconds) * 1000))
    if total_ms < 0:
        total_ms = 0
    minutes, remainder = divmod(total_ms, 60_000)
    secs, millis = divmod(remainder, 1000)
    if minutes:
        return f"{minutes}:{secs:02d}.{millis:03d}"
    return f"{secs}.{millis:03d}"


def format_gap(seconds: float) -> str:
    """Format a gap to the fastest lap. The leader is ``-``."""
    if int(round(float(seconds) * 1000)) <= 0:
        return "-"
    return f"+{format_lap_time(seconds)}"


def format_session_heading(session: Mapping[str, Any]) -> str:
    year = session.get("year")
    place = session.get("country_name") or session.get("location") or "Unknown"
    name = session.get("session_name") or session.get("session_type") or "Session"
    key = session.get("session_key")
    prefix = f"{year} " if year is not None else ""
    return f"{prefix}{place} - {name} (session {key})"


def format_optional_lap_time(seconds: float | None) -> str:
    """Format a lap time, or ``-`` when the stint has no clean timed lap."""
    if seconds is None:
        return "-"
    return format_lap_time(seconds)


def format_table(rows: Sequence[DriverSummary]) -> str:
    body = [
        [
            row.acronym,
            format_lap_time(row.best_lap),
            format_lap_time(row.average_lap),
            str(row.lap_count),
            format_gap(row.gap_to_fastest),
        ]
        for row in rows
    ]
    return _render_plain_table(HEADERS, body)


def format_stint_table(rows: Sequence[StintSummary]) -> str:
    return _render_plain_table(STINT_HEADERS, [_stint_cells(row) for row in rows])


def format_pit_table(rows: Sequence[PitStop]) -> str:
    return _render_plain_table(PIT_HEADERS, [_pit_cells(row) for row in rows])


def format_pit_summary_table(rows: Sequence[PitDriverSummary]) -> str:
    return _render_plain_table(PIT_SUMMARY_HEADERS, [_pit_summary_cells(row) for row in rows])


def format_markdown_table(rows: Sequence[DriverSummary]) -> str:
    body = [
        [
            row.acronym,
            format_lap_time(row.best_lap),
            format_lap_time(row.average_lap),
            str(row.lap_count),
            format_gap(row.gap_to_fastest),
        ]
        for row in rows
    ]
    return _render_markdown_table(HEADERS, body, left_columns=1)


def format_stint_markdown_table(rows: Sequence[StintSummary]) -> str:
    return _render_markdown_table(
        STINT_HEADERS,
        [_stint_cells(row) for row in rows],
        left_columns=3,
    )


def format_pit_markdown_table(rows: Sequence[PitStop]) -> str:
    return _render_markdown_table(
        PIT_HEADERS,
        [_pit_cells(row) for row in rows],
        left_columns=3,
    )


def format_pit_summary_markdown_table(rows: Sequence[PitDriverSummary]) -> str:
    return _render_markdown_table(
        PIT_SUMMARY_HEADERS,
        [_pit_summary_cells(row) for row in rows],
        left_columns=1,
    )


def render_comparison(
    session: Mapping[str, Any],
    rows: Sequence[DriverSummary],
    *,
    markdown: bool = False,
) -> str:
    """Render the session heading and comparison table, ending with a newline."""
    table = format_markdown_table(rows) if markdown else format_table(rows)
    return f"{format_session_heading(session)}\n\n{table}\n"


def render_stints(
    session: Mapping[str, Any],
    rows: Sequence[StintSummary],
    *,
    markdown: bool = False,
) -> str:
    """Render the session heading and tyre-stint table, ending with a newline."""
    table = format_stint_markdown_table(rows) if markdown else format_stint_table(rows)
    return f"{format_session_heading(session)}\n\n{table}\n"


def render_pits(
    session: Mapping[str, Any],
    stops: Sequence[PitStop],
    drivers: Sequence[PitDriverSummary],
    *,
    markdown: bool = False,
) -> str:
    """Render the session heading, pit-stop table, and per-driver totals."""
    if markdown:
        stop_table = format_pit_markdown_table(stops)
        summary_table = format_pit_summary_markdown_table(drivers)
    else:
        stop_table = format_pit_table(stops)
        summary_table = format_pit_summary_table(drivers)
    parts = [format_session_heading(session), ""]
    if stops:
        parts.extend([stop_table, ""])
    parts.extend([summary_table, ""])
    return "\n".join(parts)


def _stint_cells(row: StintSummary) -> list[str]:
    age = "-" if row.tyre_age_at_start is None else str(row.tyre_age_at_start)
    return [
        row.acronym,
        str(row.stint_number),
        row.compound,
        age,
        format_lap_range(row.lap_start, row.lap_end),
        str(row.lap_count),
        str(row.timed_laps),
        format_optional_lap_time(row.best_lap),
        format_optional_lap_time(row.average_lap),
    ]


def _pit_cells(row: PitStop) -> list[str]:
    lap = "-" if row.lap_number is None else str(row.lap_number)
    note = "-" if row.flag is None else row.flag
    return [
        row.acronym,
        str(row.stop_number),
        lap,
        format_seconds(row.pit_duration),
        format_seconds(row.stop_duration),
        note,
    ]


def _pit_summary_cells(row: PitDriverSummary) -> list[str]:
    return [
        row.acronym,
        str(row.stop_count),
        format_seconds(row.total_pit_duration),
        format_seconds(row.fastest_stop),
    ]


def _render_plain_table(headers: Sequence[str], body: Sequence[Sequence[str]]) -> str:
    widths = [len(header) for header in headers]
    for cells in body:
        for index, cell in enumerate(cells):
            widths[index] = max(widths[index], len(cell))

    lines = [_format_cells(list(headers), widths)]
    lines.append(_format_cells(["-" * width for width in widths], widths))
    lines.extend(_format_cells(list(cells), widths) for cells in body)
    return "\n".join(lines)


def _render_markdown_table(
    headers: Sequence[str],
    body: Sequence[Sequence[str]],
    *,
    left_columns: int,
) -> str:
    aligns = ["---" if index < left_columns else "---:" for index in range(len(headers))]
    lines = [
        _markdown_row(headers),
        _markdown_row(aligns),
    ]
    lines.extend(_markdown_row(cells) for cells in body)
    return "\n".join(lines)


def _markdown_row(cells: Sequence[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def _format_cells(cells: list[str], widths: list[int]) -> str:
    padded = [
        cell.ljust(widths[index]) if index == 0 else cell.rjust(widths[index])
        for index, cell in enumerate(cells)
    ]
    return "  ".join(padded)
