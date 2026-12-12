"""Plain-text table formatting."""

import pytest

from openf1_telemetry.compare import DriverSummary, aggregate_laps
from openf1_telemetry.table import format_gap, format_lap_time, render_comparison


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
