"""CLI behaviour for the laps command, using mocked OpenF1 responses."""

import pytest
import requests

from openf1_telemetry.cli import main
from openf1_telemetry.client import OpenF1Client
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


def _install(monkeypatch, handler) -> None:
    def factory(timeout=20.0):
        return OpenF1Client(session=FakeSession(handler), timeout=timeout)

    monkeypatch.setattr("openf1_telemetry.cli.OpenF1Client", factory)
