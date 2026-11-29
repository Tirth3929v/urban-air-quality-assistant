"""Shared pytest fixtures for air quality snapshots and action plans."""

import pytest

from services.aqi_service import AirQualitySnapshot
from services.genai_service import AirQualityActionPlan


@pytest.fixture()
def sample_snapshot() -> AirQualitySnapshot:
    """Return a representative AirQualitySnapshot fixture."""
    return AirQualitySnapshot(
        city_label="New Delhi, Delhi, India",
        latitude=28.6139,
        longitude=77.2090,
        us_aqi=185.0,
        pm2_5=112.5,
        pm10=190.0,
        nitrogen_dioxide=68.0,
        carbon_monoxide=950.0,
        ozone=32.0,
        dominant_driver="Traffic & Combustion Smog (High PM2.5 + NO2)",
        cleanest_window="14:00 – 15:00 (Avg PM2.5: 45.0 µg/m³)",
        hourly_times=("2026-11-27T14:00", "2026-11-27T15:00"),
        hourly_pm2_5=(40.0, 50.0),
    )


@pytest.fixture()
def sample_plan() -> AirQualityActionPlan:
    """Return a representative AirQualityActionPlan fixture."""
    return AirQualityActionPlan.model_validate(
        {
            "smog_diagnosis": "High morning PM2.5 due to winter inversion.",
            "estimated_exposure_reduction_pct": 35,
            "weekly_co2_saved_kg": 8.5,
            "daily_routine": [
                {
                    "time_of_day": "Morning",
                    "action_title": "Delay outdoor walk",
                    "recommendation": "Shift walk to 2 PM cleanest window.",
                    "direct_impact": "Cuts peak PM2.5 inhalation by ~30%.",
                }
            ],
            "indoor_air_hacks": [
                {
                    "hack_title": "Wet mopping",
                    "cost_tier": "Zero-Cost",
                    "steps": "Mop floors with damp cloth instead of dry broom.",
                    "why_it_works": "Prevents settled PM10 dust resuspension.",
                }
            ],
            "sustainable_alternatives": [
                {
                    "current_habit": "Solo petrol scooter commute",
                    "sustainable_alternative": "Metro + e-rickshaw last mile",
                    "estimated_emission_cut": "4.2 kg CO2/week saved",
                }
            ],
        }
    )
