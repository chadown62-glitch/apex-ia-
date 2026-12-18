"""Experimental text-only ModelProvider for an explicitly configured local LM Studio.

Loopback HTTP only; no tools, shell, remote endpoint or streaming. Model output
is text returned to the existing host; it is not an executable instruction.
"""
from __future__ import annotations

import math
import time
from http.client import HTTPException
from urllib.error import URLError
from urllib.parse import urlsplit

from apex.config.schema import ModelEndpoint
from apex.errors import ModelProviderError, TimeoutExceeded
from apex.local_model_probe import LocalChatProbe
from apex.models.model import GenerationRequest, GenerationResult, ModelCapabilityReport
from apex.models.provider import ModelProvider
from apex.obs.capability import CapabilityStatus
from apex.obs.status import Measurement


def _port(url: str) -> int:
    parts = urlsplit(url)
    if (
        parts.scheme != "http" or parts.hostname not in ("127.0.0.1", "localhost")
        or parts.username is not None or parts.password is not None
        or parts.query or parts.fragment or parts.path not in ("", "/", "/v1", "/v1/")
    ):
        raise ValueError("LM Studio requires an explicit loopback HTTP endpoint")
    if parts.port is None or not 1 <= parts.port <= 65535:
        raise ValueError("explicit local port required")
    return parts.port


def _measurement(value: int | None) -> Measurement:
    return Measurement.unknown() if value is None else Measurement.real(value)


class LMStudioProvider(ModelProvider):
    def __init__(self, endpoint: ModelEndpoint, *, api_token: str | None = None) -> None:
        self._endpoint = endpoint
        self._port = _port(endpoint.url)
        self._api_token = api_token

    def _probe(self, timeout: float) -> LocalChatProbe:
        return LocalChatProbe(self._endpoint.served_model, port=self._port,
                              timeout=timeout, api_token=self._api_token)

    def detect(self) -> ModelCapabilityReport:
        try:
            available = self._probe(2).available()
        except (OSError, ValueError, HTTPException):
            available = False
        return ModelCapabilityReport(
            CapabilityStatus.AVAILABLE if available else CapabilityStatus.UNAVAILABLE_ON_DEV,
            "lmstudio", "selected model listed" if available else "model unavailable",
            {"reachable_model": available},
        )

    def _error(self, detail: str) -> ModelProviderError:
        return ModelProviderError("LMStudioProvider.generate",
                                  endpoint_url=f"http://127.0.0.1:{self._port}/v1", detail=detail)

    def generate(self, request: GenerationRequest) -> GenerationResult:
        if request.endpoint != self._endpoint:
            raise self._error("request endpoint mismatch")
        if (
            type(request.timeout_s) not in (int, float) or not math.isfinite(request.timeout_s)
            or not 0 < request.timeout_s <= 300
        ):
            raise self._error("invalid timeout")
        budget = request.max_tokens if request.max_tokens is not None else 256
        if type(budget) is not int or not 1 <= budget <= min(8192, self._endpoint.max_context):
            raise self._error("invalid token budget")
        if request.cancel_event is not None and request.cancel_event.is_set():
            raise self._error("cancelled")
        started = time.monotonic()
        try:
            if not self._probe(min(2, request.timeout_s)).available():
                raise self._error("selected model unavailable")
            remaining = request.timeout_s - (time.monotonic() - started)
            if remaining <= 0:
                raise TimeoutExceeded("LMStudioProvider.generate", request.timeout_s)
            if request.cancel_event is not None and request.cancel_event.is_set():
                raise self._error("cancelled")
            result = self._probe(remaining).complete(
                request.prompt,
                max_tokens=budget,
                temperature=request.temperature if request.temperature is not None else 0,
            )
        except TimeoutError:
            raise TimeoutExceeded("LMStudioProvider.generate", request.timeout_s) from None
        except URLError as exc:
            if isinstance(exc.reason, TimeoutError):
                raise TimeoutExceeded("LMStudioProvider.generate", request.timeout_s) from None
            raise self._error("local HTTP request failed") from None
        except (OSError, ValueError, HTTPException):
            raise self._error("invalid local completion or request") from None
        elapsed = time.monotonic() - started
        if elapsed > request.timeout_s:
            raise TimeoutExceeded("LMStudioProvider.generate", request.timeout_s)
        if request.cancel_event is not None and request.cancel_event.is_set():
            raise self._error("cancelled")
        if result.model != self._endpoint.served_model:
            raise self._error("returned model identity differs")
        return GenerationResult(result.text, result.model, _measurement(result.prompt_tokens),
                                _measurement(result.completion_tokens), result.finish_reason,
                                elapsed, {"backend": "lmstudio"})
