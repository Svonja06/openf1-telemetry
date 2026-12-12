"""Plain-text lap comparison table."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from openf1_telemetry.compare import DriverSummary

HEADERS = ("Driver", "Best", "Average", "Laps", "Gap")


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
    widths = [len(header) for header in HEADERS]
    for cells in body:
        for index, cell in enumerate(cells):
            widths[index] = max(widths[index], len(cell))

    lines = [_format_cells(list(HEADERS), widths)]
    lines.append(_format_cells(["-" * width for width in widths], widths))
    lines.extend(_format_cells(cells, widths) for cells in body)
    return "\n".join(lines)


def render_comparison(session: Mapping[str, Any], rows: Sequence[DriverSummary]) -> str:
    """Render the session heading and comparison table, ending with a newline."""
    return f"{format_session_heading(session)}\n\n{format_table(rows)}\n"


def _format_cells(cells: list[str], widths: list[int]) -> str:
    padded = [
        cell.ljust(widths[index]) if index == 0 else cell.rjust(widths[index])
        for index, cell in enumerate(cells)
    ]
    return "  ".join(padded)
