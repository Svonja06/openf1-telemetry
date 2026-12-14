"""Lap-time charts from recorded laps. No network access."""

import builtins

import pytest

from openf1_telemetry.compare import select_drivers
from openf1_telemetry.errors import OpenF1Error
from openf1_telemetry.plot import (
    MISSING_MATPLOTLIB_MESSAGE,
    build_lap_series,
    format_axis_time,
    write_lap_chart,
)


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (74.055, "1:14.055"),
        (60, "1:00.000"),
        (59.999, "0:59.999"),
        (125.5, "2:05.500"),
        (0, "0:00.000"),
    ],
)
def test_format_axis_time(seconds, expected):
    assert format_axis_time(seconds) == expected
    assert format_axis_time(seconds, 0) == expected


def test_series_keeps_clean_laps_in_lap_order(catalog):
    series = build_lap_series(catalog["laps"], catalog["drivers"])
    by_acronym = {row.acronym: row for row in series}

    assert [row.acronym for row in series] == ["VER", "LEC", "HAM"]
    assert "NOR" not in by_acronym

    ver = by_acronym["VER"]
    assert ver.driver_number == 1
    assert ver.lap_numbers == (3, 4)
    assert ver.lap_times == (72.0, 74.0)

    lec = by_acronym["LEC"]
    assert lec.lap_numbers == (1, 2)
    assert lec.lap_times == (73.5, 73.0)

    ham = by_acronym["HAM"]
    assert ham.lap_numbers == (3,)
    assert ham.lap_times == (75.0,)
    assert all(70.0 not in row.lap_times for row in series)


def test_series_sorts_by_lap_number_when_input_is_reversed():
    drivers = [{"driver_number": 1, "name_acronym": "VER"}]
    laps = [
        {"driver_number": 1, "lap_number": 4, "lap_duration": 74.0, "is_pit_out_lap": False},
        {"driver_number": 1, "lap_number": 3, "lap_duration": 72.0, "is_pit_out_lap": False},
        {"driver_number": 1, "lap_number": 2, "lap_duration": 60.0, "is_pit_out_lap": True},
    ]
    series = build_lap_series(laps, drivers)
    assert series[0].lap_numbers == (3, 4)
    assert series[0].lap_times == (72.0, 74.0)


def test_series_follows_the_driver_filter(catalog):
    selected = select_drivers(catalog["drivers"], "LEC,HAM")
    series = build_lap_series(catalog["laps"], selected)
    assert [row.acronym for row in series] == ["LEC", "HAM"]


def test_no_clean_laps_is_an_error(catalog):
    laps = [
        {"driver_number": 1, "lap_number": 1, "lap_duration": 60.0, "is_pit_out_lap": True},
        {"driver_number": 1, "lap_number": 2, "lap_duration": None, "is_pit_out_lap": False},
    ]
    with pytest.raises(OpenF1Error, match="No clean laps"):
        build_lap_series(laps, catalog["drivers"])


def test_write_lap_chart_creates_a_png(catalog, tmp_path):
    session = catalog["sessions"][0]
    series = build_lap_series(catalog["laps"], catalog["drivers"])
    destination = tmp_path / "nested" / "monaco.png"
    written = write_lap_chart(destination, session, series)
    assert written == destination
    payload = destination.read_bytes()
    assert payload.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(payload) > 1000


def test_missing_matplotlib(monkeypatch, catalog, tmp_path):
    series = build_lap_series(catalog["laps"], catalog["drivers"])
    real_import = builtins.__import__

    def blocked(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "matplotlib" or name.startswith("matplotlib."):
            raise ImportError("no matplotlib")
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", blocked)
    destination = tmp_path / "monaco.png"
    with pytest.raises(OpenF1Error, match="matplotlib") as exc:
        write_lap_chart(destination, catalog["sessions"][0], series)
    assert str(exc.value) == MISSING_MATPLOTLIB_MESSAGE
    assert not destination.exists()
