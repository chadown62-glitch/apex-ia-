"""Loopback-only text inference probe for an explicitly selected local model.

Shared low-level local text transport for diagnostics and ModelProvider.
No tools, generated commands, streaming, discovery of hosts, or redirects.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
import urllib.request
from urllib.error import HTTPError


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(req.full_url, code, "redirect refused", headers, fp)


@dataclass(frozen=True)
class LocalCompletion:
    model: str
    text: str
    prompt_tokens: int | None
    completion_tokens: int | None
    finish_reason: str | None


def _token_count(value: object) -> int | None:
    return value if type(value) is int and value >= 0 else None


class LocalChatProbe:
    def __init__(self, model: str, *, port: int = 1234, timeout: float = 120,
                 api_token: str | None = None) -> None:
        if not isinstance(model, str) or not model.strip() or len(model) > 256:
            raise ValueError("explicit model identifier required")
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("invalid loopback port")
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or not 0 < timeout <= 300:
            raise ValueError("invalid timeout")
        self._model = model
        self._base = f"http://127.0.0.1:{port}/v1"
        self._timeout = timeout
        self._token = api_token
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())

    def _request(self, path: str, payload: dict | None = None) -> dict:
        if path not in ("/models", "/chat/completions"):
            raise ValueError("unsupported diagnostic route")
        body = json.dumps(payload).encode() if payload is not None else None
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        req = urllib.request.Request(self._base + path, data=body, headers=headers,
                                     method="POST" if body is not None else "GET")
        with self._opener.open(req, timeout=self._timeout) as response:
            raw = response.read(1_048_577)
        if len(raw) > 1_048_576:
            raise ValueError("response too large")
        decoded = json.loads(raw)
        if not isinstance(decoded, dict):
            raise ValueError("invalid response shape")
        return decoded

    def available(self) -> bool:
        data = self._request("/models").get("data")
        return isinstance(data, list) and any(
            isinstance(row, dict) and row.get("id") == self._model for row in data
        )

    def complete(self, prompt: str, *, max_tokens: int = 256,
                 temperature: float = 0) -> LocalCompletion:
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 100000:
            raise ValueError("invalid prompt")
        if type(max_tokens) is not int or not 1 <= max_tokens <= 8192:
            raise ValueError("invalid token budget")
        if type(temperature) not in (int, float) or not math.isfinite(temperature) or not 0 <= temperature <= 2:
            raise ValueError("invalid temperature")
        result = self._request("/chat/completions", {
            "model": self._model, "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature, "max_tokens": max_tokens, "stream": False,
        })
        actual = result.get("model")
        choices = result.get("choices")
        if not isinstance(actual, str) or not actual.strip() or not isinstance(choices, list) or not choices:
            raise ValueError("incomplete completion")
        choice = choices[0]
        if not isinstance(choice, dict) or not isinstance(choice.get("message"), dict):
            raise ValueError("invalid message")
        msg = choice["message"]
        if msg.get("tool_calls") or msg.get("function_call"):
            raise ValueError("non-text completion refused")
        if not isinstance(msg.get("content"), str):
            raise ValueError("no textual output")
        usage = result.get("usage")
        usage = usage if isinstance(usage, dict) else {}
        reason = choice.get("finish_reason")
        return LocalCompletion(actual, msg["content"], _token_count(usage.get("prompt_tokens")),
                               _token_count(usage.get("completion_tokens")),
                               reason if isinstance(reason, str) else None)

    def generate(self, prompt: str) -> tuple[str, str]:
        if not self.available():
            raise ValueError("selected model unavailable")
        result = self.complete(prompt)
        return result.model, result.text
