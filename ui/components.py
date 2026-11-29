"""Modular Streamlit UI components for the Urban Air Quality Assistant."""

from collections.abc import Callable

import plotly.express as px
import streamlit as st

from models.schemas import AirQualityActionPlan, AirQualitySnapshot
from models.schemas import UserProfile as UserProfile
from services.aqi_service import categorize_us_aqi
from utils.metrics import calculate_simulated_impact
from utils.report import format_markdown_report

__all__ = [
    "UserProfile",
    "render_checklist_section",
    "render_dashboard_tabs",
    "render_forecast_tab",
    "render_hacks_tab",
    "render_live_snapshot",
    "render_routine_tab",
    "render_sidebar",
    "render_simulator_tab",
    "render_swaps_tab",
]

CITY_MAX_CHARS = 60
CUSTOM_NOTES_MAX_CHARS = 250
PERCENT_SCALE = 100.0
OKABE_ITO_ALERT = "#D55E00"
OKABE_ITO_SAFE = "#0072B2"


def _select_household_inputs() -> tuple[str, str, str, str]:
    """Render sidebar city and household profile selectboxes."""
    city = st.text_input(
        "City Name",
        value="New Delhi",
        max_chars=CITY_MAX_CHARS,
        help="Enter your city to fetch live PM2.5, PM10, NO2, and 24-hour smog forecasts.",
    )
    household = st.selectbox(
        "Household Sensitivity",
        [
            "General Adult Household",
            "Family with Young Children",
            "Household with Seniors (60+)",
            "Asthma / Respiratory Sensitivity",
        ],
        help="Adjusts outdoor exposure thresholds and indoor air protection urgency.",
    )
    commute = st.selectbox(
        "Primary Daily Commute",
        [
            "Two-Wheeler / Scooter",
            "Private Petrol/Diesel Car",
            "Public Transit (Metro / Bus)",
            "Work From Home / Minimal Travel",
            "Walking / Cycling",
        ],
        help="Tailors low-emission commute swaps and peak-hour exposure advice.",
    )
    setup = st.selectbox(
        "Home Setup & Equipment",
        [
            "Apartment — No Air Purifier (Budget Hacks)",
            "Apartment — With HEPA Air Purifier",
            "Independent House — Natural Ventilation",
        ],
        help="Selects zero-cost vs. purifier-assisted indoor air quality interventions.",
    )
    return city, household, commute, setup


def render_sidebar() -> UserProfile:
    """Render sidebar controls and return user profile inputs.

    Returns:
        Populated ``UserProfile`` containing inputs and button state.
    """
    with st.sidebar:
        st.header("Household & Lifestyle Profile")
        city, household, commute, setup = _select_household_inputs()
        custom_notes = st.text_area(
            "Optional Daily Habits (Cooking, Exercise, School Run)",
            placeholder="e.g., Morning walk at 7 AM, heavy frying/tadka in evening",
            max_chars=CUSTOM_NOTES_MAX_CHARS,
            help="Optional details to personalize your routine (max 250 characters).",
        )
        generate_btn = st.button(
            "Generate Personalized Action Plan", type="primary", use_container_width=True
        )
    return UserProfile(
        city_input=city,
        household_group=household,
        commute_mode=commute,
        home_setup=setup,
        custom_notes=custom_notes,
        generate_btn=generate_btn,
    )


def render_live_snapshot(snapshot: AirQualitySnapshot, plan: AirQualityActionPlan) -> None:
    """Render live pollutant metrics, EPA severity badge, and diagnosis.

    Args:
        snapshot: Live air quality telemetry snapshot.
        plan: Generated household action plan.
    """
    st.header(f"Live Air Quality Snapshot: {snapshot.city_label}")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("US AQI", f"{snapshot.us_aqi:.0f}")
    m2.metric("PM2.5", f"{snapshot.pm2_5:.1f} µg/m³")
    m3.metric("NO2 (Traffic)", f"{snapshot.nitrogen_dioxide:.1f} µg/m³")
    m4.metric("Potential Exposure Cut", f"-{plan.estimated_exposure_reduction_pct}%")

    aqi_category, aqi_guidance = categorize_us_aqi(snapshot.us_aqi)
    st.info(
        f"**EPA Severity:** [{aqi_category}] {aqi_guidance}  \n"
        f"**Primary Smog Driver:** {snapshot.dominant_driver}  \n"
        f"**Cleanest 2-Hour Outdoor Window:** {snapshot.cleanest_window}"
    )
    st.markdown(f"**Health & Smog Diagnosis:** {plan.smog_diagnosis}")


def render_routine_tab(plan: AirQualityActionPlan) -> None:
    """Render time-blocked low-emission daily routine cards.

    Args:
        plan: Generated household action plan.
    """
    for block in plan.daily_routine:
        with st.container(border=True):
            st.subheader(f"{block.time_of_day}: {block.action_title}")
            st.write(block.recommendation)
            st.caption(f"Direct Impact: {block.direct_impact}")


def render_hacks_tab(plan: AirQualityActionPlan) -> None:
    """Render zero-cost and low-cost indoor air quality hack cards.

    Args:
        plan: Generated household action plan.
    """
    for hack in plan.indoor_air_hacks:
        with st.container(border=True):
            st.subheader(f"[{hack.cost_tier}] {hack.hack_title}")
            st.write(hack.steps)
            st.caption(f"Why It Works: {hack.why_it_works}")


def render_swaps_tab(plan: AirQualityActionPlan) -> None:
    """Render weekly CO2 savings metric and sustainable habit swap cards.

    Args:
        plan: Generated household action plan.
    """
    st.metric(
        "Estimated Weekly Household CO2 Avoided",
        f"{plan.weekly_co2_saved_kg:.1f} kg CO2/week",
    )
    for swap in plan.sustainable_alternatives:
        with st.container(border=True):
            st.markdown(f"**Swap:** {swap.current_habit} → **{swap.sustainable_alternative}**")
            st.caption(f"Impact: {swap.estimated_emission_cut}")


def _count_selected_exposure_habits(plan: AirQualityActionPlan) -> int:
    """Render exposure-protection checkboxes and return count of selected items."""
    st.subheader("Personal Exposure Protection Habits")
    selected = 0
    for idx, item in enumerate(plan.daily_routine):
        if st.checkbox(f"{item.time_of_day}: {item.action_title}", value=True, key=f"sim_r_{idx}"):
            selected += 1
    for idx, hack in enumerate(plan.indoor_air_hacks):
        if st.checkbox(f"[{hack.cost_tier}] {hack.hack_title}", value=True, key=f"sim_h_{idx}"):
            selected += 1
    return selected


def _count_selected_swaps(plan: AirQualityActionPlan) -> int:
    """Render sustainable-swap checkboxes and return count of selected items."""
    st.subheader("Community Emission-Cutting Swaps")
    selected = 0
    for idx, swap in enumerate(plan.sustainable_alternatives):
        label = f"Switch to: {swap.sustainable_alternative}"
        if st.checkbox(label, value=True, key=f"sim_s_{idx}"):
            selected += 1
    return selected


def _render_exposure_chart(
    snapshot: AirQualitySnapshot,
    active_exposure_pct: int,
    exp_selected: int,
    exp_total: int,
) -> None:
    """Render the Okabe-Ito Plotly comparison bar chart and plain-text summary."""
    effective_pm25 = round(snapshot.pm2_5 * (1 - active_exposure_pct / PERCENT_SCALE), 1)
    comp_fig = px.bar(
        x=["Unprotected Outdoor PM2.5", "With Selected Family Shield"],
        y=[snapshot.pm2_5, effective_pm25],
        color=["Unprotected Outdoor PM2.5", "With Selected Family Shield"],
        color_discrete_sequence=[OKABE_ITO_ALERT, OKABE_ITO_SAFE],
        labels={"x": "Scenario", "y": "Estimated PM2.5 Exposure (µg/m³)"},
        title="Estimated Personal PM2.5 Exposure Reduction",
    )
    comp_fig.update_layout(showlegend=False)
    st.plotly_chart(comp_fig, use_container_width=True)
    st.caption(
        f"Text Summary: Selecting {exp_selected}/{exp_total} exposure habits lowers "
        f"estimated personal PM2.5 exposure from {snapshot.pm2_5:.1f} µg/m³ "
        f"to {effective_pm25:.1f} µg/m³."
    )


def render_simulator_tab(snapshot: AirQualitySnapshot, plan: AirQualityActionPlan) -> None:
    """Render interactive What-If Habit Simulator with live metrics and chart.

    Args:
        snapshot: Live air quality telemetry snapshot.
        plan: Generated household action plan.
    """
    st.markdown("Select the habits your family commits to adopting this week:")
    c_left, c_right = st.columns(2)
    with c_left:
        exp_selected = _count_selected_exposure_habits(plan)
    with c_right:
        co2_selected = _count_selected_swaps(plan)

    exp_total = len(plan.daily_routine) + len(plan.indoor_air_hacks)
    sim = calculate_simulated_impact(
        max_exposure_pct=plan.estimated_exposure_reduction_pct,
        max_weekly_co2_kg=plan.weekly_co2_saved_kg,
        exposure_habits_selected=exp_selected,
        exposure_habits_total=exp_total,
        emission_swaps_selected=co2_selected,
        emission_swaps_total=len(plan.sustainable_alternatives),
    )

    s1, s2, s3 = st.columns(3)
    s1.metric("Active Exposure Shield", f"-{sim.active_exposure_pct}% PM2.5")
    s2.metric("Active CO2 Prevented", f"{sim.active_weekly_co2_kg:.1f} kg/week")
    s3.metric("Annual Tree Equivalent", f"{sim.annual_trees_equivalent:.1f} trees/yr")
    _render_exposure_chart(snapshot, sim.active_exposure_pct, exp_selected, exp_total)


def render_forecast_tab(snapshot: AirQualitySnapshot) -> None:
    """Render the 24-hour PM2.5 trend area chart and text summary.

    Args:
        snapshot: Live air quality telemetry snapshot.
    """
    if not snapshot.hourly_times or not snapshot.hourly_pm2_5:
        st.info("24-hour hourly PM2.5 forecast data is currently unavailable.")
        return

    hours = [t.split("T")[-1] for t in snapshot.hourly_times]
    fig = px.area(
        x=hours,
        y=snapshot.hourly_pm2_5,
        color_discrete_sequence=[OKABE_ITO_SAFE],
        labels={"x": "Local Time (Next 24 Hours)", "y": "PM2.5 (µg/m³)"},
        title=f"24-Hour PM2.5 Trend for {snapshot.city_label}",
    )
    st.plotly_chart(fig, use_container_width=True)
    st.caption(
        f"Text Summary: Over the next 24 hours, PM2.5 ranges from "
        f"{min(snapshot.hourly_pm2_5):.1f} µg/m³ to "
        f"{max(snapshot.hourly_pm2_5):.1f} µg/m³. "
        f"Best outdoor window: {snapshot.cleanest_window}."
    )


def render_checklist_section(
    snapshot: AirQualitySnapshot,
    plan: AirQualityActionPlan,
    translator: Callable[[str, str], str],
) -> None:
    """Render vernacular checklist translator and Markdown download button.

    Args:
        snapshot: Live air quality telemetry snapshot.
        plan: Generated household action plan.
        translator: Callable translating English Markdown into a selected language.
    """
    st.divider()
    st.header("Shareable Family Action Checklist")
    checklist_lang = st.radio(
        "Checklist Language",
        ["English", "Hindi", "Gujarati"],
        horizontal=True,
        help="Translate the family action plan so elders and household members can read it easily.",
    )
    report_md = format_markdown_report(snapshot, plan)
    if checklist_lang != "English":
        with st.spinner(f"Translating checklist to {checklist_lang}..."):
            report_md = translator(report_md, checklist_lang)

    with st.expander("Preview Printable / Shareable Checklist", expanded=False):
        st.markdown(report_md)

    st.download_button(
        label=f"Download Family Smog Plan ({checklist_lang} .md)",
        data=report_md,
        file_name=f"family_winter_smog_plan_{checklist_lang.lower()}.md",
        mime="text/markdown",
    )


def render_dashboard_tabs(snapshot: AirQualitySnapshot, plan: AirQualityActionPlan) -> None:
    """Render the five interactive dashboard tabs.

    Args:
        snapshot: Live air quality telemetry snapshot.
        plan: Generated household action plan.
    """
    t_routine, t_hacks, t_swaps, t_sim, t_forecast = st.tabs(
        [
            "Low-Emission Daily Routine",
            "Indoor Air Quality Hacks",
            "Sustainable Alternatives",
            "What-If Habit Simulator",
            "24-Hour PM2.5 Forecast",
        ]
    )
    with t_routine:
        render_routine_tab(plan)
    with t_hacks:
        render_hacks_tab(plan)
    with t_swaps:
        render_swaps_tab(plan)
    with t_sim:
        render_simulator_tab(snapshot, plan)
    with t_forecast:
        render_forecast_tab(snapshot)
