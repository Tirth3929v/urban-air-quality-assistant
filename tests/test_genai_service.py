"""Unit tests for services.genai_service generation, fallback, and translation."""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from services.aqi_service import AirQualitySnapshot
from services.genai_service import (
    AirQualityActionPlan,
    GenAIServiceError,
    _build_generation_config,
    _call_with_fallback,
    _create_gemini_client,
    generate_action_plan,
    translate_action_plan,
)


def test_generate_action_plan_missing_key_and_mocked(
    monkeypatch: pytest.MonkeyPatch,
    sample_snapshot: AirQualitySnapshot,
    sample_plan: AirQualityActionPlan,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY is missing"):
        generate_action_plan(sample_snapshot, "General", "Metro", "Apartment", "")

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        parsed=sample_plan, text=sample_plan.model_dump_json()
    )
    with patch("services.genai_service._create_gemini_client", return_value=mock_client):
        result = generate_action_plan(sample_snapshot, "General", "Metro", "Apartment", "Walk")
    assert result.estimated_exposure_reduction_pct == 35


def test_generate_action_plan_parses_json_when_parsed_is_none(
    monkeypatch: pytest.MonkeyPatch,
    sample_snapshot: AirQualitySnapshot,
    sample_plan: AirQualityActionPlan,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        parsed=None, text=sample_plan.model_dump_json()
    )
    with patch("services.genai_service._create_gemini_client", return_value=mock_client):
        result = generate_action_plan(sample_snapshot, "General", "Metro", "Apartment", "")
    assert result.estimated_exposure_reduction_pct == 35


def test_generate_action_plan_empty_response_raises(
    monkeypatch: pytest.MonkeyPatch,
    sample_snapshot: AirQualitySnapshot,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(parsed=None, text="")
    with (
        patch("services.genai_service._create_gemini_client", return_value=mock_client),
        pytest.raises(RuntimeError, match="empty response"),
    ):
        generate_action_plan(sample_snapshot, "General", "Metro", "Apartment", "")


def test_generate_action_plan_retries_on_truncated_json(
    monkeypatch: pytest.MonkeyPatch,
    sample_snapshot: AirQualitySnapshot,
    sample_plan: AirQualityActionPlan,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    calls: list[str] = []

    def fake_generate(*, model: str, **_kwargs: object) -> SimpleNamespace:
        calls.append(model)
        if len(calls) == 1:
            return SimpleNamespace(parsed=None, text='{"smog_diagnosis": "cut off')
        return SimpleNamespace(parsed=sample_plan, text=sample_plan.model_dump_json())

    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = fake_generate

    with (
        patch("services.genai_service._create_gemini_client", return_value=mock_client),
        patch("services.genai_service.time.sleep"),
    ):
        result = generate_action_plan(sample_snapshot, "General", "Metro", "Apartment", "")

    assert result == sample_plan
    assert calls == ["gemini-2.5-flash", "gemini-2.5-flash-lite"]


def test_translate_action_plan_validation_and_mocked(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValueError):
        translate_action_plan("# Plan", "Klingon")

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY is missing"):
        translate_action_plan("# Plan", "Hindi")

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(text="  # योजना  ")
    with patch("services.genai_service._create_gemini_client", return_value=mock_client):
        translated = translate_action_plan("# Plan", "Hindi")
    assert translated == "# योजना"


def test_translate_action_plan_empty_response_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(text="")
    with (
        patch("services.genai_service._create_gemini_client", return_value=mock_client),
        pytest.raises(RuntimeError, match="Translation returned empty output"),
    ):
        translate_action_plan("# Plan", "Hindi")


def test_call_with_fallback_behavior() -> None:
    calls: list[str] = []

    def flaky_model(model_name: str) -> str:
        calls.append(model_name)
        if model_name == "gemini-2.5-flash":
            raise RuntimeError("503 UNAVAILABLE: high demand")
        return f"success:{model_name}"

    result = _call_with_fallback(
        flaky_model,
        models=("gemini-2.5-flash", "gemini-2.5-flash-lite"),
        retry_delay_sec=0.0,
    )
    assert result == "success:gemini-2.5-flash-lite"
    assert calls == ["gemini-2.5-flash", "gemini-2.5-flash-lite"]

    auth_calls: list[str] = []

    def auth_fail(model_name: str) -> str:
        auth_calls.append(model_name)
        raise RuntimeError("401 UNAUTHENTICATED")

    with pytest.raises(RuntimeError, match="401 UNAUTHENTICATED"):
        _call_with_fallback(auth_fail, retry_delay_sec=0.0)
    assert auth_calls == ["gemini-2.5-flash"]

    assert issubclass(GenAIServiceError, RuntimeError)
    with pytest.raises(GenAIServiceError, match="No Gemini models configured"):
        _call_with_fallback(lambda _: "ok", models=())


def test_create_client_and_generation_config() -> None:
    with patch("services.genai_service.genai.Client") as mock_client_cls:
        _create_gemini_client("test-key")
    mock_client_cls.assert_called_once()
    kwargs = mock_client_cls.call_args.kwargs
    assert kwargs["api_key"] == "test-key"
    assert kwargs["http_options"].api_version == "v1beta"

    cfg_25 = _build_generation_config("gemini-2.5-flash", temperature=0.35, max_output_tokens=8192)
    cfg_20 = _build_generation_config("gemini-2.0-flash", temperature=0.35, max_output_tokens=8192)
    assert cfg_25.thinking_config is not None
    assert cfg_25.thinking_config.thinking_budget == 0
    assert cfg_20.thinking_config is None
