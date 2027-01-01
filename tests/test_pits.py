"""Pit-stop aggregation: totals, missing times, and excluded durations."""

from openf1_telemetry.pits import aggregate_pits, format_seconds


def test_fixture_pits_summarize_each_driver(catalog):
    report = aggregate_pits(catalog["pits"], catalog["drivers"])
    by_acronym = {row.acronym: row for row in report.drivers}

    assert [row.acronym for row in report.drivers] == ["HAM", "LEC", "NOR", "VER"]
    assert all(row.driver_number != 99 for row in report.stops)
    assert [(row.acronym, row.stop_number) for row in report.stops] == [
        ("HAM", 1),
        ("HAM", 2),
        ("LEC", 1),
        ("LEC", 2),
        ("VER", 1),
        ("VER", 2),
    ]

    ver = by_acronym["VER"]
    assert ver.stop_count == 2
    assert ver.total_pit_duration == 44.2
    assert ver.fastest_stop == 21.8

    lec = by_acronym["LEC"]
    assert lec.stop_count == 2
    assert lec.total_pit_duration == 23.15
    assert lec.fastest_stop == 23.15
    missing = next(stop for stop in report.stops if stop.acronym == "LEC" and stop.stop_number == 2)
    assert missing.pit_duration is None
    assert missing.stop_duration == 2.6
    assert missing.excluded is True
    assert missing.flag == "missing"

    ham = by_acronym["HAM"]
    assert ham.stop_count == 2
    assert ham.total_pit_duration == 24.0
    assert ham.fastest_stop == 24.0
    outlier = next(stop for stop in report.stops if stop.acronym == "HAM" and stop.stop_number == 2)
    assert outlier.pit_duration == 185.0
    assert outlier.excluded is True
    assert outlier.flag == "excluded"

    nor = by_acronym["NOR"]
    assert nor.stop_count == 0
    assert nor.total_pit_duration is None
    assert nor.fastest_stop is None


def test_driver_filter_limits_pits(catalog):
    selected = [driver for driver in catalog["drivers"] if driver["name_acronym"] == "VER"]
    report = aggregate_pits(catalog["pits"], selected)
    assert [row.acronym for row in report.drivers] == ["VER"]
    assert [(row.acronym, row.stop_number) for row in report.stops] == [("VER", 1), ("VER", 2)]


def test_driver_with_no_stops_is_listed(catalog):
    selected = [driver for driver in catalog["drivers"] if driver["name_acronym"] == "NOR"]
    report = aggregate_pits(catalog["pits"], selected)
    assert report.stops == ()
    assert len(report.drivers) == 1
    assert report.drivers[0].acronym == "NOR"
    assert report.drivers[0].stop_count == 0


def test_empty_pits_still_list_selected_drivers(catalog):
    report = aggregate_pits([], catalog["drivers"])
    assert report.stops == ()
    assert [row.stop_count for row in report.drivers] == [0, 0, 0, 0]


def test_lane_duration_fills_in_when_pit_duration_is_missing(catalog):
    pits = [
        {
            "driver_number": 16,
            "lap_number": 8,
            "pit_duration": None,
            "lane_duration": 22.2,
            "stop_duration": 2.2,
        }
    ]
    selected = [driver for driver in catalog["drivers"] if driver["name_acronym"] == "LEC"]
    report = aggregate_pits(pits, selected)
    assert report.stops[0].pit_duration == 22.2
    assert report.stops[0].excluded is False
    assert report.drivers[0].fastest_stop == 22.2


def test_duration_of_120_seconds_is_excluded(catalog):
    pits = [
        {
            "driver_number": 1,
            "lap_number": 5,
            "pit_duration": 120.0,
            "stop_duration": 3.0,
        },
        {
            "driver_number": 1,
            "lap_number": 6,
            "pit_duration": 119.9,
            "stop_duration": 2.5,
        },
    ]
    selected = [driver for driver in catalog["drivers"] if driver["name_acronym"] == "VER"]
    report = aggregate_pits(pits, selected)
    assert report.stops[0].flag == "excluded"
    assert report.stops[1].flag is None
    assert report.drivers[0].stop_count == 2
    assert report.drivers[0].total_pit_duration == 119.9
    assert report.drivers[0].fastest_stop == 119.9


def test_non_object_pits_are_ignored(catalog):
    report = aggregate_pits(["nope", None], catalog["drivers"])
    assert report.stops == ()
    assert all(row.stop_count == 0 for row in report.drivers)


def test_format_seconds_uses_one_decimal():
    assert format_seconds(None) == "-"
    assert format_seconds(22.4) == "22.4"
    assert format_seconds(23.15) == "23.1"
    assert format_seconds(24) == "24.0"
