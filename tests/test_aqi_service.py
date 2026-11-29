"""Unit tests for services.aqi_service telemetry, categorization, and window selection."""

from unittest.mock import MagicMock

import pytest
import requests

from services.aqi_service import (
    AirQualityDataError,
    AirQualitySnapshot,
    categorize_us_aqi,
    classify_pollutant_driver,
    fetch_air_quality,
    find_cleanest_two_hour_window,
)


def test_classify_pollutant_driver_all_tiers() -> None:
    assert "Traffic" in classify_pollutant_driver(pm2_5=45.0, pm10=70.0, no2=65.0)
    assert "Inversion" in classify_pollutant_driver(pm2_5=95.0, pm10=120.0, no2=20.0)
    assert "Coarse Dust" in classify_pollutant_driver(pm2_5=30.0, pm10=90.0, no2=20.0)
    assert "Moderate" in classify_pollutant_driver(pm2_5=30.0, pm10=50.0, no2=20.0)
    assert "Low-to-Fair" in classify_pollutant_driver(pm2_5=10.0, pm10=20.0, no2=10.0)


def test_categorize_us_aqi_all_tiers() -> None:
    assert categorize_us_aqi(25)[0] == "Good"
    assert categorize_us_aqi(75)[0] == "Moderate"
    assert categorize_us_aqi(125)[0] == "Unhealthy for Sensitive Groups"
    assert categorize_us_aqi(175)[0] == "Unhealthy"
    assert categorize_us_aqi(250)[0] == "Very Unhealthy"
    assert categorize_us_aqi(350)[0] == "Hazardous"


def test_find_cleanest_two_hour_window_and_edge_case() -> None:
    times = ["2026-11-26T08:00", "2026-11-26T09:00", "2026-11-26T14:00", "2026-11-26T15:00"]
    pm25 = [140.0, 130.0, 40.0, 50.0]
    window = find_cleanest_two_hour_window(times, pm25)
    assert "14:00 – 15:00" in window
    assert "45.0 µg/m³" in window
    assert find_cleanest_two_hour_window(["2026-11-26T08:00"], [50.0]) == (
        "Insufficient forecast window"
    )


def test_fetch_air_quality_mocked_success_and_clamping() -> None:
    geo_resp = MagicMock()
    geo_resp.json.return_value = {
        "results": [
            {
                "name": "Surat",
                "admin1": "Gujarat",
                "country": "India",
                "latitude": 21.17,
                "longitude": 72.83,
            }
        ]
    }
    aq_resp = MagicMock()
    aq_resp.json.return_value = {
        "current": {
            "us_aqi": -10,
            "pm2_5": 60.0,
            "pm10": 95.0,
            "nitrogen_dioxide": 30.0,
            "carbon_monoxide": 400.0,
            "ozone": 25.0,
        },
        "hourly": {
            "time": ["2026-11-27T08:00", "2026-11-27T09:00"],
            "pm2_5": [-5.0, 25.0],
        },
    }
    mock_session = MagicMock(spec=requests.Session)
    mock_session.get.side_effect = [geo_resp, aq_resp]

    snapshot = fetch_air_quality("Surat", session=mock_session)
    assert snapshot.city_label == "Surat, Gujarat, India"
    assert snapshot.us_aqi == 0.0
    assert snapshot.hourly_pm2_5[0] == 0.0


def test_fetch_air_quality_empty_geocoding_raises() -> None:
    geo_resp = MagicMock()
    geo_resp.json.return_value = {"results": []}
    mock_session = MagicMock(spec=requests.Session)
    mock_session.get.return_value = geo_resp

    with pytest.raises(ValueError, match="Could not find coordinates"):
        fetch_air_quality("NowhereCity", session=mock_session)


def test_fetch_air_quality_aligns_upcoming_24h_window() -> None:
    geo_resp = MagicMock()
    geo_resp.json.return_value = {
        "results": [{"name": "Delhi", "country": "India", "latitude": 28.6, "longitude": 77.2}]
    }
    aq_resp = MagicMock()
    aq_resp.json.return_value = {
        "current": {"time": "2026-11-27T10:15", "us_aqi": 150, "pm2_5": 60.0},
        "hourly": {
            "time": [
                "2026-11-27T08:00",
                "2026-11-27T09:00",
                "2026-11-27T10:00",
                "2026-11-27T11:00",
            ],
            "pm2_5": [10.0, 10.0, 50.0, 40.0],
        },
    }
    mock_session = MagicMock(spec=requests.Session)
    mock_session.get.side_effect = [geo_resp, aq_resp]

    snapshot = fetch_air_quality("Delhi", session=mock_session)
    assert snapshot.hourly_times == ("2026-11-27T10:00", "2026-11-27T11:00")
    assert "10:00 – 11:00" in snapshot.cleanest_window


def test_air_quality_snapshot_is_hashable(sample_snapshot: AirQualitySnapshot) -> None:
    assert isinstance(hash(sample_snapshot), int)


def test_fetch_air_quality_http_error_raises_data_error() -> None:
    mock_session = MagicMock(spec=requests.Session)
    mock_session.get.side_effect = requests.ConnectionError("network unreachable")
    with pytest.raises(AirQualityDataError, match="air quality telemetry service"):
        fetch_air_quality("Delhi", session=mock_session)
