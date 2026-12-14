# openf1-telemetry

[![CI](https://github.com/Svonja06/openf1-telemetry/actions/workflows/ci.yml/badge.svg)](https://github.com/Svonja06/openf1-telemetry/actions/workflows/ci.yml)

Compare driver lap times for a single Formula 1 session. The CLI reads the public OpenF1 API and prints each driver's best lap, average clean lap, clean-lap count, and gap to the fastest driver in the table.

## Install

Python 3.11 or newer.

```bash
python -m pip install -e .
```

Lap-time charts need the optional `plot` extra (matplotlib):

```bash
python -m pip install -e ".[plot]"
```

## Usage

```bash
openf1-telemetry laps --year 2025 --country Monaco --session Race --drivers VER,LEC
```

Sample output from the 2025 Monaco Grand Prix:

```
2025 Monaco - Race (session 9979)

Driver      Best   Average  Laps     Gap
------  --------  --------  ----  ------
LEC     1:14.055  1:17.371    76       -
VER     1:14.230  1:17.611    76  +0.175
```

`--plot` writes a PNG of clean lap time against lap number, one line per selected driver. The chart uses the same laps as the table. The title is the session year, country, and name, and the vertical axis is lap time (`m:ss.mmm`). Without the `plot` extra, `--plot` prints an error and exits non-zero. The table command does not need matplotlib.

```bash
openf1-telemetry laps --year 2025 --country Monaco --session Race --drivers VER,LEC --plot monaco-2025.png
```

![2025 Monaco Race, VER and LEC clean lap times](docs/sample-monaco-2025.png)

Look up a session by its OpenF1 key instead of year, country, and name:

```bash
openf1-telemetry laps --session-key 9979
```

`--drivers` accepts three-letter acronyms or car numbers (`VER,LEC` or `1,16`), matched without case sensitivity. Omit it to compare the whole field. `--country` matches the OpenF1 country name (`Monaco`, `Belgium`, `United States`) and also falls back to the circuit or location name.

Pit-out laps and laps with no duration are left out of the best lap, the average, and the lap count. The gap is the difference between that driver's best clean lap and the fastest best lap in the table. The fastest driver is shown as `-`.

If the session does not exist, or the API times out or returns an error, the command prints a short message and exits with a non-zero status.

## Development

```bash
python -m pip install -e ".[dev]"
ruff check .
pytest
```

The `dev` extra includes pytest, ruff, and matplotlib, so the chart tests can render PNGs. GitHub Actions runs those checks on Python 3.11, 3.12, and 3.13. Tests use recorded and mocked OpenF1 responses and do not call the network.

## Data

Session, driver, and lap data come from the public [OpenF1](https://openf1.org) API at `https://api.openf1.org/v1`. No API key is required.

OpenF1 is an unofficial project and is not affiliated with Formula 1. This tool is an independent client and is not affiliated with Formula 1.
