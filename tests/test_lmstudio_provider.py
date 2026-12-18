import json
import threading
import unittest
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, HTTPServer

from apex.config.schema import ModelEndpoint
from apex.errors import ModelProviderError
from apex.models.lmstudio import LMStudioProvider
from apex.models.model import GenerationRequest
from apex.models.ollama import OllamaProvider
from apex.models.provider import get_default_provider
from apex.obs.status import DataStatus


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, body):
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.reply({"data": [{"id": "test/model"}]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.last = body
        self.server.calls += 1
        message = {"content": "text"}
        if self.server.tool:
            message["tool_calls"] = [{"id": "test"}]
        payload = {"model": "wrong" if self.server.wrong else "test/model",
                   "choices": [{"message": message, "finish_reason": "stop"}]}
        if not self.server.omit_usage:
            payload["usage"] = {"prompt_tokens": 9, "completion_tokens": 1}
        self.reply(payload)


class TestLMStudioProvider(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), Fixture)
        self.server.calls = 0
        self.server.wrong = False
        self.server.tool = False
        self.server.omit_usage = False
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.endpoint = ModelEndpoint("local", "lmstudio", f"http://127.0.0.1:{self.server.server_port}/v1",
                                      "test/model", 2048)
        self.provider = get_default_provider(self.endpoint)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def test_factory_compatibility(self):
        self.assertIsInstance(self.provider, LMStudioProvider)
        self.assertIsInstance(get_default_provider(replace(self.endpoint, runtime="ollama")), OllamaProvider)

    def test_real_http_fixture(self):
        self.assertTrue(self.provider.detect().is_available)
        result = self.provider.generate(GenerationRequest(self.endpoint, "test", max_tokens=50, temperature=.2))
        self.assertEqual(result.text, "text")
        self.assertEqual(result.model_used, "test/model")
        self.assertEqual(result.tokens_prompt.status, DataStatus.REAL)
        self.assertEqual(result.tokens_prompt.value, 9)
        self.assertEqual(self.server.last["max_tokens"], 50)
        self.assertNotIn("tools", self.server.last)

    def test_reject_remote_url(self):
        with self.assertRaises(ValueError):
            LMStudioProvider(replace(self.endpoint, url="http://example.invalid:1234/v1"))

    def test_cancel_before_request(self):
        event = threading.Event()
        event.set()
        with self.assertRaises(ModelProviderError):
            self.provider.generate(GenerationRequest(self.endpoint, "test", cancel_event=event))
        self.assertEqual(self.server.calls, 0)

    def test_mismatch_identity(self):
        self.server.wrong = True
        with self.assertRaises(ModelProviderError):
            self.provider.generate(GenerationRequest(self.endpoint, "test"))

    def test_request_endpoint_mismatch(self):
        with self.assertRaises(ModelProviderError):
            self.provider.generate(GenerationRequest(replace(self.endpoint, served_model="other"), "test"))
        self.assertEqual(self.server.calls, 0)

    def test_missing_model(self):
        endpoint = replace(self.endpoint, served_model="missing")
        p = LMStudioProvider(endpoint)
        self.assertFalse(p.detect().is_available)
        with self.assertRaises(ModelProviderError):
            p.generate(GenerationRequest(endpoint, "test"))
        self.assertEqual(self.server.calls, 0)

    def test_unknown_usage_not_zero(self):
        self.server.omit_usage = True
        result = self.provider.generate(GenerationRequest(self.endpoint, "test"))
        self.assertEqual(result.tokens_prompt.status, DataStatus.UNKNOWN)
        self.assertIsNone(result.tokens_prompt.value)

    def test_tool_response_is_refused(self):
        self.server.tool = True
        with self.assertRaises(ModelProviderError) as ctx:
            self.provider.generate(GenerationRequest(self.endpoint, "SECRET_FIXTURE"))
        self.assertNotIn("SECRET_FIXTURE", str(ctx.exception))

    def test_invalid_budget_no_post(self):
        for value in (True, 0, 2049, 9000):
            with self.subTest(value=value), self.assertRaises(ModelProviderError):
                self.provider.generate(GenerationRequest(self.endpoint, "test", max_tokens=value))
        self.assertEqual(self.server.calls, 0)


if __name__ == "__main__":
    unittest.main()
