"""Unit tests for ui.components Streamlit rendering functions."""

from unittest.mock import MagicMock, patch

from models.schemas import AirQualityActionPlan, AirQualitySnapshot, UserProfile
from ui import components


def _ctx() -> MagicMock:
    """Create a reusable mock object supporting Streamlit's context manager protocol."""
    ctx = MagicMock()
    ctx.__enter__ = MagicMock(return_value=ctx)
    ctx.__exit__ = MagicMock(return_value=False)
    return ctx


def _build_mock_st() -> MagicMock:
    """Create a mock Streamlit module with columns, tabs, container, and expander support."""
    mock_st = MagicMock()
    mock_st.sidebar = _ctx()
    mock_st.container.return_value = _ctx()
    mock_st.expander.return_value = _ctx()
    mock_st.spinner.return_value = _ctx()
    def _make_columns(n: int) -> list[MagicMock]:
        cols = [_ctx() for _ in range(n)]
        for col in cols:
            col.metric = mock_st.metric
        return cols

    mock_st.columns.side_effect = _make_columns
    mock_st.tabs.side_effect = lambda labels: [_ctx() for _ in labels]
    mock_st.text_input.return_value = "Surat"
    mock_st.selectbox.side_effect = [
        "Family with Young Children",
        "Public Transit (Metro / Bus)",
        "Apartment — With HEPA Air Purifier",
    ]
    mock_st.text_area.return_value = "Evening walk"
    mock_st.button.return_value = True
    mock_st.checkbox.return_value = True
    mock_st.radio.return_value = "Hindi"
    return mock_st


def test_render_sidebar_returns_user_profile() -> None:
    mock_st = _build_mock_st()
    with patch("ui.components.st", mock_st):
        profile = components.render_sidebar()

    assert isinstance(profile, UserProfile)
    assert profile.city_input == "Surat"
    assert profile.household_group == "Family with Young Children"
    assert profile.commute_mode == "Public Transit (Metro / Bus)"
    assert profile.home_setup == "Apartment — With HEPA Air Purifier"
    assert profile.custom_notes == "Evening walk"
    assert profile.generate_btn is True


def test_render_live_snapshot_and_content_tabs(
    sample_snapshot: AirQualitySnapshot,
    sample_plan: AirQualityActionPlan,
) -> None:
    mock_st = _build_mock_st()
    with patch("ui.components.st", mock_st):
        components.render_live_snapshot(sample_snapshot, sample_plan)
        components.render_routine_tab(sample_plan)
        components.render_hacks_tab(sample_plan)
        components.render_swaps_tab(sample_plan)
        components.render_dashboard_tabs(sample_snapshot, sample_plan)

    assert mock_st.metric.call_count >= 5
    mock_st.info.assert_called_once()
    assert mock_st.plotly_chart.call_count == 2


def test_render_simulator_tab_with_toggled_habits(
    sample_snapshot: AirQualitySnapshot,
    sample_plan: AirQualityActionPlan,
) -> None:
    mock_st = _build_mock_st()
    mock_st.checkbox.side_effect = [True, False, True]
    with patch("ui.components.st", mock_st):
        components.render_simulator_tab(sample_snapshot, sample_plan)

    mock_st.plotly_chart.assert_called_once()
    metric_calls = [call.args for call in mock_st.metric.call_args_list]
    assert ("Active Exposure Shield", "-18% PM2.5") in metric_calls
    assert ("Active CO2 Prevented", "8.5 kg/week") in metric_calls


def test_render_forecast_tab_handles_data_and_empty(sample_snapshot: AirQualitySnapshot) -> None:
    mock_st = _build_mock_st()
    with patch("ui.components.st", mock_st):
        components.render_forecast_tab(sample_snapshot)
    mock_st.plotly_chart.assert_called_once()

    empty_snapshot = AirQualitySnapshot(
        city_label="Test",
        latitude=0.0,
        longitude=0.0,
        us_aqi=50.0,
        pm2_5=12.0,
        pm10=20.0,
        nitrogen_dioxide=10.0,
        carbon_monoxide=200.0,
        ozone=30.0,
        dominant_driver="Low",
        cleanest_window="Insufficient",
        hourly_times=(),
        hourly_pm2_5=(),
    )
    mock_st_empty = _build_mock_st()
    with patch("ui.components.st", mock_st_empty):
        components.render_forecast_tab(empty_snapshot)
    mock_st_empty.info.assert_called_once()
    mock_st_empty.plotly_chart.assert_not_called()


def test_render_checklist_section_english_and_translated(
    sample_snapshot: AirQualitySnapshot,
    sample_plan: AirQualityActionPlan,
) -> None:
    mock_st_en = _build_mock_st()
    mock_st_en.radio.return_value = "English"
    translator = MagicMock(return_value="# हिंदी योजना")

    with patch("ui.components.st", mock_st_en):
        components.render_checklist_section(sample_snapshot, sample_plan, translator)
    translator.assert_not_called()
    mock_st_en.download_button.assert_called_once()

    mock_st_hi = _build_mock_st()
    mock_st_hi.radio.return_value = "Hindi"
    with patch("ui.components.st", mock_st_hi):
        components.render_checklist_section(sample_snapshot, sample_plan, translator)
    translator.assert_called_once()
    assert mock_st_hi.download_button.call_args.kwargs["data"] == "# हिंदी योजना"
