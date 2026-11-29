"""Live geocoding and air quality data retrieval via Open-Meteo."""

import logging
from collections.abc import Sequence
from typing import Any

import requests

from models.schemas import AirQualitySnapshot as AirQualitySnapshot
from utils.exceptions import AirQualityDataError

__all__ = [
    "AirQualityDataError",
    "AirQualitySnapshot",
    "categorize_us_aqi",
    "classify_pollutant_driver",
    "fetch_air_quality",
    "find_cleanest_two_hour_window",
]

logger = logging.getLogger(__name__)

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
REQUEST_TIMEOUT_SECONDS = 10
FORECAST_HORIZON_HOURS = 24
FORECAST_DAYS = 2
ISO_HOUR_PREFIX_LENGTH = 13

EPA_GOOD_MAX = 50.0
EPA_MODERATE_MAX = 100.0
EPA_SENSITIVE_MAX = 150.0
EPA_UNHEALTHY_MAX = 200.0
EPA_VERY_UNHEALTHY_MAX = 300.0

TRAFFIC_NO2_THRESHOLD = 60.0
TRAFFIC_PM25_THRESHOLD = 35.0
SEVERE_PM25_THRESHOLD = 55.0
COARSE_DUST_RATIO = 2.2
COARSE_PM10_THRESHOLD = 80.0
MODERATE_PM25_THRESHOLD = 25.0

_HTTP_SESSION = requests.Session()
_HTTP_SESSION.headers.update({"User-Agent": "UrbanAirQualityAssistant/1.0"})


def categorize_us_aqi(us_aqi: float) -> tuple[str, str]:
    """Return the standard US EPA AQI category and plain-language health guidance.

    Args:
        us_aqi: Current US EPA Air Quality Index value.

    Returns:
        A tuple of ``(category_label, health_guidance)``.
    """
    if us_aqi <= EPA_GOOD_MAX:
        return ("Good", "Air quality is satisfactory with little or no risk.")
    if us_aqi <= EPA_MODERATE_MAX:
        return ("Moderate", "Acceptable air quality; sensitive groups should limit long exertion.")
    if us_aqi <= EPA_SENSITIVE_MAX:
        return (
            "Unhealthy for Sensitive Groups",
            "Children, seniors, and asthma patients should reduce prolonged outdoor exertion.",
        )
    if us_aqi <= EPA_UNHEALTHY_MAX:
        return ("Unhealthy", "Everyone may begin to experience health effects; limit outdoor time.")
    if us_aqi <= EPA_VERY_UNHEALTHY_MAX:
        return ("Very Unhealthy", "Health alert: avoid prolonged outdoor exertion; seal windows.")
    return ("Hazardous", "Emergency conditions: remain indoors with air filtration if possible.")


def classify_pollutant_driver(pm2_5: float, pm10: float, no2: float) -> str:
    """Identify the primary smog driver from pollutant ratios.

    Args:
        pm2_5: Fine particulate matter concentration (µg/m³).
        pm10: Coarse particulate matter concentration (µg/m³).
        no2: Nitrogen dioxide concentration (µg/m³).

    Returns:
        Human-readable label describing the dominant local smog source.
    """
    if no2 >= TRAFFIC_NO2_THRESHOLD and pm2_5 >= TRAFFIC_PM25_THRESHOLD:
        return "Traffic & Combustion Smog (High PM2.5 + NO2)"
    if pm2_5 >= SEVERE_PM25_THRESHOLD:
        return "Severe Fine Particulate / Winter Inversion Haze (High PM2.5)"
    if pm10 > pm2_5 * COARSE_DUST_RATIO and pm10 >= COARSE_PM10_THRESHOLD:
        return "Coarse Dust & Construction Particulates (High PM10)"
    if pm2_5 >= MODERATE_PM25_THRESHOLD:
        return "Moderate Urban Particulate Accumulation"
    return "Low-to-Fair Baseline Urban Air"


def find_cleanest_two_hour_window(times: Sequence[str], pm25_values: Sequence[float]) -> str:
    """Find the consecutive 2-hour window with the lowest average PM2.5 in the next 24h.

    Args:
        times: Sequence of ISO timestamp strings for upcoming hourly slots.
        pm25_values: Sequence of hourly PM2.5 values (µg/m³) aligned with ``times``.

    Returns:
        Formatted time window and average PM2.5 string.
    """
    horizon = min(FORECAST_HORIZON_HOURS, len(times), len(pm25_values))
    if horizon < 2:
        return "Insufficient forecast window"

    best_idx = 0
    best_avg = float("inf")
    for idx in range(horizon - 1):
        pair_avg = (pm25_values[idx] + pm25_values[idx + 1]) / 2.0
        if pair_avg < best_avg:
            best_avg = pair_avg
            best_idx = idx

    start_hour = times[best_idx].split("T")[-1]
    end_hour = times[best_idx + 1].split("T")[-1]
    return f"{start_hour} – {end_hour} (Avg PM2.5: {best_avg:.1f} µg/m³)"


def _geocode_city(city: str, http: requests.Session) -> tuple[str, float, float]:
    """Resolve city name to a display label and geographic coordinates."""
    geo_params: dict[str, str | int] = {
        "name": city,
        "count": 1,
        "language": "en",
        "format": "json",
    }
    geo_resp = http.get(GEOCODE_URL, params=geo_params, timeout=REQUEST_TIMEOUT_SECONDS)
    geo_resp.raise_for_status()
    results = geo_resp.json().get("results")
    if not results:
        logger.warning("Geocoding returned no results for validated city input.")
        raise ValueError(f"Could not find coordinates for '{city}'. Try a major nearby city.")

    place = results[0]
    label_parts = [place.get("name", city), place.get("admin1"), place.get("country")]
    label = ", ".join(p for p in label_parts if p)
    return label, float(place["latitude"]), float(place["longitude"])


def _align_upcoming_forecast(
    current: dict[str, Any], hourly: dict[str, Any]
) -> tuple[tuple[str, ...], tuple[float, ...]]:
    """Slice 24 upcoming forecast hours starting at the current local hour."""
    raw_times: list[str] = hourly.get("time", [])
    raw_pm25: list[Any] = hourly.get("pm2_5", [])
    current_time = str(current.get("time") or "")
    start_idx = 0
    if current_time:
        hour_prefix = current_time[:ISO_HOUR_PREFIX_LENGTH]
        start_idx = next(
            (idx for idx, ts in enumerate(raw_times) if str(ts).startswith(hour_prefix)), 0
        )
    slice_end = start_idx + FORECAST_HORIZON_HOURS
    times = tuple(raw_times[start_idx:slice_end])
    pm25 = tuple(max(0.0, float(v or 0.0)) for v in raw_pm25[start_idx:slice_end])
    return times, pm25


def fetch_air_quality(city: str, session: requests.Session | None = None) -> AirQualitySnapshot:
    """Geocode a city and fetch live plus 24-hour air quality data.

    Args:
        city: Validated city name to geocode.
        session: Optional HTTP session for connection pooling or test mocking.

    Returns:
        AirQualitySnapshot containing current pollutant levels and upcoming 24h forecast.

    Raises:
        ValueError: If geocoding returns no matching coordinates.
        AirQualityDataError: If Open-Meteo API calls fail.
    """
    http = session or _HTTP_SESSION
    try:
        city_label, lat, lon = _geocode_city(city, http)
        aq_params: dict[str, str | float | int] = {
            "latitude": lat,
            "longitude": lon,
            "current": "us_aqi,pm2_5,pm10,nitrogen_dioxide,carbon_monoxide,ozone",
            "hourly": "pm2_5",
            "forecast_days": FORECAST_DAYS,
            "timezone": "auto",
        }
        aq_resp = http.get(AIR_QUALITY_URL, params=aq_params, timeout=REQUEST_TIMEOUT_SECONDS)
        aq_resp.raise_for_status()
    except requests.RequestException as exc:
        logger.warning("Open-Meteo telemetry request failed: %s", type(exc).__name__)
        raise AirQualityDataError("Unable to reach the air quality telemetry service.") from exc

    aq_data: dict[str, Any] = aq_resp.json()
    current = aq_data.get("current", {})
    times, hourly_pm25 = _align_upcoming_forecast(current, aq_data.get("hourly", {}))
    pm2_5 = max(0.0, float(current.get("pm2_5") or 0.0))
    pm10 = max(0.0, float(current.get("pm10") or 0.0))
    no2 = max(0.0, float(current.get("nitrogen_dioxide") or 0.0))

    return AirQualitySnapshot(
        city_label=city_label,
        latitude=lat,
        longitude=lon,
        us_aqi=max(0.0, float(current.get("us_aqi") or 0.0)),
        pm2_5=pm2_5,
        pm10=pm10,
        nitrogen_dioxide=no2,
        carbon_monoxide=max(0.0, float(current.get("carbon_monoxide") or 0.0)),
        ozone=max(0.0, float(current.get("ozone") or 0.0)),
        dominant_driver=classify_pollutant_driver(pm2_5, pm10, no2),
        cleanest_window=find_cleanest_two_hour_window(times, hourly_pm25),
        hourly_times=times,
        hourly_pm2_5=hourly_pm25,
    )
