"""Dedicated domain schemas for air quality telemetry, user profiles, and GenAI plans."""

from dataclasses import dataclass

from pydantic import BaseModel, Field


@dataclass(frozen=True)
class AirQualitySnapshot:
    """Structured container for current and 24-hour forecast air quality.

    Attributes:
        city_label: Resolved display label for the geocoded city.
        latitude: City latitude in decimal degrees.
        longitude: City longitude in decimal degrees.
        us_aqi: Current US EPA Air Quality Index value.
        pm2_5: Fine particulate matter concentration in µg/m³.
        pm10: Coarse particulate matter concentration in µg/m³.
        nitrogen_dioxide: Nitrogen dioxide concentration in µg/m³.
        carbon_monoxide: Carbon monoxide concentration in µg/m³.
        ozone: Ozone concentration in µg/m³.
        dominant_driver: Classified primary local smog driver label.
        cleanest_window: Optimal consecutive 2-hour outdoor window summary.
        hourly_times: Tuple of ISO timestamp strings for upcoming 24h forecast.
        hourly_pm2_5: Tuple of forecasted PM2.5 concentrations in µg/m³.
    """

    city_label: str
    latitude: float
    longitude: float
    us_aqi: float
    pm2_5: float
    pm10: float
    nitrogen_dioxide: float
    carbon_monoxide: float
    ozone: float
    dominant_driver: str
    cleanest_window: str
    hourly_times: tuple[str, ...]
    hourly_pm2_5: tuple[float, ...]


@dataclass(frozen=True)
class UserProfile:
    """User-selected household profile and submission state from the sidebar.

    Attributes:
        city_input: Raw city string entered by the user.
        household_group: Selected household vulnerability profile.
        commute_mode: Primary daily commute mode.
        home_setup: Home ventilation and purifier setup.
        custom_notes: Optional household schedule or lifestyle notes.
        generate_btn: Whether the generate button was clicked in the current run.
    """

    city_input: str
    household_group: str
    commute_mode: str
    home_setup: str
    custom_notes: str
    generate_btn: bool


class DailyRoutineItem(BaseModel):
    """Time-blocked daily routine recommendation."""

    time_of_day: str = Field(description="Morning, Afternoon, or Evening")
    action_title: str = Field(description="Concise actionable habit title")
    recommendation: str = Field(description="Specific low-emission & low-exposure step")
    direct_impact: str = Field(description="Quantified exposure or emission impact explanation")


class IndoorHackItem(BaseModel):
    """Actionable indoor air quality intervention."""

    hack_title: str = Field(description="Short title of the indoor air hack")
    cost_tier: str = Field(description="Zero-Cost or Low-Cost")
    steps: str = Field(description="Practical implementation instructions")
    why_it_works: str = Field(description="Scientific/air-quality impact explanation")


class SustainableSwapItem(BaseModel):
    """Everyday sustainable alternative to lower urban emissions."""

    current_habit: str = Field(description="Typical high-emission urban habit")
    sustainable_alternative: str = Field(description="Practical eco-friendly swap")
    estimated_emission_cut: str = Field(description="Estimated CO2/PM reduction per week")


class AirQualityActionPlan(BaseModel):
    """Complete structured household action plan returned by Gemini."""

    smog_diagnosis: str = Field(
        description="2-sentence plain-language summary of current local smog risks"
    )
    estimated_exposure_reduction_pct: int = Field(
        description="Estimated personal PM2.5 exposure reduction % if plan is followed (10-70)"
    )
    weekly_co2_saved_kg: float = Field(
        description="Estimated weekly household CO2 emissions avoided in kg"
    )
    daily_routine: list[DailyRoutineItem] = Field(description="3 time-blocked daily actions")
    indoor_air_hacks: list[IndoorHackItem] = Field(
        description="3 tailored indoor air quality hacks"
    )
    sustainable_alternatives: list[SustainableSwapItem] = Field(
        description="3 sustainable habit swaps"
    )
