"""GET /local-models and POST /chat — talk to the local LM Studio server (E151).

`GET /local-models` lists the models LM Studio exposes (see
`apex.local_chat.LocalLMStudio.catalog`). `POST /chat` streams one assistant
reply as Server-Sent Events, each ``data:`` line being a JSON object with a
``type`` of ``delta``, ``reasoning``, ``done`` or ``error``.

The API has no caller authentication (apex/api/app.py). These two routes reach
a local model, so they add two browser-facing guards of their own:

- the ``Host`` header must name the loopback interface (127.0.0.1, localhost or
  [::1]), which defeats DNS-rebinding pages;
- an ``Origin`` header, when present, must be a loopback origin, and
  `POST /chat` requires ``Content-Type: application/json``, so another web
  page cannot submit a chat from the owner's browser.

At most ``MAX_CONCURRENT_CHATS`` replies stream at once; further requests get
HTTP 429 rather than queueing silently. A slot is a lease: it is released when
the stream ends, and in any case expires once the request's own time budget
(plus a margin) has passed, so an abandoned stream cannot hold it forever.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import AsyncIterator, Iterator
from typing import Any, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from apex import local_chat
from apex.api.schemas import DataEnvelope
from apex.local_chat import ChatDone, ChatMessage, LocalChatError, LocalLMStudio

router = APIRouter(tags=["local-models"])

MAX_CONCURRENT_CHATS = 2
_LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")
LEASE_MARGIN_S = 30.0


class ChatSlots:
    """Bounded set of expiring leases; ``release`` is idempotent."""

    def __init__(self, capacity: int, *, clock: Any = time.monotonic) -> None:
        self._capacity = capacity
        self._clock = clock
        self._lock = threading.Lock()
        self._leases: dict[int, float] = {}
        self._next = 0

    def acquire(self, budget_s: float) -> int | None:
        with self._lock:
            now = self._clock()
            self._leases = {k: v for k, v in self._leases.items() if v > now}
            if len(self._leases) >= self._capacity:
                return None
            self._next += 1
            self._leases[self._next] = now + budget_s + LEASE_MARGIN_S
            return self._next

    def release(self, lease: int) -> None:
        with self._lock:
            self._leases.pop(lease, None)

    def active(self) -> int:
        with self._lock:
            now = self._clock()
            return sum(1 for v in self._leases.values() if v > now)


chat_slots = ChatSlots(MAX_CONCURRENT_CHATS)


class LocalModelOut(BaseModel):
    key: str
    display_name: str | None
    type: str | None
    loaded: bool | None
    loaded_context_length: int | None
    max_context_length: int | None
    quantization: str | None
    bits_per_weight: float | None
    size_bytes: int | None
    params: str | None
    architecture: str | None
    publisher: str | None
    format: str | None
    vision: bool | None
    trained_for_tool_use: bool | None


class LocalModelsOut(BaseModel):
    source: Literal["native", "openai-compat"]
    port: int
    skipped: int
    models: list[LocalModelOut]


class ChatMessageIn(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(max_length=local_chat.MAX_MESSAGE_CHARS)


class ChatRequestIn(BaseModel):
    model: str = Field(min_length=1, max_length=local_chat.MAX_MODEL_ID_CHARS)
    messages: list[ChatMessageIn] = Field(min_length=1, max_length=local_chat.MAX_MESSAGES)
    temperature: float | None = Field(default=None, ge=0, le=2)
    max_tokens: int | None = Field(default=None, ge=1, le=local_chat.MAX_TOKENS_LIMIT)
    timeout_s: float = Field(default=local_chat.DEFAULT_TIMEOUT_S, gt=0, le=local_chat.MAX_TIMEOUT_S)


def _hostname(value: str) -> str | None:
    try:
        return urlsplit(f"//{value}").hostname
    except ValueError:
        return None


def _require_loopback(request: Request) -> None:
    host = request.headers.get("host", "")
    if _hostname(host) not in _LOOPBACK_HOSTS:
        raise HTTPException(
            status_code=403, detail="local model routes answer on the loopback interface only"
        )
    origin = request.headers.get("origin")
    if origin is not None:
        try:
            parts = urlsplit(origin)
            origin_ok = parts.scheme in ("http", "https") and parts.hostname in _LOOPBACK_HOSTS
        except ValueError:
            origin_ok = False
        if not origin_ok:
            raise HTTPException(status_code=403, detail="cross-origin request refused")


def _client() -> LocalLMStudio:
    return LocalLMStudio(port=local_chat.resolve_port(), api_token=local_chat.resolve_token())


@router.get("/local-models", response_model=DataEnvelope[LocalModelsOut])
def get_local_models(request: Request) -> DataEnvelope[LocalModelsOut]:
    _require_loopback(request)
    try:
        client = _client()
    except ValueError as exc:
        return DataEnvelope(status="unknown", data=None, detail=f"configuration: {exc}")
    try:
        catalog = client.catalog()
    except LocalChatError as exc:
        hint = ""
        if exc.kind == "unreachable":
            hint = (
                " — start the LM Studio local server (Developer tab) on port "
                f"{client.port}, or set APEX_LMSTUDIO_PORT"
            )
        return DataEnvelope(status="unknown", data=None, detail=f"{exc.detail}{hint}")
    return DataEnvelope(
        status="real",
        data=LocalModelsOut(
            source=catalog.source,
            port=catalog.port,
            skipped=catalog.skipped,
            models=[LocalModelOut(**m.to_dict()) for m in catalog.models],
        ),
    )


def _sse(payload: dict[str, Any]) -> bytes:
    return b"data: " + json.dumps(payload, ensure_ascii=False).encode("utf-8") + b"\n\n"


_END = object()


def _next(events: Iterator[Any]) -> Any:
    try:
        return next(events)
    except StopIteration:
        return _END


async def _relay(events: Iterator[Any], cancel: threading.Event, lease: int) -> AsyncIterator[bytes]:
    """Relay chat events as SSE. Each step runs in a worker thread; when the
    browser goes away (or the response is otherwise closed) ``cancel`` is set,
    so the LM Studio connection is closed at the next streamed line."""
    try:
        while True:
            try:
                event = await run_in_threadpool(_next, events)
            except LocalChatError as exc:
                yield _sse({"type": "error", "kind": exc.kind, "detail": exc.detail})
                return
            except ValueError as exc:
                yield _sse({"type": "error", "kind": "invalid_request", "detail": str(exc)})
                return
            if event is _END:
                return
            if isinstance(event, ChatDone):
                yield _sse(event.to_dict())
            else:
                yield _sse({"type": event.type, "text": event.text})
    finally:
        cancel.set()
        chat_slots.release(lease)


@router.post("/chat")
async def post_chat(request: Request, body: ChatRequestIn) -> StreamingResponse:
    _require_loopback(request)
    if not request.headers.get("content-type", "").lower().startswith("application/json"):
        raise HTTPException(status_code=415, detail="application/json required")
    messages = [ChatMessage(m.role, m.content) for m in body.messages]
    try:
        local_chat.validate_messages(messages)
        client = _client()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    lease = chat_slots.acquire(body.timeout_s)
    if lease is None:
        raise HTTPException(status_code=429, detail="another reply is already being generated")
    cancel = threading.Event()
    try:
        events = client.stream_chat(
            body.model,
            messages,
            temperature=body.temperature,
            max_tokens=body.max_tokens,
            timeout_s=body.timeout_s,
            cancel_event=cancel,
        )
    except ValueError as exc:
        chat_slots.release(lease)
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return StreamingResponse(
        _relay(events, cancel, lease),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
