"""A scripted, loopback-only stand-in for the LM Studio local server (E151).

It reproduces the documented shapes of ``GET /api/v1/models`` (native list),
``GET /v1/models`` and ``POST /v1/chat/completions`` with OpenAI-style SSE
streaming. It proves APEX's handling of those shapes, not that a real LM Studio
behaves identically: that is the owner's check O8.

Not a test module (no ``test_`` prefix); imported by tests and the e2e script.
"""

from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

NATIVE_MODELS = {
    "models": [
        {
            "type": "llm",
            "publisher": "qwen",
            "key": "qwen/qwen3-8b",
            "display_name": "Qwen3 8B",
            "architecture": "qwen3",
            "quantization": {"name": "Q4_K_M", "bits_per_weight": 4},
            "size_bytes": 5_027_784_512,
            "params_string": "8B",
            "loaded_instances": [{"id": "qwen/qwen3-8b", "config": {"context_length": 8192}}],
            "max_context_length": 40960,
            "format": "gguf",
            "capabilities": {"vision": False, "trained_for_tool_use": True},
        },
        {
            "type": "llm",
            "publisher": "openai",
            "key": "openai/gpt-oss-20b",
            "display_name": "gpt-oss 20B",
            "architecture": "gpt-oss",
            "quantization": {"name": "MXFP4", "bits_per_weight": 4},
            "size_bytes": 12_109_565_952,
            "params_string": "20B",
            "loaded_instances": [],
            "max_context_length": 131072,
            "format": "gguf",
        },
        {
            "type": "embedding",
            "publisher": "nomic-ai",
            "key": "text-embedding-nomic-embed-text-v1.5",
            "display_name": "Nomic Embed v1.5",
            "quantization": {"name": "Q4_K_M", "bits_per_weight": 4},
            "size_bytes": 84_106_624,
            "params_string": None,
            "loaded_instances": [],
            "max_context_length": 2048,
            "format": "gguf",
        },
    ]
}


class FakeLMStudio:
    """Configure the public attributes, then ``start()``; ``requests`` records
    every request as ``(method, path, headers, json_body_or_None)``."""

    def __init__(self) -> None:
        self.native_models: Any = NATIVE_MODELS
        self.native_status = 200
        self.compat_models: Any = {"data": [{"id": "qwen/qwen3-8b", "object": "model"}]}
        self.reply_chunks: list[str] = ["Bonjour", " depuis", " LM Studio."]
        self.reasoning_chunks: list[str] = []
        self.chunk_delay_s = 0.0
        self.first_delay_s = 0.0
        self.include_usage = True
        self.send_done = True
        self.finish_reason: str | None = "stop"
        self.model_echo: str | None = None
        self.raw_stream: list[bytes] | None = None
        self.chat_status = 200
        self.chat_error_body: Any = {"error": {"message": "model not loaded"}}
        self.stream_mode = True
        self.require_token: str | None = None
        self.requests: list[tuple[str, str, dict[str, str], Any]] = []
        self.client_disconnected = threading.Event()
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def port(self) -> int:
        assert self._server is not None
        return self._server.server_address[1]

    def start(self) -> FakeLMStudio:
        fake = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_args: Any) -> None:
                return

            def _record(self, body: Any) -> None:
                fake.requests.append((self.command, self.path, dict(self.headers.items()), body))

            def _auth_ok(self) -> bool:
                if fake.require_token is None:
                    return True
                if self.headers.get("Authorization") == f"Bearer {fake.require_token}":
                    return True
                self._json(401, {"error": {"message": "invalid token"}})
                return False

            def _json(self, status: int, payload: Any) -> None:
                raw = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:
                self._record(None)
                if not self._auth_ok():
                    return
                if self.path == "/api/v1/models":
                    if fake.native_status != 200:
                        self._json(fake.native_status, {"error": "not found"})
                    else:
                        self._json(200, fake.native_models)
                elif self.path == "/v1/models":
                    self._json(200, fake.compat_models)
                else:
                    self._json(404, {"error": "unknown route"})

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length) or b"null")
                self._record(body)
                if not self._auth_ok():
                    return
                if self.path != "/v1/chat/completions":
                    self._json(404, {"error": "unknown route"})
                    return
                if fake.chat_status != 200:
                    self._json(fake.chat_status, fake.chat_error_body)
                    return
                model = fake.model_echo or body.get("model")
                if not fake.stream_mode:
                    self._json(
                        200,
                        {
                            "model": model,
                            "choices": [
                                {
                                    "message": {"role": "assistant", "content": "".join(fake.reply_chunks)},
                                    "finish_reason": fake.finish_reason,
                                }
                            ],
                            "usage": {"prompt_tokens": 12, "completion_tokens": 3},
                        },
                    )
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()
                try:
                    if fake.first_delay_s:
                        time.sleep(fake.first_delay_s)
                    for line in fake.raw_stream if fake.raw_stream is not None else self._lines(model):
                        self.wfile.write(line)
                        self.wfile.flush()
                        if fake.chunk_delay_s:
                            time.sleep(fake.chunk_delay_s)
                except ConnectionError:
                    # BrokenPipe/ConnectionReset on Linux, ConnectionAborted (WinError 10053) on Windows.
                    fake.client_disconnected.set()
                self.close_connection = True

            def _lines(self, model: str) -> list[bytes]:
                def event(payload: Any) -> bytes:
                    return b"data: " + json.dumps(payload).encode() + b"\n\n"

                base = {"id": "chatcmpl-1", "object": "chat.completion.chunk", "model": model}
                lines = [
                    event(
                        {
                            **base,
                            "choices": [
                                {"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}
                            ],
                        }
                    )
                ]
                for piece in fake.reasoning_chunks:
                    lines.append(
                        event(
                            {
                                **base,
                                "choices": [
                                    {
                                        "index": 0,
                                        "delta": {"reasoning_content": piece},
                                        "finish_reason": None,
                                    }
                                ],
                            }
                        )
                    )
                for piece in fake.reply_chunks:
                    lines.append(
                        event(
                            {
                                **base,
                                "choices": [
                                    {"index": 0, "delta": {"content": piece}, "finish_reason": None}
                                ],
                            }
                        )
                    )
                last: dict[str, Any] = {
                    **base,
                    "choices": [{"index": 0, "delta": {}, "finish_reason": fake.finish_reason}],
                }
                if fake.include_usage:
                    last["usage"] = {"prompt_tokens": 12, "completion_tokens": len(fake.reply_chunks)}
                lines.append(event(last))
                if fake.send_done:
                    lines.append(b"data: [DONE]\n\n")
                return lines

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
