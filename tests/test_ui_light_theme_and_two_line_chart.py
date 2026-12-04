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


def test_chart_legend_and_markup_for_enhanced_market_chart(client: TestClient):
    """Verify chart HTML legend distinguishes price, probability, direction, and unavailable numerical forecast."""
    res = client.get("/ui")
    assert res.status_code == 200
    html = res.text

    assert "Actual Price" in html
    assert "Historical AI Probability (dotted orange, 0–100% scale)" in html
    assert "Historical AI Direction (UP/DOWN markers)" in html
    assert "Latest AI Direction Forecast" in html
    assert "Numerical Price Forecast:" in html
    assert "Unavailable" in html
    assert 'id="chart-forecast-status"' in html
    assert 'id="chart-direction-ribbon"' in html
    assert 'id="legend-historical-numerical"' in html
    assert 'class="legend-item is-hidden"' in html
    assert 'id="tooltip-origin-row"' in html
    assert 'class="chart-pill-btn active" data-range="6m"' in html
    assert "style=" not in html
    assert "20D Average" not in html
    assert "50D Average" not in html
    assert "Historical Close" not in html
    assert 'id="tooltip-vol-row"' not in html

    # All 4 required instrument pills and range controls remain present
    for sym in ("BHARTIARTL", "TCS", "NIFTY_50", "NIFTY_TELECOMMUNICATIONS"):
        assert f'data-symbol="{sym}"' in html
    for rng in ("today", "5d", "1m", "6m", "1y"):
        assert f'data-range="{rng}"' in html


def test_css_vendor_prefix_and_scrollbar_compatibility():
    """Verify CSS vendor prefixes and scrollbar compatibility rules follow proper ordering."""
    css = (STATIC_DIR / "css" / "styles.css").read_text(encoding="utf-8")

    # WebKit backdrop-filter must precede unprefixed backdrop-filter
    assert css.index("-webkit-backdrop-filter: blur(16px);") < css.index("backdrop-filter: blur(16px);")
    assert css.index("-webkit-backdrop-filter: none;") < css.index("backdrop-filter: none;")

    # WebKit user-select must precede user-select at both locations
    assert css.count("-webkit-user-select: none;") >= 2
    assert css.index("-webkit-user-select: none;") < css.index("user-select: none;")

    # Progressive scrollbar hiding keeps WebKit scrollbar rule alongside @supports(scrollbar-width)
    assert "@supports (scrollbar-width: none)" in css
    assert ".nav-tabs-bar::-webkit-scrollbar" in css


def test_chart_js_enhanced_rendering_and_no_fabricated_forecast(client: TestClient):
    """Verify chart JS removes volume/SMA series, isolates probability scale, and never fabricates numerical predictions."""
    js = (STATIC_DIR / "js" / "app.js").read_text(encoding="utf-8")

    # Removed indicator & decorative series
    assert "sma20" not in js
    assert "sma50" not in js
    assert "volumeHtml" not in js
    assert "chartGradient" not in js

    # Numerical, probability-axis, and directional forecast integrity checks
    assert "Numerical forecast unavailable" in js
    assert "Numerical Price Forecast: Unavailable" in js
    assert "hasNumericalTarget && hasCompatibleForecastTimestamp" in js
    assert "historical_numerical_available" in js
    assert "historical_predictions" in js
    assert "showProbAxis" in js
    assert "chart-hist-prob-line" in js
    assert "AI Prob" in js
    assert "showDirectionColumn" in js
    assert "AI Direction Forecast" in js
    assert "Direction only" in js
    assert "requestSeq" in js
    assert "model_name: 'auto'" in js


def test_chart_forecast_point_schema_defaults_predicted_price_none():
    """Verify ChartForecastPointResponse keeps predicted_price None when unmodeled."""
    fp = ChartForecastPointResponse(
        timestamp="2026-12-07T00:00:00+05:30",
        direction="UP",
        reference_price=1900.0,
    )
    assert fp.predicted_price is None


def test_chart_data_historical_directions_and_next_session_all_instruments(client: TestClient):
    """Verify /api/predict/chart-data returns honest historical directions and next NSE session forecast."""
    for sym in ("BHARTIARTL", "TCS", "NIFTY_50", "NIFTY_TELECOMMUNICATIONS"):
        res = client.get(f"/api/predict/chart-data?symbol={sym}&range=6m")
        assert res.status_code == 200, f"Failed for {sym}: {res.text}"
        data = res.json()

        assert data["historical_numerical_available"] is False
        pts = data["data_points"]
        assert len(pts) > 10

        fp = data.get("forecast_point")
        assert fp is not None, f"Missing forecast_point for {sym}"
        assert fp["direction"] in ("UP", "DOWN")
        assert fp.get("predicted_price") is None
        assert fp.get("probability_up") is not None
        assert fp.get("probability_down") is not None

        fc_dt = datetime.fromisoformat(fp["timestamp"]).astimezone(ZoneInfo("Asia/Kolkata"))
        assert fc_dt.weekday() < 5, f"Forecast timestamp fell on weekend for {sym}: {fc_dt}"
        last_dt = datetime.fromisoformat(pts[-1]["timestamp"]).astimezone(ZoneInfo("Asia/Kolkata"))
        assert fc_dt > last_dt

        hist = data.get("historical_predictions")
        assert isinstance(hist, list)
        pts_by_date = {p["timestamp"][:10]: p for p in pts}
        seen_pairs = set()
        for item in hist:
            assert item["predicted_direction"] in ("UP", "DOWN")
            assert item["origin_date"] < item["target_date"]
            target_dt = datetime.fromisoformat(f"{item['target_date']}T00:00:00+05:30")
            assert target_dt.weekday() < 5
            assert (item["origin_date"], item["target_date"]) not in seen_pairs
            seen_pairs.add((item["origin_date"], item["target_date"]))
            if item["origin_date"] in pts_by_date and item["target_date"] in pts_by_date:
                assert item["actual_direction"] in ("UP", "DOWN")
                assert isinstance(item["is_correct"], bool)
