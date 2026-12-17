"""The weekly chart workflow stays a read-only scheduled job."""

from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "weekly-chart.yml"


def test_weekly_chart_workflow_is_scheduled_and_does_not_commit():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert 'cron: "0 6 * * 1"' in text
    assert "workflow_dispatch:" in text
    assert 'python -m pip install ".[plot]"' in text
    assert "openf1-telemetry laps --latest --fastest 5 --plot latest-race.png" in text
    assert "GITHUB_STEP_SUMMARY" in text
    assert "actions/upload-artifact@v4" in text
    assert "retention-days: 30" in text
    assert "latest-race-chart" in text
    assert "latest-race.png" in text
    assert "table.txt" in text
    assert "git commit" not in text
    assert "git push" not in text
    assert "No completed OpenF1" in text
    assert "The OpenF1 API" in text
