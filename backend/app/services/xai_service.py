"""xAI (Grok) adapter. All provider-specific details are isolated in this module."""

import logging
import time
from collections.abc import Callable
from typing import Any

import httpx
from pydantic import ValidationError

from app.core.config import Settings
from app.core.errors import (
    AIProviderError,
    AIRateLimitError,
    AITimeoutError,
    AppError,
    ConfigurationError,
)
from app.models.schemas import TokenUsage
from app.services.llm_provider import LLMResult

logger = logging.getLogger(__name__)

_HTTP_OK = 200
_HTTP_RATE_LIMITED = 429
_HTTP_SERVER_ERROR = 500


class XAIService:
    """Calls xAI's OpenAI-compatible chat completions endpoint with retries."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._settings = settings
        self._client = client or httpx.Client(timeout=httpx.Timeout(settings.xai_timeout_seconds))
        self._sleep = sleep

    @property
    def model_name(self) -> str:
        return self._settings.xai_model

    def close(self) -> None:
        self._client.close()

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        json_mode: bool = False,
    ) -> LLMResult:
        payload: dict[str, Any] = {
            "model": self._settings.xai_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self._settings.xai_temperature if temperature is None else temperature,
            "max_tokens": max_tokens or self._settings.xai_max_output_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        return self._parse_completion(self._post_with_retries(payload))

    def summarize(self, system_prompt: str, user_prompt: str) -> LLMResult:
        return self.generate(
            system_prompt, user_prompt, json_mode=self._settings.xai_json_mode
        )

    # --- internals ---------------------------------------------------------------
    def _require_api_key(self) -> str:
        secret = self._settings.xai_api_key
        key = secret.get_secret_value().strip() if secret else ""
        if not key:
            raise ConfigurationError()
        return key

    def _post_with_retries(self, payload: dict[str, Any]) -> httpx.Response:
        api_key = self._require_api_key()
        url = f"{self._settings.xai_base_url.rstrip('/')}/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}"}
        attempts = self._settings.xai_max_retries + 1

        for attempt in range(1, attempts + 1):
            started = time.perf_counter()
            error: AppError
            retryable = True
            try:
                response = self._client.post(url, json=payload, headers=headers)
            except httpx.TimeoutException:
                status, error = "timeout", AITimeoutError()
            except httpx.HTTPError:
                status, error = "network_error", AIProviderError()
            else:
                status = str(response.status_code)
                if response.status_code == _HTTP_OK:
                    self._log(attempt, status, started)
                    return response
                error, retryable = self._error_for_status(response.status_code)

            self._log(attempt, status, started)
            if not retryable or attempt == attempts:
                raise error
            self._sleep(self._settings.xai_retry_backoff_seconds * 2 ** (attempt - 1))
        raise AIProviderError()  # pragma: no cover - loop always returns or raises

    @staticmethod
    def _error_for_status(status_code: int) -> tuple[AppError, bool]:
        if status_code == _HTTP_RATE_LIMITED:
            return AIRateLimitError(), True
        if status_code >= _HTTP_SERVER_ERROR:
            return AIProviderError(), True
        return AIProviderError(), False  # 4xx (bad request, auth): retrying will not help

    def _log(self, attempt: int, status: str, started: float) -> None:
        logger.info(
            "xai_request",
            extra={
                "attempt": attempt,
                "xai_status": status,
                "model": self._settings.xai_model,
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            },
        )

    def _parse_completion(self, response: httpx.Response) -> LLMResult:
        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError):
            logger.error("xai_unexpected_response_shape")
            raise AIProviderError("The AI provider returned an unexpected response.") from None
        return LLMResult(
            text=content or "",
            usage=self._parse_usage(data.get("usage")),
            model=str(data.get("model") or self._settings.xai_model),
        )

    @staticmethod
    def _parse_usage(raw: Any) -> TokenUsage:
        try:
            return TokenUsage.model_validate(raw or {})
        except ValidationError:
            return TokenUsage()
