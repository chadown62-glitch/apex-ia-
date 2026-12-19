"""Local LM Studio model catalog and multi-turn streaming chat (E151).

This module lets the APEX panel list the models an explicitly running local
LM Studio server exposes and hold a multi-turn, streamed text conversation with
one of them. It is a separate, narrower surface than `apex.models.lmstudio`
(single prompt, non-streaming, used by missions and qualification), which it
does not modify.

Boundaries, all enforced here rather than assumed:

- Loopback only: the host is always ``127.0.0.1``; only the port is
  configurable. No proxy is consulted and redirects are refused.
- Fixed routes only: ``GET /api/v1/models`` (LM Studio native list, with load
  state, quantization, size and context), falling back to ``GET /v1/models``
  (OpenAI-compatible list, identifiers only) when the native route is absent,
  and ``POST /v1/chat/completions``.
- Text only: no tools are sent and a tool or function call in the reply is
  refused. Model output is returned as text for display; it is never executed.
- Bounded: message count and size, response sizes, stream line size, total
  streamed bytes and wall-clock time all have explicit limits.
- Honest measurements: token counts are reported only when LM Studio supplies
  them; otherwise they are ``None`` (unknown), never estimated.
- Error messages never contain prompt or reply text, nor the API token.
"""

from __future__ import annotations

import json
import math
import os
import threading
import time
import urllib.request
from collections.abc import Iterator, Sequence
from dataclasses import asdict, dataclass, field
from http.client import HTTPException
from typing import Any
from urllib.error import HTTPError, URLError

from apex.errors import ModelProviderError
from apex.local_model_probe import _NoRedirect

DEFAULT_PORT = 1234
PORT_ENV = "APEX_LMSTUDIO_PORT"
TOKEN_ENV = "APEX_LOCAL_MODEL_TOKEN"  # noqa: S105 - variable name, not a secret

ROLES = ("system", "user", "assistant")
MAX_MESSAGES = 200
MAX_MESSAGE_CHARS = 100_000
MAX_TOTAL_CHARS = 400_000
MAX_MODEL_ID_CHARS = 256
MAX_CATALOG_BYTES = 4 * 1024 * 1024
MAX_STREAM_LINE_BYTES = 1024 * 1024
MAX_STREAM_TOTAL_BYTES = 16 * 1024 * 1024
MAX_ERROR_DETAIL_CHARS = 300
MAX_TOKENS_LIMIT = 131_072
MAX_TIMEOUT_S = 1800.0
DEFAULT_TIMEOUT_S = 600.0
CATALOG_TIMEOUT_S = 5.0


class LocalChatError(ModelProviderError):
    """A local LM Studio call failed. ``kind`` is one of ``unreachable``,
    ``http``, ``protocol``, ``refused``, ``timeout`` or ``invalid_request``."""

    def __init__(self, kind: str, detail: str, *, port: int) -> None:
        self.kind = kind
        super().__init__("local-chat", endpoint_url=f"http://127.0.0.1:{port}", detail=detail)


def resolve_port(environ: dict[str, str] | None = None) -> int:
    """Port of the local LM Studio server: ``APEX_LMSTUDIO_PORT`` or 1234."""
    raw = (os.environ if environ is None else environ).get(PORT_ENV)
    if raw is None or raw.strip() == "":
        return DEFAULT_PORT
    if not raw.strip().isdigit():
        raise ValueError(f"{PORT_ENV} must be a port number")
    port = int(raw.strip())
    if not 1 <= port <= 65535:
        raise ValueError(f"{PORT_ENV} must be between 1 and 65535")
    return port


def resolve_token(environ: dict[str, str] | None = None) -> str | None:
    raw = (os.environ if environ is None else environ).get(TOKEN_ENV)
    return raw if raw else None


# -- catalog -----------------------------------------------------------------


@dataclass(frozen=True)
class LocalModel:
    """One model as LM Studio describes it. ``None`` means "not reported"."""

    key: str
    display_name: str | None = None
    type: str | None = None
    loaded: bool | None = None
    loaded_context_length: int | None = None
    max_context_length: int | None = None
    quantization: str | None = None
    bits_per_weight: float | None = None
    size_bytes: int | None = None
    params: str | None = None
    architecture: str | None = None
    publisher: str | None = None
    format: str | None = None
    vision: bool | None = None
    trained_for_tool_use: bool | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ModelCatalog:
    """``source`` is ``native`` (``/api/v1/models``) or ``openai-compat``
    (``/v1/models``, identifiers only). ``skipped`` counts malformed entries."""

    source: str
    port: int
    models: tuple[LocalModel, ...]
    skipped: int = 0


# -- chat ----------------------------------------------------------------------


@dataclass(frozen=True)
class ChatMessage:
    role: str
    content: str


@dataclass(frozen=True)
class ChatDelta:
    """A fragment of the visible reply."""

    text: str
    type: str = field(default="delta", init=False)


@dataclass(frozen=True)
class ReasoningDelta:
    """A fragment of reasoning text, when LM Studio separates it from the reply
    (``reasoning_content`` or ``reasoning``). Displayed apart, never merged."""

    text: str
    type: str = field(default="reasoning", init=False)


@dataclass(frozen=True)
class ChatDone:
    model_requested: str
    model_used: str | None
    finish_reason: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    elapsed_s: float
    first_token_s: float | None
    reply_chars: int
    cancelled: bool
    type: str = field(default="done", init=False)

    @property
    def model_matches_request(self) -> bool | None:
        return None if self.model_used is None else self.model_used == self.model_requested

    def to_dict(self) -> dict[str, Any]:
        out = asdict(self)
        out["model_matches_request"] = self.model_matches_request
        return out


ChatEvent = ChatDelta | ReasoningDelta | ChatDone


def _unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: dict[str, Any] = {}
    for key, value in pairs:
        if key in seen:
            raise ValueError("duplicate key")
        seen[key] = value
    return seen


def _reject_constant(_value: str) -> Any:
    raise ValueError("invalid JSON constant")


def _loads(raw: bytes) -> Any:
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_keys, parse_constant=_reject_constant)


def _clean(text: str) -> str:
    """Bounded, single-line, printable rendering of a backend-provided message."""
    printable = "".join(ch if ch.isprintable() else " " for ch in text).strip()
    if len(printable) > MAX_ERROR_DETAIL_CHARS:
        printable = printable[:MAX_ERROR_DETAIL_CHARS] + "…"
    return printable


def _opt_str(value: Any, limit: int = 512) -> str | None:
    return value if isinstance(value, str) and value.strip() and len(value) <= limit else None


def _opt_int(value: Any) -> int | None:
    return value if type(value) is int and value >= 0 else None


def _opt_bool(value: Any) -> bool | None:
    return value if type(value) is bool else None


def _opt_number(value: Any) -> float | None:
    if type(value) in (int, float) and math.isfinite(value) and value >= 0:
        return float(value)
    return None


def _native_model(row: Any) -> LocalModel | None:
    if not isinstance(row, dict):
        return None
    key = _opt_str(row.get("key"), MAX_MODEL_ID_CHARS)
    if key is None:
        return None
    instances = row.get("loaded_instances")
    loaded: bool | None = None
    loaded_context: int | None = None
    if isinstance(instances, list):
        loaded = len(instances) > 0
        for instance in instances:
            config = instance.get("config") if isinstance(instance, dict) else None
            if isinstance(config, dict) and _opt_int(config.get("context_length")) is not None:
                loaded_context = config["context_length"]
                break
    quant = row.get("quantization")
    quant_name = _opt_str(quant.get("name"), 64) if isinstance(quant, dict) else _opt_str(quant, 64)
    bits = _opt_number(quant.get("bits_per_weight")) if isinstance(quant, dict) else None
    caps = row.get("capabilities") if isinstance(row.get("capabilities"), dict) else {}
    return LocalModel(
        key=key,
        display_name=_opt_str(row.get("display_name")),
        type=_opt_str(row.get("type"), 32),
        loaded=loaded,
        loaded_context_length=loaded_context,
        max_context_length=_opt_int(row.get("max_context_length")),
        quantization=quant_name,
        bits_per_weight=bits,
        size_bytes=_opt_int(row.get("size_bytes")),
        params=_opt_str(row.get("params_string"), 64),
        architecture=_opt_str(row.get("architecture"), 128),
        publisher=_opt_str(row.get("publisher"), 128),
        format=_opt_str(row.get("format"), 32),
        vision=_opt_bool(caps.get("vision")),
        trained_for_tool_use=_opt_bool(caps.get("trained_for_tool_use")),
    )


def _compat_model(row: Any) -> LocalModel | None:
    if not isinstance(row, dict):
        return None
    key = _opt_str(row.get("id"), MAX_MODEL_ID_CHARS)
    return None if key is None else LocalModel(key=key)


def validate_messages(messages: Sequence[ChatMessage]) -> tuple[ChatMessage, ...]:
    """Raise ``ValueError`` unless ``messages`` is a well-formed conversation:
    1 to 200 messages, known roles, a system message only in first position,
    bounded sizes, and a non-blank user message last."""
    items = tuple(messages)
    if not 1 <= len(items) <= MAX_MESSAGES:
        raise ValueError(f"between 1 and {MAX_MESSAGES} messages required")
    total = 0
    for index, message in enumerate(items):
        if not isinstance(message, ChatMessage):
            raise ValueError("invalid message")
        if message.role not in ROLES:
            raise ValueError("unknown message role")
        if message.role == "system" and index != 0:
            raise ValueError("a system message is only allowed first")
        if not isinstance(message.content, str) or len(message.content) > MAX_MESSAGE_CHARS:
            raise ValueError("invalid message content")
        if message.role != "assistant" and not message.content.strip():
            raise ValueError("empty message")
        total += len(message.content)
    if total > MAX_TOTAL_CHARS:
        raise ValueError("conversation too long")
    if items[-1].role != "user":
        raise ValueError("the last message must come from the user")
    return items


def _validate_options(
    model: str, temperature: float | None, max_tokens: int | None, timeout_s: float
) -> None:
    if not isinstance(model, str) or not model.strip() or len(model) > MAX_MODEL_ID_CHARS:
        raise ValueError("explicit model identifier required")
    if temperature is not None and (
        type(temperature) not in (int, float) or not math.isfinite(temperature) or not 0 <= temperature <= 2
    ):
        raise ValueError("temperature must be between 0 and 2")
    if max_tokens is not None and (type(max_tokens) is not int or not 1 <= max_tokens <= MAX_TOKENS_LIMIT):
        raise ValueError(f"max_tokens must be between 1 and {MAX_TOKENS_LIMIT}")
    if (
        type(timeout_s) not in (int, float)
        or not math.isfinite(timeout_s)
        or not 0 < timeout_s <= MAX_TIMEOUT_S
    ):
        raise ValueError(f"timeout must be between 0 and {MAX_TIMEOUT_S:.0f} seconds")


class LocalLMStudio:
    """Client for one local LM Studio server on ``127.0.0.1:<port>``."""

    def __init__(self, *, port: int = DEFAULT_PORT, api_token: str | None = None) -> None:
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("invalid loopback port")
        self._port = port
        self._base = f"http://127.0.0.1:{port}"
        self._token = api_token
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())

    @property
    def port(self) -> int:
        return self._port

    def _error(self, kind: str, detail: str) -> LocalChatError:
        return LocalChatError(kind, detail, port=self._port)

    def _headers(self, accept: str) -> dict[str, str]:
        headers = {"Accept": accept, "Content-Type": "application/json"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        return headers

    def _http_error(self, exc: HTTPError) -> LocalChatError:
        message = ""
        try:
            raw = exc.read(65_537) if exc.fp is not None else b""
            body = _loads(raw) if raw and len(raw) <= 65_536 else None
            err = body.get("error") if isinstance(body, dict) else None
            if isinstance(err, dict):
                err = err.get("message")
            if isinstance(err, str):
                message = _clean(err)
        except (ValueError, OSError, HTTPException):
            message = ""
        detail = f"HTTP {exc.code}" + (f": {message}" if message else "")
        if exc.code in (401, 403):
            detail += " (LM Studio authentication is enabled: set APEX_LOCAL_MODEL_TOKEN)"
        return self._error("http", detail)

    def _get_json(self, path: str) -> Any:
        # Fixed http://127.0.0.1 base and fixed route: no user-controlled scheme.
        request = urllib.request.Request(  # noqa: S310
            self._base + path, headers=self._headers("application/json"), method="GET"
        )
        with self._opener.open(request, timeout=CATALOG_TIMEOUT_S) as response:
            raw = response.read(MAX_CATALOG_BYTES + 1)
        if len(raw) > MAX_CATALOG_BYTES:
            raise self._error("protocol", "model list too large")
        return _loads(raw)

    def catalog(self) -> ModelCatalog:
        """List the models LM Studio exposes. Native list first; on HTTP 404
        (LM Studio older than 0.4) fall back to the OpenAI-compatible list."""
        try:
            try:
                body = self._get_json("/api/v1/models")
                source, rows, parse = (
                    "native",
                    (body.get("models") if isinstance(body, dict) else None),
                    _native_model,
                )
            except HTTPError as exc:
                if exc.code != 404:
                    raise
                body = self._get_json("/v1/models")
                source, rows, parse = (
                    "openai-compat",
                    (body.get("data") if isinstance(body, dict) else None),
                    _compat_model,
                )
        except HTTPError as exc:
            raise self._http_error(exc) from None
        except LocalChatError:
            raise
        except (TimeoutError, URLError, OSError, HTTPException) as exc:
            reason = getattr(exc, "reason", exc)
            if isinstance(reason, TimeoutError) or isinstance(exc, TimeoutError):
                raise self._error("timeout", "LM Studio did not answer in time") from None
            raise self._error("unreachable", "LM Studio local server not reachable") from None
        except ValueError:
            raise self._error("protocol", "invalid model list") from None
        if not isinstance(rows, list):
            raise self._error("protocol", "invalid model list")
        models: list[LocalModel] = []
        keys: set[str] = set()
        skipped = 0
        for row in rows:
            model = parse(row)
            if model is None or model.key in keys:
                skipped += 1
                continue
            keys.add(model.key)
            models.append(model)
        return ModelCatalog(source, self._port, tuple(models), skipped)

    def stream_chat(
        self,
        model: str,
        messages: Sequence[ChatMessage],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        cancel_event: threading.Event | None = None,
    ) -> Iterator[ChatEvent]:
        """Stream one assistant reply. Yields ``ChatDelta``/``ReasoningDelta``
        fragments, then exactly one ``ChatDone``; raises ``LocalChatError`` on
        failure (possibly after some fragments) and ``ValueError`` for an
        invalid request. Setting ``cancel_event`` stops reading, closes the
        connection and ends with ``ChatDone(cancelled=True)``.

        ``temperature``/``max_tokens`` left as ``None`` are not sent, so the
        model's own LM Studio settings apply."""
        _validate_options(model, temperature, max_tokens, timeout_s)
        items = validate_messages(messages)
        payload: dict[str, Any] = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in items],
            "stream": True,
        }
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        return self._stream(model, payload, timeout_s, cancel_event)

    def _stream(
        self, model: str, payload: dict[str, Any], timeout_s: float, cancel_event: threading.Event | None
    ) -> Iterator[ChatEvent]:
        started = time.monotonic()
        deadline = started + timeout_s
        request = urllib.request.Request(  # noqa: S310 - fixed loopback base and route
            self._base + "/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers=self._headers("text/event-stream"),
            method="POST",
        )
        state = _StreamState(model)
        try:
            response = self._opener.open(request, timeout=timeout_s)
        except HTTPError as exc:
            raise self._http_error(exc) from None
        except (TimeoutError, URLError, OSError, HTTPException) as exc:
            reason = getattr(exc, "reason", exc)
            if isinstance(reason, TimeoutError) or isinstance(exc, TimeoutError):
                raise self._error("timeout", "LM Studio did not answer in time") from None
            raise self._error("unreachable", "LM Studio local server not reachable") from None
        try:
            content_type = (response.headers.get("Content-Type") or "").lower()
            if "text/event-stream" not in content_type:
                yield from self._whole_body(response, state, started)
                return
            received = 0
            while True:
                if cancel_event is not None and cancel_event.is_set():
                    state.cancelled = True
                    break
                if time.monotonic() > deadline:
                    raise self._error("timeout", f"reply exceeded {timeout_s:.0f} s")
                try:
                    line = response.readline(MAX_STREAM_LINE_BYTES + 1)
                except (TimeoutError, OSError):
                    raise self._error("timeout", f"reply exceeded {timeout_s:.0f} s") from None
                if not line:
                    break
                received += len(line)
                if len(line) > MAX_STREAM_LINE_BYTES or received > MAX_STREAM_TOTAL_BYTES:
                    raise self._error("protocol", "streamed reply too large")
                text = line.strip()
                if not text or text.startswith(b":"):
                    continue
                if not text.startswith(b"data:"):
                    continue  # other SSE fields (event:, id:, retry:) carry no reply text
                data = text[5:].strip()
                if data == b"[DONE]":
                    state.done_marker = True
                    break
                try:
                    chunk = _loads(data)
                except ValueError:
                    raise self._error("protocol", "malformed stream chunk") from None
                yield from self._chunk_events(chunk, state, started)
            if not state.cancelled and not state.done_marker and state.finish_reason is None:
                raise self._error("protocol", "stream ended before the reply was complete")
            yield state.done(started)
        finally:
            response.close()

    def _whole_body(self, response: Any, state: _StreamState, started: float) -> Iterator[ChatEvent]:
        """Server ignored ``stream``: accept one complete JSON completion."""
        raw = response.read(MAX_STREAM_TOTAL_BYTES + 1)
        if len(raw) > MAX_STREAM_TOTAL_BYTES:
            raise self._error("protocol", "reply too large")
        try:
            body = _loads(raw)
        except ValueError:
            raise self._error("protocol", "unexpected reply format") from None
        if not isinstance(body, dict):
            raise self._error("protocol", "unexpected reply format")
        choices = body.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise self._error("protocol", "reply without choices")
        message = choices[0].get("message")
        if not isinstance(message, dict):
            raise self._error("protocol", "reply without message")
        converted = {
            "model": body.get("model"),
            "usage": body.get("usage"),
            "choices": [{"delta": message, "finish_reason": choices[0].get("finish_reason")}],
        }
        yield from self._chunk_events(converted, state, started)
        if state.finish_reason is None:
            state.finish_reason = "stop"
        yield state.done(started)

    def _chunk_events(self, chunk: Any, state: _StreamState, started: float) -> Iterator[ChatEvent]:
        if not isinstance(chunk, dict):
            raise self._error("protocol", "malformed stream chunk")
        if "error" in chunk:
            err = chunk["error"]
            message = err.get("message") if isinstance(err, dict) else err
            detail = _clean(message) if isinstance(message, str) else "unspecified"
            raise self._error("http", f"LM Studio reported an error: {detail}")
        model_used = chunk.get("model")
        if isinstance(model_used, str) and model_used.strip() and len(model_used) <= MAX_MODEL_ID_CHARS:
            state.model_used = model_used
        usage = chunk.get("usage")
        if isinstance(usage, dict):
            state.prompt_tokens = _opt_int(usage.get("prompt_tokens"))
            state.completion_tokens = _opt_int(usage.get("completion_tokens"))
        choices = chunk.get("choices")
        if choices is None or choices == []:
            return
        if not isinstance(choices, list) or not isinstance(choices[0], dict):
            raise self._error("protocol", "malformed stream chunk")
        choice = choices[0]
        delta = choice.get("delta")
        if delta is not None and not isinstance(delta, dict):
            raise self._error("protocol", "malformed stream chunk")
        delta = delta or {}
        if delta.get("tool_calls") or delta.get("function_call"):
            raise self._error("refused", "tool or function call refused: this chat is text only")
        for key in ("reasoning_content", "reasoning"):
            reasoning = delta.get(key)
            if isinstance(reasoning, str) and reasoning:
                state.mark_first_token(started)
                yield ReasoningDelta(reasoning)
                break
        content = delta.get("content")
        if content is not None and not isinstance(content, str):
            raise self._error("protocol", "non-text reply content")
        if content:
            state.mark_first_token(started)
            state.reply_chars += len(content)
            yield ChatDelta(content)
        finish = choice.get("finish_reason")
        if isinstance(finish, str) and finish:
            if finish in ("tool_calls", "function_call"):
                raise self._error("refused", "tool or function call refused: this chat is text only")
            state.finish_reason = finish[:64]


class _StreamState:
    def __init__(self, model: str) -> None:
        self.model = model
        self.model_used: str | None = None
        self.finish_reason: str | None = None
        self.prompt_tokens: int | None = None
        self.completion_tokens: int | None = None
        self.first_token_s: float | None = None
        self.reply_chars = 0
        self.cancelled = False
        self.done_marker = False

    def mark_first_token(self, started: float) -> None:
        if self.first_token_s is None:
            self.first_token_s = time.monotonic() - started

    def done(self, started: float) -> ChatDone:
        return ChatDone(
            model_requested=self.model,
            model_used=self.model_used,
            finish_reason=self.finish_reason,
            prompt_tokens=self.prompt_tokens,
            completion_tokens=self.completion_tokens,
            elapsed_s=time.monotonic() - started,
            first_token_s=self.first_token_s,
            reply_chars=self.reply_chars,
            cancelled=self.cancelled,
        )
