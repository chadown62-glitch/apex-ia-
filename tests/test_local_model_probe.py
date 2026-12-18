import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.error import HTTPError

from apex.local_model_probe import LocalChatProbe
from apex.model_acceptance import CASES, evaluate_model


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, body):
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.server.mode == "redirect":
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1:9/")
            self.end_headers()
        else:
            self.reply({"data": [{"id": "test/model"}]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.last = body
        prompt = body["messages"][0]["content"]
        answer = next((c.answer for c in CASES if c.prompt == prompt), "ok")
        msg = {"content": answer}
        if self.server.mode == "tool":
            msg["tool_calls"] = [{"id": "mock"}]
        self.reply({"model": "wrong" if self.server.mode == "mismatch" else "test/model",
                    "choices": [{"message": msg}]})


class TestLocalProbe(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.server.mode = "normal"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.probe = LocalChatProbe("test/model", port=self.server.server_port, timeout=2)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def test_smoke_http_fixture(self):
        r = evaluate_model("test/model", self.probe.generate)
        self.assertTrue(r["success"])
        self.assertEqual(self.server.last["stream"], False)
        self.assertNotIn("tools", self.server.last)

    def test_missing_model(self):
        p = LocalChatProbe("missing", port=self.server.server_port, timeout=2)
        self.assertFalse(p.available())
        with self.assertRaises(ValueError):
            p.generate("test")

    def test_model_mismatch(self):
        self.server.mode = "mismatch"
        r = evaluate_model("test/model", self.probe.generate)
        self.assertEqual(r["cases"][0]["status"], "MODEL_MISMATCH")

    def test_redirect_refused(self):
        self.server.mode = "redirect"
        with self.assertRaises(HTTPError):
            self.probe.available()

    def test_tool_output_refused(self):
        self.server.mode = "tool"
        with self.assertRaises(ValueError):
            self.probe.generate("test")

    def test_invalid_port(self):
        with self.assertRaises(ValueError):
            LocalChatProbe("test", port=0)

    def test_invalid_timeout(self):
        with self.assertRaises(ValueError):
            LocalChatProbe("test", timeout=301)


if __name__ == "__main__":
    unittest.main()
