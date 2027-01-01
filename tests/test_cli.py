"""CLI behaviour for the laps command, using mocked OpenF1 responses."""

from datetime import UTC, datetime

import pytest
import requests

from openf1_telemetry.cli import main
from openf1_telemetry.client import OpenF1Client
from openf1_telemetry.plot import write_lap_chart
from tests.fakes import FakeResponse, FakeSession, catalog_handler


def test_help_lists_laps(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    assert "laps" in capsys.readouterr().out


def test_missing_lookup_args(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["laps", "--year", "2025"])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "--country" in err
    assert "--session" in err


def test_plot_writes_png_and_keeps_the_table(capsys, monkeypatch, catalog, tmp_path):
    _install(monkeypatch, catalog_handler(catalog))
    args = [
        "laps",
        "--year",
        "2025",
        "--country",
        "Monaco",
        "--session",
        "Race",
        "--drivers",
        "VER,LEC",
    ]
    assert main(args) == 0
    table = capsys.readouterr().out

    destination = tmp_path / "charts" / "monaco.png"
    assert main([*args, "--plot", str(destination)]) == 0
    captured = capsys.readouterr()
    assert captured.out == table
    assert captured.err == ""
    assert "2025 Monaco - Race (session 9979)" in table
    assert "VER" in table
    assert "LEC" in table
    assert "HAM" not in table
    payload = destination.read_bytes()
    assert payload.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(payload) > 1000


def test_plot_in_help(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["laps", "--help"])
    assert exc.value.code == 0
    assert "--plot" in capsys.readouterr().out


def test_plot_without_matplotlib_is_an_error(capsys, monkeypatch, catalog, tmp_path):
    import builtins

    _install(monkeypatch, catalog_handler(catalog))
    real_import = builtins.__import__

    def blocked(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "matplotlib" or name.startswith("matplotlib."):
            raise ImportError("no matplotlib")
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", blocked)
    destination = tmp_path / "monaco.png"
    code = main(
        [
            "laps",
            "--session-key",
            "9979",
            "--drivers",
            "VER,LEC",
            "--plot",
            str(destination),
        ]
    )
    assert code == 1
    err = capsys.readouterr().err
    assert err.startswith("error: Plotting needs the optional matplotlib extra.")
    assert "Traceback" not in err
    assert not destination.exists()


def test_laps_command_prints_comparison(capsys, monkeypatch, catalog):
    _install(monkeypatch, catalog_handler(catalog))
    code = main(
        [
            "laps",
            "--year",
            "2025",
            "--country",
            "Monaco",
            "--session",
            "Race",
            "--drivers",
            "VER,LEC",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "2025 Monaco - Race (session 9979)" in out
    assert "VER" in out
    assert "LEC" in out
    assert "HAM" not in out
    assert "1:12.000" in out
    assert "1:00.000" not in out
    assert "1:10.000" not in out


def test_session_key_flag(capsys, monkeypatch, catalog):
    _install(monkeypatch, catalog_handler(catalog))
    code = main(["laps", "--session-key", "9979", "--drivers", "1,16"])
    assert code == 0
    out = capsys.readouterr().out
    assert "VER" in out
    assert "LEC" in out
    assert "HAM" not in out


def test_not_found_status_is_a_missing_session(capsys, monkeypatch):
    def handler(url, params, timeout):
        return FakeResponse({"detail": "No results found."}, status_code=404)

    _install(monkeypatch, handler)
    code = main(["laps", "--year", "2025", "--country", "Atlantis", "--session", "Race"])
    assert code == 1
    err = capsys.readouterr().err
    assert "No OpenF1 session matched" in err
    assert "HTTP 404" not in err
    assert "Traceback" not in err


def test_no_session_is_a_friendly_error(capsys, monkeypatch, catalog):
    _install(monkeypatch, catalog_handler(catalog))
    code = main(["laps", "--year", "2025", "--country", "Italy", "--session", "Race"])
    assert code == 1
    err = capsys.readouterr().err
    assert err.startswith("error: No OpenF1 session matched")
    assert "Traceback" not in err


def test_timeout_is_a_friendly_error(capsys, monkeypatch):
    def handler(url, params, timeout):
        raise requests.Timeout("slow")

    _install(monkeypatch, handler)
    code = main(["laps", "--session-key", "9979"])
    assert code == 1
    err = capsys.readouterr().err
    assert "timed out" in err
    assert "Traceback" not in err


def test_api_failure_is_a_friendly_error(capsys, monkeypatch):
    def handler(url, params, timeout):
        return FakeResponse("down", status_code=500)

    _install(monkeypatch, handler)
    code = main(["laps", "--session-key", "9979"])
    assert code == 1
    err = capsys.readouterr().err
    assert "HTTP 500" in err
    assert "Traceback" not in err


def test_help_lists_latest_and_fastest(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["laps", "--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "--latest" in out
    assert "--fastest" in out
    assert "--stints" in out
    assert "--pits" in out
    assert "--markdown" in out


@pytest.mark.parametrize(
    "extra",
    [
        ["--session-key", "9979"],
        ["--year", "2025"],
        ["--country", "Monaco"],
        ["--year", "2025", "--country", "Monaco", "--session", "Race"],
    ],
)
def test_latest_rejects_other_session_selectors(capsys, extra):
    with pytest.raises(SystemExit) as exc:
        main(["laps", "--latest", *extra])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "--latest cannot be combined" in err
    assert "Traceback" not in err


@pytest.mark.parametrize("value", ["0", "-3"])
def test_fastest_must_be_positive(capsys, value):
    with pytest.raises(SystemExit) as exc:
        main(["laps", "--session-key", "9979", "--fastest", value])
    assert exc.value.code == 2
    assert "--fastest" in capsys.readouterr().err


def test_fastest_must_be_an_integer(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["laps", "--session-key", "9979", "--fastest", "1.5"])
    assert exc.value.code == 2


def test_latest_prints_the_session_it_picked(capsys, monkeypatch, catalog):
    _freeze_clock(monkeypatch)
    _install(monkeypatch, catalog_handler(catalog))
    code = main(["laps", "--latest", "--drivers", "VER"])
    assert code == 0
    out = capsys.readouterr().out
    assert out.startswith("2025 Monaco - Race (session 9979)\n")
    assert "VER" in out
    assert "LEC" not in out
    assert "HAM" not in out


def test_latest_can_select_qualifying(capsys, monkeypatch, catalog):
    _freeze_clock(monkeypatch)
    _install(monkeypatch, catalog_handler(catalog))
    code = main(["laps", "--latest", "--session", "Qualifying", "--fastest", "1"])
    assert code == 0
    out = capsys.readouterr().out
    assert "2025 Monaco - Qualifying (session 9975)" in out
    assert "VER" in out
    assert "LEC" not in out


def test_latest_skips_a_future_race(capsys, monkeypatch, catalog):
    _freeze_clock(monkeypatch)
    past = catalog["sessions"][0]
    future = dict(past)
    future["session_key"] = 12000
    future["country_name"] = "Abu Dhabi"
    future["date_end"] = "2099-12-01T15:00:00+00:00"
    custom = {**catalog, "sessions": [future, past, catalog["sessions"][1]]}
    _install(monkeypatch, catalog_handler(custom))
    code = main(["laps", "--latest", "--fastest", "5"])
    assert code == 0
    out = capsys.readouterr().out
    assert "session 9979" in out
    assert "Abu Dhabi" not in out
    assert "VER" in out
    assert "LEC" in out
    assert "HAM" in out


def test_latest_with_no_past_session(capsys, monkeypatch, catalog):
    future = dict(catalog["sessions"][0])
    future["date_end"] = "2099-01-01T15:00:00+00:00"
    custom = {**catalog, "sessions": [future]}
    _install(monkeypatch, catalog_handler(custom))
    code = main(["laps", "--latest"])
    assert code == 1
    err = capsys.readouterr().err
    assert err.startswith("error: No completed OpenF1 Race session")
    assert "Traceback" not in err


def test_latest_api_error(capsys, monkeypatch):
    def handler(url, params, timeout):
        raise requests.ConnectionError("down")

    _install(monkeypatch, handler)
    code = main(["laps", "--latest"])
    assert code == 1
    err = capsys.readouterr().err
    assert "request failed" in err
    assert "Traceback" not in err


def test_fastest_limits_the_table(capsys, monkeypatch, catalog):
    _install(monkeypatch, catalog_handler(catalog))
    code = main(["laps", "--session-key", "9979", "--fastest", "2"])
    assert code == 0
    out = capsys.readouterr().out
    assert "VER" in out
    assert "LEC" in out
    assert "HAM" not in out
    assert "+1.000" in out


def test_plot_with_fastest_limits_the_chart(capsys, monkeypatch, catalog, tmp_path):
    _freeze_clock(monkeypatch)
    _install(monkeypatch, catalog_handler(catalog))
    recorded = {}

    def spy(path, session, series):
        recorded["acronyms"] = [row.acronym for row in series]
        return write_lap_chart(path, session, series)

    monkeypatch.setattr("openf1_telemetry.cli.write_lap_chart", spy)
    destination = tmp_path / "top.png"
    code = main(
        [
            "laps",
            "--latest",
            "--fastest",
            "2",
            "--plot",
            str(destination),
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "session 9979" in out
    assert "VER" in out
    assert "LEC" in out
    assert "HAM" not in out
    assert recorded["acronyms"] == ["VER", "LEC"]
    payload = destination.read_bytes()
    assert payload.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(payload) > 1000


def test_stints_prints_tyre_summary(capsys, monkeypatch, catalog):
    _install(monkeypatch, catalog_handler(catalog))
    code = main(
        [
            "laps",
            "--year",
            "2025",
            "--country",
            "Monaco",
            "--session",
            "Race",
            "--drivers",
            "VER,LEC",
            "--stints",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "2025 Monaco - Race (session 9979)" in out
    assert "VER" in out
    assert "LEC" in out
    assert "HAM" not in out
    assert "SOFT" in out
    assert "MEDIUM" in out
    assert "1:12.000" in out
    assert "1:00.000" not in out


def test_stints_session_key_and_driver_numbers(capsys, monkeypatch, catalog):
    _install(monkeypatch, catalog_handler(catalog))
    code = main(["laps", "--session-key", "9979", "--drivers", "1,16", "--stints"])
    assert code == 0
    out = capsys.readouterr().out
    assert "VER" in out
    assert "LEC" in out
    assert "HAM" not in out


def test_stints_latest(capsys, monkeypatch, catalog):
    _freeze_clock(monkeypatch)
    _install(monkeypatch, catalog_handler(catalog))
    code = main(["laps", "--latest", "--drivers", "VER", "--stints"])
    assert code == 0
    out = capsys.readouterr().out
    assert out.startswith("2025 Monaco - Race (session 9979)\n")
    assert "VER" in out
    assert "LEC" not in out
    assert "SOFT" in out
    assert "MEDIUM" in out


def test_stints_markdown(capsys, monkeypatch, catalog):
    _install(monkeypatch, catalog_handler(catalog))
    code = main(["laps", "--session-key", "9979", "--drivers", "LEC", "--stints", "--markdown"])
    assert code == 0
    out = capsys.readouterr().out
    assert "| Driver | Stint | Compound |" in out
    assert "| LEC | 1 | MEDIUM | 0 | 1-2 | 2 | 2 | 1:13.000 | 1:13.250 |" in out
    assert "VER" not in out


def test_markdown_comparison_without_stints(capsys, monkeypatch, catalog):
    _install(monkeypatch, catalog_handler(catalog))
    code = main(["laps", "--session-key", "9979", "--drivers", "VER,LEC", "--markdown"])
    assert code == 0
    out = capsys.readouterr().out
    assert "| Driver | Best | Average | Laps | Gap |" in out
    assert "| VER | 1:12.000 | 1:13.000 | 2 | - |" in out


def test_stints_missing_records_are_a_friendly_error(capsys, monkeypatch, catalog):
    custom = {**catalog, "stints": []}
    _install(monkeypatch, catalog_handler(custom))
    code = main(["laps", "--session-key", "9979", "--stints"])
    assert code == 1
    err = capsys.readouterr().err
    assert err.startswith("error: No stints found")
    assert "Traceback" not in err


def test_stints_not_found_is_a_friendly_error(capsys, monkeypatch, catalog):
    def handler(url, params, timeout):
        if url.endswith("/stints"):
            return FakeResponse({"detail": "No results found."}, status_code=404)
        return catalog_handler(catalog)(url, params, timeout)

    _install(monkeypatch, handler)
    code = main(["laps", "--session-key", "9979", "--stints"])
    assert code == 1
    err = capsys.readouterr().err
    assert "No stints found" in err
    assert "HTTP 404" not in err
    assert "Traceback" not in err


@pytest.mark.parametrize(
    "extra",
    [
        ["--plot", "chart.png"],
        ["--fastest", "2"],
    ],
)
def test_stints_rejects_incompatible_flags(capsys, extra):
    with pytest.raises(SystemExit) as exc:
        main(["laps", "--session-key", "9979", "--stints", *extra])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "--stints cannot be combined" in err
    assert "Traceback" not in err


def test_pits_prints_stop_summary(capsys, monkeypatch, catalog):
    _install(monkeypatch, catalog_handler(catalog))
    code = main(
        [
            "laps",
            "--year",
            "2025",
            "--country",
            "Monaco",
            "--session",
            "Race",
            "--drivers",
            "VER,LEC",
            "--pits",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "2025 Monaco - Race (session 9979)" in out
    assert "VER" in out
    assert "LEC" in out
    assert "HAM" not in out
    assert "22.4" in out
    assert "21.8" in out
    assert "missing" in out
    assert "44.2" in out


def test_pits_session_key_and_driver_numbers(capsys, monkeypatch, catalog):
    _install(monkeypatch, catalog_handler(catalog))
    code = main(["laps", "--session-key", "9979", "--drivers", "1,16", "--pits"])
    assert code == 0
    out = capsys.readouterr().out
    assert "VER" in out
    assert "LEC" in out
    assert "HAM" not in out


def test_pits_latest(capsys, monkeypatch, catalog):
    _freeze_clock(monkeypatch)
    _install(monkeypatch, catalog_handler(catalog))
    code = main(["laps", "--latest", "--drivers", "VER", "--pits"])
    assert code == 0
    out = capsys.readouterr().out
    assert out.startswith("2025 Monaco - Race (session 9979)\n")
    assert "VER" in out
    assert "LEC" not in out
    assert "22.4" in out


def test_pits_markdown(capsys, monkeypatch, catalog):
    _install(monkeypatch, catalog_handler(catalog))
    code = main(["laps", "--session-key", "9979", "--drivers", "LEC", "--pits", "--markdown"])
    assert code == 0
    out = capsys.readouterr().out
    assert "| Driver | Stop | Lap | Pit | Stationary | Note |" in out
    assert "| LEC | 1 | 18 | 23.1 | 2.4 | - |" in out
    assert "| LEC | 2 | 45 | - | 2.6 | missing |" in out
    assert "| Driver | Stops | Total | Fastest |" in out
    assert "| LEC | 2 | 23.1 | 23.1 |" in out
    assert "VER" not in out


def test_pits_lists_a_driver_with_no_stops(capsys, monkeypatch, catalog):
    _install(monkeypatch, catalog_handler(catalog))
    code = main(["laps", "--session-key", "9979", "--drivers", "NOR", "--pits"])
    assert code == 0
    out = capsys.readouterr().out
    assert "NOR" in out
    assert "Stops" in out
    lines = [line for line in out.splitlines() if line.startswith("NOR")]
    assert lines
    assert lines[-1].split()[1] == "0"


def test_pits_flags_a_red_flag_outlier(capsys, monkeypatch, catalog):
    _install(monkeypatch, catalog_handler(catalog))
    code = main(["laps", "--session-key", "9979", "--drivers", "HAM", "--pits"])
    assert code == 0
    out = capsys.readouterr().out
    assert "185.0" in out
    assert "excluded" in out
    assert "24.0" in out
    assert "209.0" not in out


def test_pits_fastest_keeps_the_fastest_best_laps(capsys, monkeypatch, catalog):
    _install(monkeypatch, catalog_handler(catalog))
    code = main(["laps", "--session-key", "9979", "--pits", "--fastest", "2"])
    assert code == 0
    out = capsys.readouterr().out
    assert "VER" in out
    assert "LEC" in out
    assert "HAM" not in out
    assert "NOR" not in out


def test_pits_empty_records_still_list_drivers(capsys, monkeypatch, catalog):
    custom = {**catalog, "pits": []}
    _install(monkeypatch, catalog_handler(custom))
    code = main(["laps", "--session-key", "9979", "--drivers", "VER,NOR", "--pits"])
    assert code == 0
    out = capsys.readouterr().out
    assert "VER" in out
    assert "NOR" in out
    assert "0" in out


def test_pits_not_found_still_lists_drivers(capsys, monkeypatch, catalog):
    def handler(url, params, timeout):
        if url.endswith("/pit"):
            return FakeResponse({"detail": "No results found."}, status_code=404)
        return catalog_handler(catalog)(url, params, timeout)

    _install(monkeypatch, handler)
    code = main(["laps", "--session-key", "9979", "--drivers", "VER", "--pits"])
    assert code == 0
    out = capsys.readouterr().out
    assert "VER" in out
    assert "HTTP 404" not in out


@pytest.mark.parametrize(
    "extra",
    [
        ["--stints"],
        ["--plot", "chart.png"],
    ],
)
def test_pits_rejects_incompatible_flags(capsys, extra):
    with pytest.raises(SystemExit) as exc:
        main(["laps", "--session-key", "9979", "--pits", *extra])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "--pits cannot be combined" in err
    assert "Traceback" not in err


def _freeze_clock(monkeypatch) -> None:
    monkeypatch.setattr(
        "openf1_telemetry.compare._utcnow",
        lambda: datetime(2026, 6, 1, tzinfo=UTC),
    )


def _install(monkeypatch, handler) -> None:
    def factory(timeout=20.0):
        return OpenF1Client(session=FakeSession(handler), timeout=timeout)

    monkeypatch.setattr("openf1_telemetry.cli.OpenF1Client", factory)
