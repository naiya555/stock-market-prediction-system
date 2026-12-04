"""Tests for light-theme UI color correction and simplified two-line market chart."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
import pytest

from app.api.app import STATIC_DIR, create_app
from app.api.schemas import ChartForecastPointResponse


@pytest.fixture
def client() -> TestClient:
    app = create_app()
    with TestClient(app) as c:
        yield c


def test_light_theme_tokens_and_no_dark_panel_leftovers():
    """Verify consistent light theme palette and absence of dark-mode backgrounds/text."""
    css = (STATIC_DIR / "css" / "styles.css").read_text(encoding="utf-8")
    html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    js = (STATIC_DIR / "js" / "app.js").read_text(encoding="utf-8")

    # Authoritative light-theme tokens
    assert "--bg-body: #f5f3ee;" in css
    assert "--bg-card: #ffffff;" in css
    assert "--text-main: #1c2830;" in css
    assert "--color-primary: #174a63;" in css

    # No dark-mode panel backgrounds or pale/white text meant for dark mode
    forbidden_tokens = [
        "rgba(15, 23, 42",
        "rgba(30, 41, 59",
        "rgba(26, 18, 7",
        "rgba(10, 15, 29",
        "#0b1120",
        "#070a13",
        "#f8fafc",
        "#f1f5f9",
        "#e2e8f0",
        "#cbd5e1",
        "#fecdd3",
        "#fde68a",
    ]
    for token in forbidden_tokens:
        assert token not in css, f"Found dark-mode token '{token}' in styles.css"
        assert token not in html, f"Found dark-mode token '{token}' in index.html"
        assert token not in js, f"Found dark-mode token '{token}' in app.js"


def test_chart_legend_and_markup_simplified_to_two_lines(client: TestClient):
    """Verify chart HTML legend contains only Actual Price and AI Predicted Price."""
    res = client.get("/ui")
    assert res.status_code == 200
    html = res.text

    assert "Actual Price" in html
    assert "AI Predicted Price" in html
    assert 'id="chart-forecast-status"' in html
    assert "20D Average" not in html
    assert "50D Average" not in html
    assert "Historical Close" not in html
    assert 'id="tooltip-vol-row"' not in html

    # All 4 required instrument pills and range controls remain present
    for sym in ("BHARTIARTL", "TCS", "NIFTY_50", "NIFTY_TELECOMMUNICATIONS"):
        assert f'data-symbol="{sym}"' in html
    for rng in ("today", "5d", "1m", "6m", "1y"):
        assert f'data-range="{rng}"' in html


def test_chart_js_two_line_rendering_and_no_fabricated_forecast(client: TestClient):
    """Verify chart JS removes volume/SMA series and never fabricates numerical predictions."""
    js = (STATIC_DIR / "js" / "app.js").read_text(encoding="utf-8")

    # Removed indicator & decorative series
    assert "sma20" not in js
    assert "sma50" not in js
    assert "volumeHtml" not in js
    assert "chartGradient" not in js

    # Numerical forecast integrity checks
    assert "Numerical forecast unavailable" in js
    assert "hasNumericalTarget && hasCompatibleForecastTimestamp" in js
    assert "model_name: 'auto'" in js


def test_chart_forecast_point_schema_defaults_predicted_price_none():
    """Verify ChartForecastPointResponse keeps predicted_price None when unmodeled."""
    fp = ChartForecastPointResponse(
        timestamp="2026-12-07T00:00:00+05:30",
        direction="UP",
        reference_price=1900.0,
    )
    assert fp.predicted_price is None


def test_chart_data_aligns_forecast_timestamp_to_next_nse_session(client: TestClient):
    """Verify /api/predict/chart-data returns forecast_point aligned to a valid NSE weekday."""
    res = client.get("/api/predict/chart-data?symbol=BHARTIARTL&range=1m")
    assert res.status_code == 200
    data = res.json()
    fp = data.get("forecast_point")
    assert fp is not None
    assert fp.get("predicted_price") is None
    fc_dt = datetime.fromisoformat(fp["timestamp"]).astimezone(ZoneInfo("Asia/Kolkata"))
    assert fc_dt.weekday() < 5, f"Forecast timestamp fell on weekend: {fc_dt}"
    last_dt = datetime.fromisoformat(data["data_points"][-1]["timestamp"]).astimezone(ZoneInfo("Asia/Kolkata"))
    assert fc_dt > last_dt
