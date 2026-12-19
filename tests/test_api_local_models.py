"""E151: `/api/v1/local-models` and `/api/v1/chat` against a scripted fake LM Studio."""

from __future__ import annotations

import json
import os
import socket
import threading
import unittest

from fastapi.testclient import TestClient

from apex.api.app import create_app
from apex.api.routes import local_models
from apex.api.routes.local_models import ChatSlots
from tests.fake_lmstudio import FakeLMStudio

LOCAL = "http://127.0.0.1"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _events(response) -> list[dict]:
    out = []
    for line in response.iter_lines():
        if line.startswith("data: "):
            out.append(json.loads(line[6:]))
    return out


class ApiCase(unittest.TestCase):
    def setUp(self) -> None:
        self.fake = FakeLMStudio().start()
        self.addCleanup(self.fake.stop)
        self._saved = {k: os.environ.get(k) for k in ("APEX_LMSTUDIO_PORT", "APEX_LOCAL_MODEL_TOKEN")}
        os.environ["APEX_LMSTUDIO_PORT"] = str(self.fake.port)
        os.environ.pop("APEX_LOCAL_MODEL_TOKEN", None)
        self.addCleanup(self._restore)
        self.client = TestClient(create_app(), base_url=LOCAL)

    def _restore(self) -> None:
        for key, value in self._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def chat(self, body: dict, **kwargs):
        return self.client.stream("POST", "/api/v1/chat", json=body, **kwargs)


class TestLocalModelsRoute(ApiCase):
    def test_lists_models_with_real_status(self) -> None:
        response = self.client.get("/api/v1/local-models")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "real")
        self.assertEqual(body["data"]["source"], "native")
        self.assertEqual(body["data"]["port"], self.fake.port)
        keys = [m["key"] for m in body["data"]["models"]]
        self.assertEqual(
            keys, ["qwen/qwen3-8b", "openai/gpt-oss-20b", "text-embedding-nomic-embed-text-v1.5"]
        )
        self.assertTrue(body["data"]["models"][0]["loaded"])

    def test_unreachable_lm_studio_is_unknown_with_a_hint_never_an_error(self) -> None:
        os.environ["APEX_LMSTUDIO_PORT"] = str(_free_port())
        body = self.client.get("/api/v1/local-models").json()
        self.assertEqual(body["status"], "unknown")
        self.assertIsNone(body["data"])
        self.assertIn("LM Studio", body["detail"])
        self.assertIn("APEX_LMSTUDIO_PORT", body["detail"])

    def test_invalid_port_configuration_is_reported(self) -> None:
        os.environ["APEX_LMSTUDIO_PORT"] = "not-a-port"
        body = self.client.get("/api/v1/local-models").json()
        self.assertEqual(body["status"], "unknown")
        self.assertIn("configuration", body["detail"])

    def test_non_loopback_host_and_foreign_origin_are_refused(self) -> None:
        self.assertEqual(
            TestClient(create_app(), base_url="http://evil.example")
            .get("/api/v1/local-models")
            .status_code,
            403,
        )
        self.assertEqual(
            self.client.get("/api/v1/local-models", headers={"Origin": "https://evil.example"}).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(
                "/api/v1/local-models", headers={"Origin": "http://localhost:5173"}
            ).status_code,
            200,
        )
        self.assertEqual(
            TestClient(create_app(), base_url="http://localhost:8000")
            .get("/api/v1/local-models")
            .status_code,
            200,
        )
        self.assertEqual(self.fake.requests[-1][1], "/api/v1/models")


class TestChatRoute(ApiCase):
    def test_streams_deltas_then_done(self) -> None:
        with self.chat({"model": "qwen/qwen3-8b", "messages": [{"role": "user", "content": "Salut"}]}) as r:
            self.assertEqual(r.status_code, 200)
            self.assertTrue(r.headers["content-type"].startswith("text/event-stream"))
            events = _events(r)
        self.assertEqual(
            [e["text"] for e in events if e["type"] == "delta"], ["Bonjour", " depuis", " LM Studio."]
        )
        done = events[-1]
        self.assertEqual(done["type"], "done")
        self.assertEqual(done["completion_tokens"], 3)
        self.assertIs(done["model_matches_request"], True)
        self.assertFalse(done["cancelled"])
        self.assertEqual(local_models.chat_slots.active(), 0)

    def test_backend_failure_becomes_an_error_event(self) -> None:
        self.fake.chat_status = 400
        with self.chat({"model": "m", "messages": [{"role": "user", "content": "x"}]}) as r:
            events = _events(r)
        self.assertEqual(
            events, [{"type": "error", "kind": "http", "detail": "HTTP 400: model not loaded"}]
        )
        self.assertEqual(local_models.chat_slots.active(), 0)

    def test_unreachable_backend_becomes_an_error_event(self) -> None:
        os.environ["APEX_LMSTUDIO_PORT"] = str(_free_port())
        with self.chat({"model": "m", "messages": [{"role": "user", "content": "x"}]}) as r:
            events = _events(r)
        self.assertEqual(events[0]["type"], "error")
        self.assertEqual(events[0]["kind"], "unreachable")

    def test_invalid_conversations_are_rejected_before_any_backend_call(self) -> None:
        bad = [
            {"model": "m", "messages": []},
            {"model": "", "messages": [{"role": "user", "content": "x"}]},
            {"model": "m", "messages": [{"role": "tool", "content": "x"}]},
            {"model": "m", "messages": [{"role": "assistant", "content": "x"}]},
            {
                "model": "m",
                "messages": [{"role": "user", "content": "x"}, {"role": "system", "content": "s"}],
            },
            {"model": "m", "messages": [{"role": "user", "content": "x"}], "temperature": 3},
            {"model": "m", "messages": [{"role": "user", "content": "x"}], "max_tokens": 0},
        ]
        for body in bad:
            self.assertEqual(self.client.post("/api/v1/chat", json=body).status_code, 422, body)
        self.assertEqual([r for r in self.fake.requests if r[0] == "POST"], [])
        self.assertEqual(local_models.chat_slots.active(), 0)

    def test_browser_guards(self) -> None:
        body = {"model": "m", "messages": [{"role": "user", "content": "x"}]}
        self.assertEqual(
            TestClient(create_app(), base_url="http://evil.example")
            .post("/api/v1/chat", json=body)
            .status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/chat", json=body, headers={"Origin": "https://evil.example"}
            ).status_code,
            403,
        )
        response = self.client.post(
            "/api/v1/chat", content=json.dumps(body), headers={"Content-Type": "text/plain"}
        )
        self.assertIn(response.status_code, (415, 422))
        self.assertEqual([r for r in self.fake.requests if r[0] == "POST"], [])

    def test_concurrency_is_bounded_with_429(self) -> None:
        leases = [local_models.chat_slots.acquire(60) for _ in range(local_models.MAX_CONCURRENT_CHATS)]
        try:
            response = self.client.post(
                "/api/v1/chat", json={"model": "m", "messages": [{"role": "user", "content": "x"}]}
            )
            self.assertEqual(response.status_code, 429)
        finally:
            for lease in leases:
                local_models.chat_slots.release(lease)

    def test_closing_the_stream_early_cancels_the_backend_reply(self) -> None:
        self.fake.reply_chunks = [f"t{i} " for i in range(400)]
        self.fake.chunk_delay_s = 0.01
        with self.chat({"model": "m", "messages": [{"role": "user", "content": "x"}]}) as r:
            for line in r.iter_lines():
                if line.startswith("data: ") and json.loads(line[6:])["type"] == "delta":
                    break
        self.assertTrue(
            self.fake.client_disconnected.wait(10),
            "LM Studio must see its connection closed after the panel stops reading",
        )
        self.assertEqual(local_models.chat_slots.active(), 0)


class TestRelay(unittest.TestCase):
    def test_closing_the_relay_sets_cancel_and_releases_the_slot(self) -> None:
        """Independent of garbage collection: the events generator is kept
        alive here, so only the relay's own cleanup can signal the cancel."""
        import asyncio

        from apex.local_chat import ChatDelta

        cancel = threading.Event()
        produced = []

        def events():
            for i in range(100):
                if cancel.is_set():
                    produced.append("cancelled")
                    return
                produced.append(i)
                yield ChatDelta(f"t{i}")

        source = events()
        lease = local_models.chat_slots.acquire(60)

        async def scenario() -> None:
            relay = local_models._relay(source, cancel, lease)
            first = await relay.__anext__()
            self.assertIn(b'"type": "delta"', first)
            await relay.aclose()

        asyncio.run(scenario())
        self.assertTrue(cancel.is_set())
        self.assertEqual(local_models.chat_slots.active(), 0)
        self.assertEqual(list(source), [])
        self.assertEqual(produced, [0, "cancelled"])


class TestChatSlots(unittest.TestCase):
    def test_leases_are_bounded_idempotent_and_expire(self) -> None:
        now = [0.0]
        slots = ChatSlots(2, clock=lambda: now[0])
        a, b = slots.acquire(10), slots.acquire(10)
        self.assertIsNotNone(a)
        self.assertIsNone(slots.acquire(10))
        slots.release(a)
        slots.release(a)
        self.assertEqual(slots.active(), 1)
        c = slots.acquire(10)
        self.assertIsNotNone(c)
        now[0] = 10 + local_models.LEASE_MARGIN_S + 0.1
        self.assertEqual(slots.active(), 0)
        self.assertIsNotNone(slots.acquire(10))
        del b

    def test_thread_safety_under_contention(self) -> None:
        slots = ChatSlots(3)
        granted = []
        lock = threading.Lock()

        def worker() -> None:
            lease = slots.acquire(60)
            if lease is not None:
                with lock:
                    granted.append(lease)

        threads = [threading.Thread(target=worker) for _ in range(50)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(granted), 3)
        self.assertEqual(len(set(granted)), 3)


if __name__ == "__main__":
    unittest.main()
