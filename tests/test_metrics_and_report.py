"""Unit tests for utils.metrics, utils.report, and side-effect-free app imports."""

from services.aqi_service import AirQualitySnapshot
from services.genai_service import AirQualityActionPlan
from utils.metrics import calculate_simulated_impact
from utils.report import format_markdown_report


def test_calculate_simulated_impact_scaling_and_zero_totals() -> None:
    full = calculate_simulated_impact(40, 10.0, 6, 6, 3, 3)
    assert full.active_exposure_pct == 40
    assert full.active_weekly_co2_kg == 10.0
    assert full.completion_ratio == 1.0

    half = calculate_simulated_impact(40, 10.0, 3, 6, 0, 3)
    assert half.active_exposure_pct == 20
    assert half.active_weekly_co2_kg == 0.0

    zero = calculate_simulated_impact(40, 10.0, 0, 0, 0, 0)
    assert zero.active_exposure_pct == 0
    assert zero.completion_ratio == 0.0


def test_format_markdown_report(
    sample_snapshot: AirQualitySnapshot,
    sample_plan: AirQualityActionPlan,
) -> None:
    report = format_markdown_report(sample_snapshot, sample_plan)
    assert "# Family Winter Smog Action Plan — New Delhi, Delhi, India" in report
    assert "(Unhealthy)" in report
    assert "Morning — Delay outdoor walk" in report


def test_app_import_has_no_side_effects() -> None:
    import app
    import ui.components

    assert callable(app.main)
    assert callable(app.configure_page)
    assert callable(ui.components.render_sidebar)
