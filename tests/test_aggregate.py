"""Lap aggregation. Pit-out laps and null durations are excluded."""

import pytest

from openf1_telemetry.compare import aggregate_laps, is_clean_lap, limit_fastest, select_drivers
from openf1_telemetry.errors import OpenF1Error


@pytest.mark.parametrize(
    ("lap", "expected"),
    [
        ({"lap_duration": 72.0, "is_pit_out_lap": False}, True),
        ({"lap_duration": 60.0, "is_pit_out_lap": True}, False),
        ({"lap_duration": None, "is_pit_out_lap": False}, False),
        ({"is_pit_out_lap": False}, False),
        ({"lap_duration": 0, "is_pit_out_lap": False}, False),
        ({"lap_duration": -1, "is_pit_out_lap": False}, False),
        ({"lap_duration": "nope", "is_pit_out_lap": False}, False),
        ({"lap_duration": 71.5}, True),
    ],
)
def test_is_clean_lap(lap, expected):
    assert is_clean_lap(lap) is expected


def test_pit_out_and_null_laps_are_excluded(catalog):
    rows = aggregate_laps(catalog["laps"], catalog["drivers"])
    by_acronym = {row.acronym: row for row in rows}

    assert list(by_acronym) == ["VER", "LEC", "HAM"]
    assert "NOR" not in by_acronym

    ver = by_acronym["VER"]
    assert ver.best_lap == 72.0
    assert ver.average_lap == 73.0
    assert ver.lap_count == 2
    assert ver.gap_to_fastest == 0

    lec = by_acronym["LEC"]
    assert lec.best_lap == 73.0
    assert lec.average_lap == 73.25
    assert lec.lap_count == 2
    assert lec.gap_to_fastest == 1.0

    ham = by_acronym["HAM"]
    assert ham.best_lap == 75.0
    assert ham.average_lap == 75.0
    assert ham.lap_count == 1
    assert ham.gap_to_fastest == 3.0


def test_unknown_driver_number_does_not_set_the_fastest_lap(catalog):
    rows = aggregate_laps(catalog["laps"], catalog["drivers"])
    assert rows[0].acronym == "VER"
    assert rows[0].best_lap == 72.0
    assert all(row.driver_number != 99 for row in rows)


def test_driver_filter_limits_the_gap(catalog):
    selected = select_drivers(catalog["drivers"], "LEC,HAM")
    rows = aggregate_laps(catalog["laps"], selected)
    assert [row.acronym for row in rows] == ["LEC", "HAM"]
    assert rows[0].gap_to_fastest == 0
    assert rows[1].gap_to_fastest == 2.0


def test_select_drivers_by_acronym_or_number(catalog):
    chosen = select_drivers(catalog["drivers"], "ver, 16")
    assert [driver["name_acronym"] for driver in chosen] == ["VER", "LEC"]


def test_unknown_driver_is_an_error(catalog):
    with pytest.raises(OpenF1Error, match="SAI"):
        select_drivers(catalog["drivers"], "VER,SAI")


def test_empty_driver_filter_keeps_the_field(catalog):
    assert select_drivers(catalog["drivers"], None) == catalog["drivers"]
    assert select_drivers(catalog["drivers"], "  ") == catalog["drivers"]


def test_ties_sort_by_acronym():
    drivers = [
        {"driver_number": 1, "name_acronym": "VER"},
        {"driver_number": 4, "name_acronym": "NOR"},
    ]
    laps = [
        {"driver_number": 1, "lap_duration": 80.0, "is_pit_out_lap": False},
        {"driver_number": 4, "lap_duration": 80.0, "is_pit_out_lap": False},
    ]
    rows = aggregate_laps(laps, drivers)
    assert [row.acronym for row in rows] == ["NOR", "VER"]
    assert rows[0].gap_to_fastest == 0
    assert rows[1].gap_to_fastest == 0


def test_limit_fastest_orders_and_breaks_ties_by_acronym():
    drivers = [
        {"driver_number": 1, "name_acronym": "VER"},
        {"driver_number": 4, "name_acronym": "NOR"},
        {"driver_number": 16, "name_acronym": "LEC"},
        {"driver_number": 44, "name_acronym": "HAM"},
        {"driver_number": 63, "name_acronym": "RUS"},
        {"driver_number": 81, "name_acronym": "PIA"},
    ]
    laps = [
        {"driver_number": 1, "lap_duration": 80.0, "is_pit_out_lap": False},
        {"driver_number": 4, "lap_duration": 79.0, "is_pit_out_lap": False},
        {"driver_number": 16, "lap_duration": 81.0, "is_pit_out_lap": False},
        {"driver_number": 44, "lap_duration": 81.0, "is_pit_out_lap": False},
        {"driver_number": 63, "lap_duration": 82.0, "is_pit_out_lap": False},
        {"driver_number": 81, "lap_duration": 83.0, "is_pit_out_lap": False},
    ]
    rows = aggregate_laps(laps, drivers)
    assert [row.acronym for row in rows] == ["NOR", "VER", "HAM", "LEC", "RUS", "PIA"]

    top_three = limit_fastest(rows, 3)
    assert [row.acronym for row in top_three] == ["NOR", "VER", "HAM"]
    assert top_three[0].gap_to_fastest == 0
    assert top_three[1].gap_to_fastest == 1.0
    assert top_three[2].gap_to_fastest == 2.0
    assert [row.acronym for row in limit_fastest(rows, 4)] == ["NOR", "VER", "HAM", "LEC"]
    assert limit_fastest(rows, 100) == rows


def test_limit_fastest_rejects_a_non_positive_count():
    with pytest.raises(OpenF1Error, match="--fastest"):
        limit_fastest([], 0)


def test_no_clean_laps(catalog):
    laps = [
        {"driver_number": 1, "lap_duration": 60.0, "is_pit_out_lap": True},
        {"driver_number": 1, "lap_duration": None, "is_pit_out_lap": False},
    ]
    with pytest.raises(OpenF1Error, match="No clean laps"):
        aggregate_laps(laps, catalog["drivers"])
