"""E151: LM Studio model catalog and streaming chat against a scripted fake server."""

from __future__ import annotations

import socket
import threading
import time
import unittest

from apex.local_chat import (
    ChatDelta,
    ChatDone,
    ChatMessage,
    LocalChatError,
    LocalLMStudio,
    ReasoningDelta,
    resolve_port,
    resolve_token,
    validate_messages,
)
from tests.fake_lmstudio import FakeLMStudio


def _user(text: str = "Salut") -> list[ChatMessage]:
    return [ChatMessage("user", text)]


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class FakeServerCase(unittest.TestCase):
    def setUp(self) -> None:
        self.fake = FakeLMStudio().start()
        self.addCleanup(self.fake.stop)
        self.client = LocalLMStudio(port=self.fake.port)

    def collect(self, *args, **kwargs) -> list:
        return list(self.client.stream_chat(*args, **kwargs))


class TestCatalog(FakeServerCase):
    def test_native_list_reports_load_state_quantization_size_and_context(self) -> None:
        catalog = self.client.catalog()
        self.assertEqual(catalog.source, "native")
        self.assertEqual(catalog.port, self.fake.port)
        self.assertEqual(catalog.skipped, 0)
        by_key = {m.key: m for m in catalog.models}
        qwen = by_key["qwen/qwen3-8b"]
        self.assertTrue(qwen.loaded)
        self.assertEqual(qwen.loaded_context_length, 8192)
        self.assertEqual(qwen.max_context_length, 40960)
        self.assertEqual(qwen.quantization, "Q4_K_M")
        self.assertEqual(qwen.bits_per_weight, 4.0)
        self.assertEqual(qwen.size_bytes, 5_027_784_512)
        self.assertEqual(qwen.params, "8B")
        self.assertIs(qwen.trained_for_tool_use, True)
        self.assertIs(by_key["openai/gpt-oss-20b"].loaded, False)
        self.assertEqual(by_key["text-embedding-nomic-embed-text-v1.5"].type, "embedding")
        self.assertEqual(self.fake.requests[0][:2], ("GET", "/api/v1/models"))

    def test_falls_back_to_openai_list_when_native_route_is_absent(self) -> None:
        self.fake.native_status = 404
        catalog = self.client.catalog()
        self.assertEqual(catalog.source, "openai-compat")
        self.assertEqual([m.key for m in catalog.models], ["qwen/qwen3-8b"])
        self.assertIsNone(catalog.models[0].loaded, "load state is unknown from /v1/models")
        self.assertEqual([r[1] for r in self.fake.requests], ["/api/v1/models", "/v1/models"])

    def test_other_http_errors_do_not_fall_back(self) -> None:
        self.fake.native_status = 500
        with self.assertRaises(LocalChatError) as ctx:
            self.client.catalog()
        self.assertEqual(ctx.exception.kind, "http")
        self.assertEqual(len(self.fake.requests), 1)

    def test_malformed_and_duplicate_entries_are_skipped_and_counted(self) -> None:
        self.fake.native_models = {
            "models": [
                {"key": "a"},
                {"key": ""},
                "nonsense",
                {"no_key": 1},
                {"key": "a"},
                {"key": "b"},
            ]
        }
        catalog = self.client.catalog()
        self.assertEqual([m.key for m in catalog.models], ["a", "b"])
        self.assertEqual(catalog.skipped, 4)

    def test_unexpected_shape_is_a_protocol_error(self) -> None:
        self.fake.native_models = {"models": {"key": "a"}}
        with self.assertRaises(LocalChatError) as ctx:
            self.client.catalog()
        self.assertEqual(ctx.exception.kind, "protocol")

    def test_unreachable_server_is_reported_as_such(self) -> None:
        with self.assertRaises(LocalChatError) as ctx:
            LocalLMStudio(port=_free_port()).catalog()
        self.assertEqual(ctx.exception.kind, "unreachable")

    def test_token_is_sent_only_when_configured_and_401_explains_the_fix(self) -> None:
        self.fake.require_token = "secret-token"
        with self.assertRaises(LocalChatError) as ctx:
            self.client.catalog()
        self.assertIn("APEX_LOCAL_MODEL_TOKEN", str(ctx.exception))
        self.assertNotIn("secret-token", str(ctx.exception))
        catalog = LocalLMStudio(port=self.fake.port, api_token="secret-token").catalog()
        self.assertEqual(catalog.source, "native")

    def test_proxy_environment_is_ignored(self) -> None:
        import os

        saved = {k: os.environ.get(k) for k in ("HTTP_PROXY", "http_proxy", "NO_PROXY", "no_proxy")}
        os.environ["HTTP_PROXY"] = os.environ["http_proxy"] = "http://127.0.0.1:9"
        os.environ.pop("NO_PROXY", None)
        os.environ.pop("no_proxy", None)
        try:
            self.assertEqual(LocalLMStudio(port=self.fake.port).catalog().source, "native")
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


class TestStreamingChat(FakeServerCase):
    def test_reply_is_streamed_in_order_and_ends_with_measured_done(self) -> None:
        events = self.collect("qwen/qwen3-8b", _user())
        deltas = [e.text for e in events if isinstance(e, ChatDelta)]
        self.assertEqual(deltas, ["Bonjour", " depuis", " LM Studio."])
        done = events[-1]
        self.assertIsInstance(done, ChatDone)
        self.assertEqual(sum(isinstance(e, ChatDone) for e in events), 1)
        self.assertEqual(done.finish_reason, "stop")
        self.assertEqual(done.model_used, "qwen/qwen3-8b")
        self.assertIs(done.model_matches_request, True)
        self.assertEqual((done.prompt_tokens, done.completion_tokens), (12, 3))
        self.assertEqual(done.reply_chars, len("Bonjour depuis LM Studio."))
        self.assertIsNotNone(done.first_token_s)
        self.assertGreaterEqual(done.elapsed_s, done.first_token_s)
        self.assertFalse(done.cancelled)

    def test_request_carries_the_whole_conversation_and_only_set_options(self) -> None:
        convo = [
            ChatMessage("system", "Réponds en français."),
            ChatMessage("user", "Q1"),
            ChatMessage("assistant", "R1"),
            ChatMessage("user", "Q2"),
        ]
        self.collect("qwen/qwen3-8b", convo)
        body = self.fake.requests[-1][3]
        self.assertEqual(body["messages"], [{"role": m.role, "content": m.content} for m in convo])
        self.assertIs(body["stream"], True)
        self.assertNotIn("temperature", body, "unset options must leave LM Studio's model settings")
        self.assertNotIn("max_tokens", body)
        self.assertNotIn("tools", body)
        self.collect("qwen/qwen3-8b", _user(), temperature=0.7, max_tokens=64)
        body = self.fake.requests[-1][3]
        self.assertEqual((body["temperature"], body["max_tokens"]), (0.7, 64))

    def test_unknown_token_counts_stay_unknown(self) -> None:
        self.fake.include_usage = False
        done = self.collect("qwen/qwen3-8b", _user())[-1]
        self.assertIsNone(done.prompt_tokens)
        self.assertIsNone(done.completion_tokens)

    def test_reasoning_is_kept_apart_from_the_reply(self) -> None:
        self.fake.reasoning_chunks = ["Je réfléchis", "…"]
        events = self.collect("openai/gpt-oss-20b", _user())
        self.assertEqual([e.text for e in events if isinstance(e, ReasoningDelta)], ["Je réfléchis", "…"])
        self.assertEqual(
            "".join(e.text for e in events if isinstance(e, ChatDelta)), "Bonjour depuis LM Studio."
        )

    def test_a_different_returned_model_is_reported_not_hidden(self) -> None:
        self.fake.model_echo = "some-other-model"
        done = self.collect("qwen/qwen3-8b", _user())[-1]
        self.assertEqual(done.model_used, "some-other-model")
        self.assertIs(done.model_matches_request, False)

    def test_finish_reason_without_done_marker_is_accepted(self) -> None:
        self.fake.send_done = False
        done = self.collect("qwen/qwen3-8b", _user())[-1]
        self.assertEqual(done.finish_reason, "stop")

    def test_truncated_stream_is_an_error_not_a_complete_reply(self) -> None:
        self.fake.send_done = False
        self.fake.finish_reason = None
        events = []
        with self.assertRaises(LocalChatError) as ctx:
            for event in self.client.stream_chat("qwen/qwen3-8b", _user()):
                events.append(event)
        self.assertEqual(ctx.exception.kind, "protocol")
        self.assertFalse(any(isinstance(e, ChatDone) for e in events))

    def test_malformed_chunk_is_refused(self) -> None:
        self.fake.raw_stream = [b"data: {not json}\n\n"]
        with self.assertRaises(LocalChatError) as ctx:
            self.collect("qwen/qwen3-8b", _user())
        self.assertEqual(ctx.exception.kind, "protocol")

    def test_duplicate_keys_and_nan_are_refused(self) -> None:
        valid = b'"choices": [{"delta": {"content": "a"}, "finish_reason": "stop"}]'
        for extra in (b'"model": "m", "model": "other"', b'"model": "m", "x": NaN'):
            self.fake.raw_stream = [b"data: {" + extra + b", " + valid + b"}\n\n", b"data: [DONE]\n\n"]
            with self.assertRaises(LocalChatError) as ctx:
                self.collect("m", _user())
            self.assertEqual(ctx.exception.kind, "protocol")
        self.fake.raw_stream = [b'data: {"model": "m", ' + valid + b"}\n\n", b"data: [DONE]\n\n"]
        self.assertEqual(self.collect("m", _user())[-1].finish_reason, "stop")

    def test_tool_calls_are_refused(self) -> None:
        self.fake.raw_stream = [
            b'data: {"model": "m", "choices": [{"delta": {"tool_calls": [{"id": "1"}]}}]}\n\n',
            b"data: [DONE]\n\n",
        ]
        with self.assertRaises(LocalChatError) as ctx:
            self.collect("m", _user())
        self.assertEqual(ctx.exception.kind, "refused")

    def test_in_stream_error_is_surfaced_without_reply_text(self) -> None:
        self.fake.raw_stream = [
            b'data: {"model": "m", "choices": [{"delta": {"content": "secret reply"}}]}\n\n',
            b'data: {"error": {"message": "Model unloaded\\nmid-stream"}}\n\n',
        ]
        with self.assertRaises(LocalChatError) as ctx:
            self.collect("m", _user("secret prompt"))
        message = str(ctx.exception)
        self.assertIn("Model unloaded mid-stream", message)
        self.assertNotIn("secret", message)

    def test_sse_comments_and_other_fields_are_ignored(self) -> None:
        self.fake.raw_stream = [
            b": keep-alive\n\n",
            b"event: message\n",
            b"id: 1\n",
            b'data: {"model": "m", "choices": [{"delta": {"content": "ok"}, "finish_reason": "stop"}]}\n\n',
            b"data: [DONE]\n\n",
        ]
        events = self.collect("m", _user())
        self.assertEqual([e.text for e in events if isinstance(e, ChatDelta)], ["ok"])

    def test_oversized_line_is_refused(self) -> None:
        self.fake.raw_stream = [b"data: " + b"x" * (1024 * 1024 + 10) + b"\n\n"]
        with self.assertRaises(LocalChatError) as ctx:
            self.collect("m", _user())
        self.assertEqual(ctx.exception.kind, "protocol")

    def test_http_error_detail_is_bounded_and_single_line(self) -> None:
        self.fake.chat_status = 400
        self.fake.chat_error_body = {"error": {"message": "No model loaded\r\n" + "z" * 1000}}
        with self.assertRaises(LocalChatError) as ctx:
            self.collect("m", _user())
        self.assertEqual(ctx.exception.kind, "http")
        self.assertIn("HTTP 400: No model loaded", str(ctx.exception))
        self.assertNotIn("\n", str(ctx.exception))
        self.assertLess(len(ctx.exception.detail), 400)

    def test_non_streaming_server_reply_is_accepted_as_one_piece(self) -> None:
        self.fake.stream_mode = False
        events = self.collect("qwen/qwen3-8b", _user())
        self.assertEqual(
            [e.text for e in events if isinstance(e, ChatDelta)], ["Bonjour depuis LM Studio."]
        )
        self.assertEqual(events[-1].completion_tokens, 3)

    def test_cancel_stops_reading_closes_the_connection_and_says_so(self) -> None:
        self.fake.reply_chunks = [f"t{i} " for i in range(200)]
        self.fake.chunk_delay_s = 0.01
        cancel = threading.Event()
        events = []
        for event in self.client.stream_chat("qwen/qwen3-8b", _user(), cancel_event=cancel):
            events.append(event)
            if sum(isinstance(e, ChatDelta) for e in events) == 3:
                cancel.set()
        done = events[-1]
        self.assertTrue(done.cancelled)
        self.assertLess(sum(isinstance(e, ChatDelta) for e in events), 10)
        self.assertTrue(self.fake.client_disconnected.wait(5), "the server must see the connection closed")

    def test_total_time_budget_is_enforced(self) -> None:
        self.fake.reply_chunks = ["a"] * 50
        self.fake.chunk_delay_s = 0.05
        started = time.monotonic()
        with self.assertRaises(LocalChatError) as ctx:
            self.collect("qwen/qwen3-8b", _user(), timeout_s=0.5)
        self.assertEqual(ctx.exception.kind, "timeout")
        self.assertLess(time.monotonic() - started, 2.0)

    def test_silent_server_times_out(self) -> None:
        self.fake.first_delay_s = 2.0
        with self.assertRaises(LocalChatError) as ctx:
            self.collect("qwen/qwen3-8b", _user(), timeout_s=0.3)
        self.assertEqual(ctx.exception.kind, "timeout")


class TestValidation(unittest.TestCase):
    def test_conversation_rules(self) -> None:
        ok = [
            ChatMessage("system", "s"),
            ChatMessage("user", "u"),
            ChatMessage("assistant", ""),
            ChatMessage("user", "u2"),
        ]
        self.assertEqual(len(validate_messages(ok)), 4)
        bad = [
            [],
            [ChatMessage("assistant", "a")],
            [ChatMessage("user", "u"), ChatMessage("system", "late")],
            [ChatMessage("tool", "x")],
            [ChatMessage("user", "   ")],
            [ChatMessage("user", "x" * 100_001)],
            [ChatMessage("user", "x")] * 201,
            [ChatMessage("user", "x" * 99_000)] * 5,
        ]
        for messages in bad:
            with self.assertRaises(ValueError):
                validate_messages(messages)

    def test_options_are_validated_before_any_network_call(self) -> None:
        client = LocalLMStudio(port=_free_port())
        for kwargs in (
            {"temperature": -0.1},
            {"temperature": float("nan")},
            {"max_tokens": 0},
            {"max_tokens": True},
            {"timeout_s": 0},
            {"timeout_s": 4000},
        ):
            with self.assertRaises(ValueError):
                client.stream_chat("m", _user(), **kwargs)
        with self.assertRaises(ValueError):
            client.stream_chat("", _user())

    def test_port_and_token_resolution(self) -> None:
        self.assertEqual(resolve_port({}), 1234)
        self.assertEqual(resolve_port({"APEX_LMSTUDIO_PORT": " 4321 "}), 4321)
        for raw in ("0", "70000", "abc", "-1", "12.5"):
            with self.assertRaises(ValueError):
                resolve_port({"APEX_LMSTUDIO_PORT": raw})
        self.assertIsNone(resolve_token({}))
        self.assertIsNone(resolve_token({"APEX_LOCAL_MODEL_TOKEN": ""}))
        self.assertEqual(resolve_token({"APEX_LOCAL_MODEL_TOKEN": "t"}), "t")
        for port in (0, 65536, "1234", True):
            with self.assertRaises(ValueError):
                LocalLMStudio(port=port)


if __name__ == "__main__":
    unittest.main()
