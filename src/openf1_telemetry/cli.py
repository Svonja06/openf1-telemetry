"""Command-line interface for lap-time comparisons."""

from __future__ import annotations

import argparse
import sys

from openf1_telemetry.client import OpenF1Client
from openf1_telemetry.compare import aggregate_laps, load_session_data
from openf1_telemetry.errors import OpenF1Error
from openf1_telemetry.plot import build_lap_series, write_lap_chart
from openf1_telemetry.table import render_comparison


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
        "--drivers",
        help="Comma-separated acronyms or car numbers, for example VER,LEC or 1,16.",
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
    )
    rows = aggregate_laps(laps, drivers)
    if args.plot:
        write_lap_chart(args.plot, session, build_lap_series(laps, drivers))
    return render_comparison(session, rows)


def _validate_laps(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    if args.timeout <= 0:
        parser.error("--timeout must be a positive number of seconds")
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
            "laps requires --session-key, or --year, --country, and --session "
            f"together (missing {', '.join(missing)})"
        )
