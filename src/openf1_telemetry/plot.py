"""Lap-time comparison charts. Matplotlib is optional."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openf1_telemetry.compare import is_clean_lap
from openf1_telemetry.errors import OpenF1Error
from openf1_telemetry.table import format_session_heading

MISSING_MATPLOTLIB_MESSAGE = (
    "Plotting needs the optional matplotlib extra. "
    'Install it with: python -m pip install "openf1-telemetry[plot]"'
)

_NO_CLEAN_LAPS = (
    "No clean laps found for this session. "
    "Pit-out laps and laps with no duration are excluded."
)


@dataclass(frozen=True)
class DriverSeries:
    """Clean laps for one driver, ordered by lap number."""

    driver_number: int
    acronym: str
    lap_numbers: tuple[int, ...]
    lap_times: tuple[float, ...]


def format_axis_time(seconds: float, _position: float | None = None) -> str:
    """Format a chart tick as ``m:ss.mmm``."""
    total_ms = int(round(float(seconds) * 1000))
    if total_ms < 0:
        total_ms = 0
    minutes, remainder = divmod(total_ms, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{minutes}:{secs:02d}.{millis:03d}"


def build_lap_series(
    laps: Sequence[Mapping[str, Any]],
    drivers: Sequence[Mapping[str, Any]],
) -> list[DriverSeries]:
    """Clean laps for each selected driver, fastest best-lap first.

    Pit-out laps and laps with a missing or non-positive duration are excluded,
    matching the comparison table. Drivers with no clean laps are omitted.
    """
    acronyms: dict[int, str] = {}
    for driver in drivers:
        raw_number = driver.get("driver_number")
        if raw_number is None:
            continue
        number = int(raw_number)
        acronyms[number] = str(driver.get("name_acronym") or number)

    points: dict[int, list[tuple[int, float]]] = {number: [] for number in acronyms}
    for lap in laps:
        if not is_clean_lap(lap):
            continue
        raw_number = lap.get("driver_number")
        if raw_number is None:
            continue
        number = int(raw_number)
        if number not in acronyms:
            continue
        lap_number = _lap_number(lap.get("lap_number"))
        if lap_number is None:
            continue
        points[number].append((lap_number, float(lap["lap_duration"])))

    series: list[DriverSeries] = []
    for number, acronym in acronyms.items():
        ordered = sorted(points[number], key=lambda item: item[0])
        if not ordered:
            continue
        series.append(
            DriverSeries(
                driver_number=number,
                acronym=acronym,
                lap_numbers=tuple(item[0] for item in ordered),
                lap_times=tuple(item[1] for item in ordered),
            )
        )
    if not series:
        raise OpenF1Error(_NO_CLEAN_LAPS)
    series.sort(key=lambda row: (min(row.lap_times), row.acronym))
    return series


def write_lap_chart(
    path: str | Path,
    session: Mapping[str, Any],
    series: Sequence[DriverSeries],
) -> Path:
    """Write a PNG of lap time versus lap number, one line per driver."""
    if not series:
        raise OpenF1Error(_NO_CLEAN_LAPS)
    destination = Path(path).expanduser()
    if destination.exists() and destination.is_dir():
        raise OpenF1Error(f"Chart path {destination} is a directory.")
    pyplot = _load_pyplot()

    figure, axes = pyplot.subplots(figsize=(10, 5.6), constrained_layout=True)
    try:
        for row in series:
            axes.plot(
                row.lap_numbers,
                row.lap_times,
                marker="o",
                markersize=3.5,
                linewidth=1.6,
                label=row.acronym,
            )
        axes.set_title(format_session_heading(session))
        axes.set_xlabel("Lap")
        axes.set_ylabel("Lap time (m:ss.mmm)")
        axes.yaxis.set_major_formatter(format_axis_time)
        axes.xaxis.get_major_locator().set_params(integer=True)
        axes.grid(True, axis="y", linestyle=":", linewidth=0.7, alpha=0.8)
        axes.legend(framealpha=0.92)
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            figure.savefig(destination, dpi=140, format="png")
        except OSError as exc:
            detail = exc.strerror or str(exc)
            raise OpenF1Error(f"Could not write the chart to {destination}: {detail}") from exc
    finally:
        pyplot.close(figure)
    return destination


def _load_pyplot():
    try:
        import matplotlib

        # Agg writes PNGs without a display. Select it before pyplot is imported.
        matplotlib.use("Agg")
        from matplotlib import pyplot as plt
    except ImportError as exc:
        raise OpenF1Error(MISSING_MATPLOTLIB_MESSAGE) from exc
    return plt


def _lap_number(raw: Any) -> int | None:
    if raw is None or isinstance(raw, bool):
        return None
    try:
        number = int(raw)
    except (TypeError, ValueError):
        return None
    if number <= 0:
        return None
    return number
