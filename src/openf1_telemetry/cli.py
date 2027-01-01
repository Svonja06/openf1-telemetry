"""Command-line interface for lap-time comparisons."""

from __future__ import annotations

import argparse
import sys
from typing import Any

from openf1_telemetry.client import OpenF1Client
from openf1_telemetry.compare import (
    DriverSummary,
    aggregate_laps,
    limit_fastest,
    load_session_data,
)
from openf1_telemetry.errors import OpenF1Error
from openf1_telemetry.pits import aggregate_pits
from openf1_telemetry.plot import build_lap_series, write_lap_chart
from openf1_telemetry.stints import aggregate_stints
from openf1_telemetry.table import render_comparison, render_pits, render_stints


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="openf1-telemetry",
        description=("Compare Formula 1 lap times for one session using the public OpenF1 API."),
    )
    sub = parser.add_subparsers(dest="command", required=True)
    laps = sub.add_parser(
        "laps",
        help="Print best lap, clean-lap average, lap count, and gap to the fastest.",
    )
    laps.add_argument("--year", type=int, help="Season, for example 2025.")
    laps.add_argument(
        "--country",
        help="Country name as OpenF1 records it, for example Monaco.",
    )
    laps.add_argument(
        "--session",
        dest="session_name",
        help="Session name, for example Race, Qualifying, or Practice 1.",
    )
    laps.add_argument(
        "--session-key",
        type=int,
        help="OpenF1 session key. When set, year, country, and session are ignored.",
    )
    laps.add_argument(
        "--latest",
        action="store_true",
        help=(
            "Use the most recent completed session of --session (default: Race). "
            "Cannot be combined with --session-key, --year, or --country."
        ),
    )
    laps.add_argument(
        "--drivers",
        help="Comma-separated acronyms or car numbers, for example VER,LEC or 1,16.",
    )
    laps.add_argument(
        "--fastest",
        type=int,
        metavar="N",
        help="Show only the N drivers with the fastest best lap.",
    )
    laps.add_argument(
        "--timeout",
        type=float,
        default=20.0,
        help="HTTP timeout in seconds (default: 20).",
    )
    laps.add_argument(
        "--plot",
        metavar="PATH",
        help=(
            "Write a PNG of clean lap time versus lap number to PATH. "
            "Requires the plot extra (matplotlib)."
        ),
    )
    laps.add_argument(
        "--stints",
        action="store_true",
        help=(
            "Print each driver's tyre stints: compound, lap range, "
            "clean-lap count, best lap, and average."
        ),
    )
    laps.add_argument(
        "--pits",
        action="store_true",
        help=(
            "Print each driver's pit stops: lap, pit-lane time, "
            "stationary time, and per-driver totals."
        ),
    )
    laps.add_argument(
        "--markdown",
        action="store_true",
        help="Print the table as Markdown instead of aligned plain text.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command != "laps":
        parser.error(f"unknown command {args.command!r}")
    _validate_laps(parser, args)
    try:
        table = run_laps(args)
    except OpenF1Error as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(table, end="")
    return 0


def run_laps(args: argparse.Namespace, client: OpenF1Client | None = None) -> str:
    if client is None:
        client = OpenF1Client(timeout=args.timeout)
    session, drivers, laps = load_session_data(
        client,
        year=args.year,
        country=args.country,
        session_name=args.session_name,
        session_key=args.session_key,
        drivers=args.drivers,
        latest=args.latest,
    )
    if args.pits:
        key = session.get("session_key")
        numbers = [
            int(driver["driver_number"])
            for driver in drivers
            if driver.get("driver_number") is not None
        ]
        pits = client.get_pits(int(key), driver_numbers=numbers)
        selected = drivers
        if args.fastest is not None:
            rows = limit_fastest(aggregate_laps(laps, drivers), args.fastest)
            selected = _drivers_for_rows(drivers, rows)
            wanted = {
                int(driver["driver_number"])
                for driver in selected
                if driver.get("driver_number") is not None
            }
            pits = [row for row in pits if _pit_driver_number(row) in wanted]
        report = aggregate_pits(pits, selected)
        return render_pits(
            session,
            report.stops,
            report.drivers,
            markdown=args.markdown,
        )
    if args.stints:
        key = session.get("session_key")
        numbers = [
            int(driver["driver_number"])
            for driver in drivers
            if driver.get("driver_number") is not None
        ]
        stints = client.get_stints(int(key), driver_numbers=numbers)
        return render_stints(
            session,
            aggregate_stints(stints, laps, drivers),
            markdown=args.markdown,
        )
    rows = aggregate_laps(laps, drivers)
    if args.fastest is not None:
        rows = limit_fastest(rows, args.fastest)
        drivers = _drivers_for_rows(drivers, rows)
    if args.plot:
        write_lap_chart(args.plot, session, build_lap_series(laps, drivers))
    return render_comparison(session, rows, markdown=args.markdown)


def _pit_driver_number(row: dict[str, Any]) -> int | None:
    raw = row.get("driver_number")
    if raw is None:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _drivers_for_rows(
    drivers: list[dict[str, Any]],
    rows: list[DriverSummary],
) -> list[dict[str, Any]]:
    """Keep the driver records that correspond to the summarized rows."""
    wanted = {row.driver_number for row in rows}
    return [
        driver
        for driver in drivers
        if driver.get("driver_number") is not None and int(driver["driver_number"]) in wanted
    ]


def _validate_laps(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    if args.timeout <= 0:
        parser.error("--timeout must be a positive number of seconds")
    if args.fastest is not None and args.fastest < 1:
        parser.error("--fastest must be a positive integer")
    if args.stints and args.plot:
        parser.error("--stints cannot be combined with --plot")
    if args.stints and args.fastest is not None:
        parser.error("--stints cannot be combined with --fastest")
    if args.pits and args.stints:
        parser.error("--pits cannot be combined with --stints")
    if args.pits and args.plot:
        parser.error("--pits cannot be combined with --plot")
    if args.latest:
        conflicts: list[str] = []
        if args.session_key is not None:
            conflicts.append("--session-key")
        if args.year is not None:
            conflicts.append("--year")
        if args.country:
            conflicts.append("--country")
        if conflicts:
            parser.error("--latest cannot be combined with " + ", ".join(conflicts))
        return
    if args.session_key is not None:
        return
    missing: list[str] = []
    if args.year is None:
        missing.append("--year")
    if not args.country:
        missing.append("--country")
    if not args.session_name:
        missing.append("--session")
    if missing:
        parser.error(
            "laps requires --latest, --session-key, or --year, --country, and --session "
            f"together (missing {', '.join(missing)})"
        )
