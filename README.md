# openf1-telemetry

[![CI](https://github.com/Svonja06/openf1-telemetry/actions/workflows/ci.yml/badge.svg)](https://github.com/Svonja06/openf1-telemetry/actions/workflows/ci.yml)

Compare driver lap times for a single Formula 1 session. The CLI reads the public OpenF1 API and prints each driver's best lap, average clean lap, clean-lap count, and gap to the fastest driver in the table. `--stints` prints each driver's tyre stints instead.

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

Chart the most recent completed race, and keep the table and PNG to the five fastest best laps:

```bash
openf1-telemetry laps --latest --fastest 5 --plot latest-race.png
```

`--latest` loads OpenF1 sessions of `--session` (Race when `--session` is omitted) and uses the one with the newest end time that is already in the past. Cancelled sessions are skipped. The first line of the table is the session it picked, including the year, country, session name, and session key. `--latest` cannot be combined with `--session-key`, `--year`, or `--country`.

`--fastest 5` keeps the five drivers with the fastest best lap, in both the table and the chart. Drivers with the same best lap stay in acronym order, including at the cutoff. Omit `--fastest` to include every driver who set a clean lap. `--drivers` still applies first, and `--fastest` then keeps the fastest drivers in that group.

`--drivers` accepts three-letter acronyms or car numbers (`VER,LEC` or `1,16`), matched without case sensitivity. Omit it to compare the whole field. `--country` matches the OpenF1 country name (`Monaco`, `Belgium`, `United States`) and also falls back to the circuit or location name.

Pit-out laps and laps with no duration are left out of the best lap, the average, and the lap count. The gap is the difference between that driver's best clean lap and the fastest best lap in the table. The fastest driver is shown as `-`.

If the session does not exist, or the API times out or returns an error, the command prints a short message and exits with a non-zero status.

`--stints` loads OpenF1 `/v1/stints` for the same session and joins each stint to the laps in `lap_start`–`lap_end`. It works with `--year`, `--country`, and `--session`, with `--session-key`, with `--latest`, and with `--drivers`. `--markdown` prints a Markdown table. `--stints` cannot be combined with `--plot` or `--fastest`.

```bash
openf1-telemetry laps --year 2025 --country Monaco --session Race --drivers VER,LEC --stints
```

Synthetic sample from the test fixtures (pit-out laps and laps with no duration stay in Count and are left out of Timed, Best, and Average):

```
2025 Monaco - Race (session 9979)

Driver  Stint  Compound  Age  Laps  Count  Timed      Best   Average
------  -----  --------  ---  ----  -----  -----  --------  --------
LEC         1    MEDIUM    0   1-2      2      2  1:13.000  1:13.250
VER         1      SOFT    0   1-2      2      0         -         -
VER         2    MEDIUM    0   3-4      2      2  1:12.000  1:13.000
```

Compound names are normalized to `SOFT`, `MEDIUM`, `HARD`, `INTERMEDIATE`, or `WET`. A missing or blank compound is `UNKNOWN`. Age is `tyre_age_at_start`. A stint with no clean timed laps is still listed, with Best and Average shown as `-`.

```bash
openf1-telemetry laps --latest --drivers VER --stints --markdown
```

## Weekly chart

GitHub Actions draws the latest completed race every Monday at 06:00 UTC. The same job can be started by hand: open the Actions tab, choose **Weekly chart**, and select **Run workflow**.

The job installs the `plot` extra and runs:

```bash
openf1-telemetry laps --latest --fastest 5 --plot latest-race.png
```

The lap table, including the session that was picked, is written to the job summary. The PNG and the table text are uploaded together as the `latest-race-chart` artifact and kept for 30 days. Download it from the workflow run summary. The job does not commit the chart back to the repository.

If OpenF1 cannot be reached, or no completed race is available, the job writes a note to the summary and succeeds without an artifact.

## Development

```bash
python -m pip install -e ".[dev]"
ruff check .
pytest
```

The `dev` extra includes pytest, ruff, and matplotlib, so the chart tests can render PNGs. GitHub Actions runs those checks on Python 3.11, 3.12, and 3.13. Tests use recorded and mocked OpenF1 responses and do not call the network.

## Data

Session, driver, lap, and stint data come from the public [OpenF1](https://openf1.org) API at `https://api.openf1.org/v1`. No API key is required.

OpenF1 is an unofficial project and is not affiliated with Formula 1. This tool is an independent client and is not affiliated with Formula 1.

## Changelog

### 0.4.0

- `laps --stints` prints each driver's tyre stints, compound, lap range, and clean-lap times.
- `laps --markdown` prints the comparison or stint table as Markdown.

### 0.3.0

- `laps --latest` selects the most recent completed session. Race is the default.
- `laps --fastest N` limits the table and the chart to the N fastest best laps.
- A weekly GitHub Actions workflow renders that chart and uploads it as an artifact.

### 0.1.0

- Lap-time comparison for one OpenF1 session, with an optional PNG chart.
