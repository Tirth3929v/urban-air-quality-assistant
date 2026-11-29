"""Markdown report builder for downloadable family smog action plans."""

from models.schemas import AirQualityActionPlan, AirQualitySnapshot
from services.aqi_service import categorize_us_aqi


def _build_header_lines(snapshot: AirQualitySnapshot, plan: AirQualityActionPlan) -> list[str]:
    """Build Markdown title, live telemetry summary, and smog diagnosis lines."""
    aqi_category, _ = categorize_us_aqi(snapshot.us_aqi)
    return [
        f"# Family Winter Smog Action Plan — {snapshot.city_label}",
        (
            f"- **US AQI:** {snapshot.us_aqi:.0f} ({aqi_category}) | "
            f"**PM2.5:** {snapshot.pm2_5:.1f} µg/m³ | "
            f"**NO2:** {snapshot.nitrogen_dioxide:.1f} µg/m³"
        ),
        f"- **Dominant Smog Driver:** {snapshot.dominant_driver}",
        f"- **Best 2-Hour Outdoor Window:** {snapshot.cleanest_window}",
        f"- **Estimated Exposure Reduction:** {plan.estimated_exposure_reduction_pct}%",
        f"- **Estimated Weekly CO2 Saved:** {plan.weekly_co2_saved_kg:.1f} kg\n",
        f"## Smog Diagnosis\n{plan.smog_diagnosis}\n",
    ]


def format_markdown_report(snapshot: AirQualitySnapshot, plan: AirQualityActionPlan) -> str:
    """Build a downloadable Markdown summary for families.

    Args:
        snapshot: Measured air quality telemetry and 24-hour forecast metadata.
        plan: Structured Gemini action plan generated for the household.

    Returns:
        Formatted Markdown report containing readings, routines, hacks, and swaps.
    """
    lines = [*_build_header_lines(snapshot, plan), "## Low-Emission Daily Routine"]
    lines.extend(
        f"- **{item.time_of_day} — {item.action_title}:** {item.recommendation} "
        f"*(Impact: {item.direct_impact})*"
        for item in plan.daily_routine
    )
    lines.append("\n## Indoor Air Quality Hacks")
    lines.extend(
        f"- **[{hack.cost_tier}] {hack.hack_title}:** {hack.steps} *(Why: {hack.why_it_works})*"
        for hack in plan.indoor_air_hacks
    )
    lines.append("\n## Sustainable Alternatives")
    lines.extend(
        f"- **{swap.current_habit} → {swap.sustainable_alternative}:** "
        f"{swap.estimated_emission_cut}"
        for swap in plan.sustainable_alternatives
    )
    return "\n".join(lines)
