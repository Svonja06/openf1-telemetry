"""Plain-text table formatting."""

import pytest

from openf1_telemetry.compare import DriverSummary, aggregate_laps
from openf1_telemetry.pits import aggregate_pits
from openf1_telemetry.stints import aggregate_stints
from openf1_telemetry.table import (
    format_gap,
    format_lap_time,
    format_optional_lap_time,
    render_comparison,
    render_pits,
    render_stints,
)


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (0.001, "0.001"),
        (59.999, "59.999"),
        (60, "1:00.000"),
        (60.001, "1:00.001"),
        (71.345, "1:11.345"),
        (125.5, "2:05.500"),
    ],
)
def test_format_lap_time(seconds, expected):
    assert format_lap_time(seconds) == expected


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (0, "-"),
        (0.0004, "-"),
        (1, "+1.000"),
        (61.25, "+1:01.250"),
    ],
)
def test_format_gap(seconds, expected):
    assert format_gap(seconds) == expected


def test_table_lists_clean_lap_comparison(catalog):
    session = catalog["sessions"][0]
    rows = aggregate_laps(catalog["laps"], catalog["drivers"])
    assert render_comparison(session, rows) == (
        "2025 Monaco - Race (session 9979)\n"
        "\n"
        "Driver      Best   Average  Laps     Gap\n"
        "------  --------  --------  ----  ------\n"
        "VER     1:12.000  1:13.000     2       -\n"
        "LEC     1:13.000  1:13.250     2  +1.000\n"
        "HAM     1:15.000  1:15.000     1  +3.000\n"
    )


def test_heading_and_leader_gap():
    text = render_comparison(
        {
            "year": 2025,
            "country_name": "Monaco",
            "session_name": "Race",
            "session_key": 9979,
        },
        [DriverSummary(1, "VER", 72.0, 73.0, 2, 0.0)],
    )
    lines = text.splitlines()
    assert lines[0] == "2025 Monaco - Race (session 9979)"
    assert lines[2].split() == ["Driver", "Best", "Average", "Laps", "Gap"]
    assert lines[-1].endswith("-")
    assert "1:12.000" in lines[-1]


def test_optional_lap_time_uses_a_dash_when_missing():
    assert format_optional_lap_time(None) == "-"
    assert format_optional_lap_time(72.0) == "1:12.000"


def test_stint_table_lists_range_and_clean_laps(catalog):
    session = catalog["sessions"][0]
    rows = aggregate_stints(catalog["stints"], catalog["laps"], catalog["drivers"])
    text = render_stints(session, rows)
    assert text.startswith("2025 Monaco - Race (session 9979)\n\n")
    lines = text.splitlines()
    assert lines[2].split() == [
        "Driver",
        "Stint",
        "Compound",
        "Age",
        "Laps",
        "Count",
        "Timed",
        "Best",
        "Average",
    ]
    assert "VER" in text
    assert "SOFT" in text
    assert "MEDIUM" in text
    assert "HARD" in text
    ver_open = next(line for line in lines if line.startswith("VER") and "SOFT" in line)
    assert ver_open.split()[-3:] == ["0", "-", "-"]
    ver_race = next(line for line in lines if line.startswith("VER") and "MEDIUM" in line)
    assert "1:12.000" in ver_race
    assert "1:13.000" in ver_race


def test_markdown_comparison_table(catalog):
    session = catalog["sessions"][0]
    rows = aggregate_laps(catalog["laps"], catalog["drivers"])
    text = render_comparison(session, rows, markdown=True)
    assert text == (
        "2025 Monaco - Race (session 9979)\n"
        "\n"
        "| Driver | Best | Average | Laps | Gap |\n"
        "| --- | ---: | ---: | ---: | ---: |\n"
        "| VER | 1:12.000 | 1:13.000 | 2 | - |\n"
        "| LEC | 1:13.000 | 1:13.250 | 2 | +1.000 |\n"
        "| HAM | 1:15.000 | 1:15.000 | 1 | +3.000 |\n"
    )


def test_markdown_stint_table(catalog):
    session = catalog["sessions"][0]
    selected = [driver for driver in catalog["drivers"] if driver["name_acronym"] in {"VER", "LEC"}]
    stints = [row for row in catalog["stints"] if row["driver_number"] in {1, 16}]
    rows = aggregate_stints(stints, catalog["laps"], selected)
    text = render_stints(session, rows, markdown=True)
    assert "| Driver | Stint | Compound | Age | Laps | Count | Timed | Best | Average |" in text
    assert "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |" in text
    assert "| VER | 1 | SOFT | 0 | 1-2 | 2 | 0 | - | - |" in text
    assert "| VER | 2 | MEDIUM | 0 | 3-4 | 2 | 2 | 1:12.000 | 1:13.000 |" in text
    assert "| LEC | 1 | MEDIUM | 0 | 1-2 | 2 | 2 | 1:13.000 | 1:13.250 |" in text
    assert "HAM" not in text


def test_pit_table_lists_stops_and_driver_totals(catalog):
    session = catalog["sessions"][0]
    report = aggregate_pits(catalog["pits"], catalog["drivers"])
    text = render_pits(session, report.stops, report.drivers)
    assert text.startswith("2025 Monaco - Race (session 9979)\n\n")
    lines = text.splitlines()
    assert lines[2].split() == ["Driver", "Stop", "Lap", "Pit", "Stationary", "Note"]
    assert "VER" in text
    assert "22.4" in text
    assert "missing" in text
    assert "excluded" in text
    nor = next(line for line in lines if line.startswith("NOR"))
    assert nor.split()[1] == "0"
    ham_total = [line for line in lines if line.startswith("HAM")][-1]
    assert ham_total.split()[1:] == ["2", "24.0", "24.0"]


def test_markdown_pit_table(catalog):
    session = catalog["sessions"][0]
    selected = [driver for driver in catalog["drivers"] if driver["name_acronym"] in {"VER", "NOR"}]
    pits = [row for row in catalog["pits"] if row["driver_number"] in {1, 4}]
    report = aggregate_pits(pits, selected)
    text = render_pits(session, report.stops, report.drivers, markdown=True)
    assert "| Driver | Stop | Lap | Pit | Stationary | Note |" in text
    assert "| VER | 1 | 12 | 22.4 | 2.3 | - |" in text
    assert "| VER | 2 | 40 | 21.8 | 2.1 | - |" in text
    assert "| Driver | Stops | Total | Fastest |" in text
    assert "| NOR | 0 | - | - |" in text
    assert "| VER | 2 | 44.2 | 21.8 |" in text
    assert "HAM" not in text
