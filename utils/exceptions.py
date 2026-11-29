"""Unified domain exception hierarchy for the Urban Air Quality Assistant."""


class UrbanAirQualityError(Exception):
    """Base exception for all domain errors in the Urban Air Quality Assistant."""


class InputValidationError(UrbanAirQualityError, ValueError):
    """Raised when user-supplied input fails allowlist validation."""


class AirQualityDataError(UrbanAirQualityError, RuntimeError):
    """Raised when live air quality telemetry cannot be retrieved or parsed."""


class GenAIServiceError(UrbanAirQualityError, RuntimeError):
    """Raised when the Gemini API cannot be configured or returns invalid/empty output."""
