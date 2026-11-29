"""Markdown report builder for downloadable family smog action plans."""

from services.aqi_service import AirQualitySnapshot, categorize_us_aqi
from services.genai_service import AirQualityActionPlan


def format_markdown_report(
    snapshot: AirQualitySnapshot, plan: AirQualityActionPlan
) -> str:
    """Build a downloadable Markdown summary for families.

    Args:
        snapshot: Measured air quality telemetry and 24-hour forecast metadata.
        plan: Structured Gemini action plan generated for the household.

    Returns:
        A formatted Markdown document containing live readings, routines,
        indoor air hacks, and sustainable habit swaps.
    """
    aqi_category, _ = categorize_us_aqi(snapshot.us_aqi)
    lines = [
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
        "## Low-Emission Daily Routine",
    ]
    for item in plan.daily_routine:
        lines.append(
            f"- **{item.time_of_day} — {item.action_title}:** {item.recommendation} "
            f"*(Impact: {item.direct_impact})*"
        )
    lines.append("\n## Indoor Air Quality Hacks")
    for hack in plan.indoor_air_hacks:
        lines.append(
            f"- **[{hack.cost_tier}] {hack.hack_title}:** {hack.steps} *(Why: {hack.why_it_works})*"
        )
    lines.append("\n## Sustainable Alternatives")
    for swap in plan.sustainable_alternatives:
        lines.append(
            f"- **{swap.current_habit} → {swap.sustainable_alternative}:** "
            f"{swap.estimated_emission_cut}"
        )
    return "\n".join(lines)
