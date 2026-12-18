"""Loopback-only text inference probe for an explicitly selected local model.

This is a diagnostic adapter, not an APEX ModelProvider registration.
No tools, generated commands, streaming, discovery of hosts, or redirects.
"""
from __future__ import annotations

import json
import urllib.request
from urllib.error import HTTPError


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(req.full_url, code, "redirect refused", headers, fp)


class LocalChatProbe:
    def __init__(self, model: str, *, port: int = 1234, timeout: int = 120,
                 api_token: str | None = None) -> None:
        if not isinstance(model, str) or not model.strip() or len(model) > 256:
            raise ValueError("explicit model identifier required")
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("invalid loopback port")
        if type(timeout) is not int or not 1 <= timeout <= 300:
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

    def generate(self, prompt: str) -> tuple[str, str]:
        if not self.available():
            raise ValueError("selected model unavailable")
        result = self._request("/chat/completions", {
            "model": self._model, "messages": [{"role": "user", "content": prompt}],
            "temperature": 0, "max_tokens": 256, "stream": False,
        })
        actual = result.get("model")
        choices = result.get("choices")
        if not isinstance(actual, str) or not isinstance(choices, list) or not choices:
            raise ValueError("incomplete completion")
        choice = choices[0]
        if not isinstance(choice, dict) or not isinstance(choice.get("message"), dict):
            raise ValueError("invalid message")
        msg = choice["message"]
        if msg.get("tool_calls") or msg.get("function_call"):
            raise ValueError("non-text completion refused")
        if not isinstance(msg.get("content"), str):
            raise ValueError("no textual output")
        return actual, msg["content"]
