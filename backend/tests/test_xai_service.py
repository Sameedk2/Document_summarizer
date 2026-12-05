"""XAIService tests. The xAI API is always mocked with httpx.MockTransport."""

import json

import httpx
import pytest

from app.core.config import Settings
from app.core.errors import (
    AIProviderError,
    AIRateLimitError,
    AITimeoutError,
    ConfigurationError,
)
from app.services.xai_service import XAIService


def make_service(handler, **settings_overrides) -> tuple[XAIService, list[float]]:
    settings = Settings(
        _env_file=None,
        xai_api_key=settings_overrides.pop("xai_api_key", "secret-key"),
        xai_max_retries=2,
        xai_retry_backoff_seconds=0.5,
        **settings_overrides,
    )
    client = httpx.Client(transport=httpx.MockTransport(handler))
    sleeps: list[float] = []
    return XAIService(settings, client=client, sleep=sleeps.append), sleeps


def ok_response(content: str = '{"a": 1}') -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "model": "grok-test",
            "choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10},
        },
    )


def test_success_parses_text_usage_and_sends_expected_request():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        seen["url"] = str(request.url)
        return ok_response()

    service, _ = make_service(handler)
    result = service.summarize("system", "user")

    assert result.text == '{"a": 1}'
    assert result.usage.total_tokens == 10
    assert seen["auth"] == "Bearer secret-key"
    assert seen["url"] == "https://api.x.ai/v1/chat/completions"
    assert seen["body"]["response_format"] == {"type": "json_object"}
    assert seen["body"]["temperature"] == 0.2
    assert seen["body"]["messages"][0] == {"role": "system", "content": "system"}


def test_generate_without_json_mode_omits_response_format():
    bodies = []

    def handler(request):
        bodies.append(json.loads(request.content))
        return ok_response("free text")

    service, _ = make_service(handler)
    assert service.generate("s", "u", temperature=0.9).text == "free text"
    assert "response_format" not in bodies[0] and bodies[0]["temperature"] == 0.9


def test_missing_api_key_raises_configuration_error_without_calling_api():
    calls = []
    service, _ = make_service(lambda r: calls.append(r) or ok_response(), xai_api_key=None)
    with pytest.raises(ConfigurationError):
        service.summarize("s", "u")
    assert calls == []


def test_blank_api_key_is_treated_as_missing():
    service, _ = make_service(lambda r: ok_response(), xai_api_key="   ")
    with pytest.raises(ConfigurationError):
        service.summarize("s", "u")


def test_retries_on_500_then_succeeds_with_exponential_backoff():
    responses = iter([httpx.Response(500), httpx.Response(503), ok_response()])
    service, sleeps = make_service(lambda r: next(responses))
    assert service.summarize("s", "u").text
    assert sleeps == [0.5, 1.0]


def test_persistent_429_raises_rate_limit_error_after_retries():
    count = []
    service, sleeps = make_service(lambda r: count.append(1) or httpx.Response(429))
    with pytest.raises(AIRateLimitError):
        service.summarize("s", "u")
    assert len(count) == 3 and len(sleeps) == 2


def test_timeout_is_retried_then_raises_timeout_error():
    def handler(request):
        raise httpx.ReadTimeout("slow", request=request)

    service, sleeps = make_service(handler)
    with pytest.raises(AITimeoutError):
        service.summarize("s", "u")
    assert len(sleeps) == 2


def test_network_error_raises_provider_error():
    def handler(request):
        raise httpx.ConnectError("down", request=request)

    service, _ = make_service(handler)
    with pytest.raises(AIProviderError):
        service.summarize("s", "u")


@pytest.mark.parametrize("status", [400, 401, 403, 404])
def test_client_errors_are_not_retried(status):
    count = []
    service, sleeps = make_service(lambda r: count.append(1) or httpx.Response(status))
    with pytest.raises(AIProviderError):
        service.summarize("s", "u")
    assert len(count) == 1 and sleeps == []


@pytest.mark.parametrize(
    "body",
    [{"choices": []}, {"unexpected": True}, {"choices": [{"message": {}}]}],
)
def test_malformed_provider_envelope_raises_provider_error(body):
    service, _ = make_service(lambda r: httpx.Response(200, json=body))
    with pytest.raises(AIProviderError):
        service.summarize("s", "u")


def test_non_json_provider_body_raises_provider_error():
    service, _ = make_service(lambda r: httpx.Response(200, text="<html>oops</html>"))
    with pytest.raises(AIProviderError):
        service.summarize("s", "u")


def test_null_content_becomes_empty_text_and_bad_usage_is_ignored():
    body = {"choices": [{"message": {"content": None}}], "usage": {"prompt_tokens": "lots"}}
    service, _ = make_service(lambda r: httpx.Response(200, json=body))
    result = service.summarize("s", "u")
    assert result.text == "" and result.usage.total_tokens == 0


def test_api_key_never_appears_in_logs(caplog):
    caplog.set_level("DEBUG")
    service, _ = make_service(lambda r: ok_response())
    service.summarize("s", "u")
    assert "secret-key" not in caplog.text
