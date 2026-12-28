"""Tyre-stint aggregation: compounds, lap joins, and missing data."""

import pytest

from openf1_telemetry.errors import OpenF1Error
from openf1_telemetry.stints import aggregate_stints, format_lap_range, normalize_compound


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("SOFT", "SOFT"),
        ("soft", "SOFT"),
        (" Medium ", "MEDIUM"),
        ("HARD", "HARD"),
        ("INTERMEDIATE", "INTERMEDIATE"),
        ("inter", "INTERMEDIATE"),
        ("WET", "WET"),
        ("full wet", "WET"),
        ("", "UNKNOWN"),
        ("   ", "UNKNOWN"),
        (None, "UNKNOWN"),
        ("C3", "C3"),
    ],
)
def test_normalize_compound(value, expected):
    assert normalize_compound(value) == expected


def test_fixture_stints_join_clean_laps(catalog):
    rows = aggregate_stints(catalog["stints"], catalog["laps"], catalog["drivers"])
    by_key = {(row.acronym, row.stint_number): row for row in rows}

    assert [(row.acronym, row.stint_number) for row in rows] == [
        ("HAM", 1),
        ("LEC", 1),
        ("VER", 1),
        ("VER", 2),
    ]
    assert all(row.driver_number != 99 for row in rows)
    assert "NOR" not in {row.acronym for row in rows}

    ver_open = by_key[("VER", 1)]
    assert ver_open.compound == "SOFT"
    assert ver_open.lap_start == 1
    assert ver_open.lap_end == 2
    assert ver_open.lap_count == 2
    assert ver_open.timed_laps == 0
    assert ver_open.best_lap is None
    assert ver_open.average_lap is None
    assert ver_open.tyre_age_at_start == 0

    ver_race = by_key[("VER", 2)]
    assert ver_race.compound == "MEDIUM"
    assert ver_race.lap_count == 2
    assert ver_race.timed_laps == 2
    assert ver_race.best_lap == 72.0
    assert ver_race.average_lap == 73.0

    lec = by_key[("LEC", 1)]
    assert lec.compound == "MEDIUM"
    assert lec.lap_count == 2
    assert lec.timed_laps == 2
    assert lec.best_lap == 73.0
    assert lec.average_lap == 73.25

    ham = by_key[("HAM", 1)]
    assert ham.compound == "HARD"
    assert ham.tyre_age_at_start == 3
    assert ham.lap_count == 3
    assert ham.timed_laps == 1
    assert ham.best_lap == 75.0
    assert ham.average_lap == 75.0


def test_driver_filter_limits_stints(catalog):
    selected = [driver for driver in catalog["drivers"] if driver["name_acronym"] == "VER"]
    rows = aggregate_stints(catalog["stints"], catalog["laps"], selected)
    assert [(row.acronym, row.stint_number) for row in rows] == [("VER", 1), ("VER", 2)]


def test_missing_and_blank_compounds_are_unknown(catalog):
    stints = [
        {
            "driver_number": 16,
            "stint_number": 1,
            "compound": None,
            "lap_start": 1,
            "lap_end": 1,
            "tyre_age_at_start": 0,
        },
        {
            "driver_number": 16,
            "stint_number": 2,
            "compound": "  ",
            "lap_start": 2,
            "lap_end": 2,
        },
    ]
    rows = aggregate_stints(stints, catalog["laps"], catalog["drivers"])
    assert [row.compound for row in rows] == ["UNKNOWN", "UNKNOWN"]
    assert rows[1].tyre_age_at_start is None


def test_open_stint_uses_the_last_recorded_lap(catalog):
    stints = [
        {
            "driver_number": 1,
            "stint_number": 1,
            "compound": "HARD",
            "lap_start": 3,
            "lap_end": None,
            "tyre_age_at_start": 2,
        }
    ]
    rows = aggregate_stints(stints, catalog["laps"], catalog["drivers"])
    assert len(rows) == 1
    assert rows[0].lap_start == 3
    assert rows[0].lap_end == 4
    assert rows[0].lap_count == 2
    assert rows[0].timed_laps == 2
    assert rows[0].best_lap == 72.0


def test_stint_with_no_matching_laps_does_not_crash(catalog):
    stints = [
        {
            "driver_number": 4,
            "stint_number": 1,
            "compound": "WET",
            "lap_start": 1,
            "lap_end": 5,
            "tyre_age_at_start": 0,
        }
    ]
    rows = aggregate_stints(stints, catalog["laps"], catalog["drivers"])
    assert rows[0].acronym == "NOR"
    assert rows[0].compound == "WET"
    assert rows[0].lap_count == 5
    assert rows[0].timed_laps == 0
    assert rows[0].best_lap is None
    assert rows[0].average_lap is None


def test_empty_stints_are_an_error(catalog):
    with pytest.raises(OpenF1Error, match="No stints found"):
        aggregate_stints([], catalog["laps"], catalog["drivers"])


def test_non_object_stints_are_ignored(catalog):
    with pytest.raises(OpenF1Error, match="No stints found"):
        aggregate_stints(["nope", None], catalog["laps"], catalog["drivers"])


def test_incomplete_stint_rows_are_skipped(catalog):
    stints = [
        {"stint_number": 1, "compound": "SOFT", "lap_start": 1, "lap_end": 2},
        {"driver_number": 16, "compound": "SOFT", "lap_start": 1, "lap_end": 2},
        {
            "driver_number": 16,
            "stint_number": 1,
            "compound": "SOFT",
            "lap_start": 1,
            "lap_end": 2,
            "tyre_age_at_start": 0,
        },
    ]
    rows = aggregate_stints(stints, catalog["laps"], catalog["drivers"])
    assert len(rows) == 1
    assert rows[0].acronym == "LEC"


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        (1, 12, "1-12"),
        (5, 5, "5-5"),
        (None, None, "-"),
        (3, None, "3-?"),
        (None, 8, "?-8"),
    ],
)
def test_format_lap_range(start, end, expected):
    assert format_lap_range(start, end) == expected
