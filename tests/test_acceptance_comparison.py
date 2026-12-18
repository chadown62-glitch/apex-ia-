import copy
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from apex.acceptance_comparison import compare_reports
from apex.model_acceptance import CASES, evaluate_model


def report(answer=None):
    value = evaluate_model("test/model", lambda prompt: (
        "test/model", answer if answer is not None else next(c.answer for c in CASES if c.prompt == prompt)
    ))
    value.update(backend="lmstudio", settings=dict(context=2048, timeout=120, max_tokens=256, temperature=0.0))
    return value


class ComparisonTests(unittest.TestCase):
    def test_equal(self):
        result = compare_reports(report(), report())
        self.assertTrue(result["no_observed_regression"])
        self.assertEqual(result["counts"]["equal"], 4)

    def test_equal_failures_do_not_qualify(self):
        result = compare_reports(report("wrong"), report("wrong"))
        self.assertTrue(result["no_observed_regression"])
        self.assertFalse(result["candidate_all_cases_pass"])

    def test_regression(self):
        result = compare_reports(report(), report("wrong"))
        self.assertFalse(result["no_observed_regression"])
        self.assertEqual(result["counts"]["regressed"], 4)

    def test_improvement(self):
        self.assertEqual(compare_reports(report("wrong"), report())["counts"]["improved"], 4)

    def test_partial_error_not_pass(self):
        candidate = report()
        candidate.update(passed=0, success=False, cases=[dict(id="arithmetic", status="ERROR", elapsed_s=0)])
        result = compare_reports(report(), candidate)
        self.assertEqual(result["counts"]["unknown"], 4)
        self.assertFalse(result["no_observed_regression"])

    def test_different_settings(self):
        candidate = report()
        candidate["settings"]["context"] = 4096
        with self.assertRaises(ValueError):
            compare_reports(report(), candidate)

    def test_reject_invalid_reports(self):
        candidate = report()
        for key, value in (("schema", "apex.model-acceptance.v1"), ("suite_sha256", "0"*64), ("passed", True), ("success", False),
                           ("cases", candidate["cases"][:-1]), ("total", 3), ("backend", [])):
            with self.subTest(key=key):
                altered = dict(candidate, **{key: value})
                with self.assertRaises(ValueError):
                    compare_reports(report(), altered)

    def test_reject_invalid_rows(self):
        for key, value in (("elapsed_s", float("nan")), ("elapsed_s", True), ("id", []), ("status", [])):
            candidate = report()
            candidate["cases"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                compare_reports(report(), candidate)

    def test_duplicate_row(self):
        candidate = report()
        candidate["cases"][1] = copy.deepcopy(candidate["cases"][0])
        with self.assertRaises(ValueError):
            compare_reports(report(), candidate)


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
        self.server.calls.append(body)
        prompt = body["messages"][-1]["content"]
        answer = next(c.answer for c in CASES if c.prompt == prompt)
        if self.server.fail:
            answer = "incorrect"
        self.reply({"model": "test/model", "choices": [{"message": {"content": answer}, "finish_reason": self.server.reason}]})


class EndToEndCLI(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), Fixture)
        self.server.calls = []
        self.server.fail = False
        self.server.reason = "stop"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def run_module(self, name, *args):
        return subprocess.run([sys.executable, "-m", name, *map(str, args)],
                              capture_output=True, text=True, timeout=20,
                              cwd=Path(__file__).resolve().parents[1])

    def qualify(self, model="test/model"):
        return self.run_module("scripts.qualify_local_model", "--model", model, "--backend", "lmstudio",
                               "--port", self.server.server_port)

    def test_workflow_end_to_end(self):
        baseline = self.qualify()
        self.assertEqual(baseline.returncode, 0, baseline.stderr)
        report = json.loads(baseline.stdout)
        self.assertEqual(report["passed"], 4)
        self.assertEqual(report["measurements"]["completed_calls"], 4)
        self.assertEqual(report["measurements"]["completion_tokens"]["status"], "unknown")
        self.assertEqual(report["measurements"]["wall_time_s"]["status"], "real")
        self.server.fail = True
        candidate = self.qualify()
        self.assertEqual(candidate.returncode, 1, candidate.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a.json", Path(tmp)/"b.json"
            a.write_text(baseline.stdout, encoding="utf-8")
            b.write_text(candidate.stdout, encoding="utf-8")
            result = self.run_module("scripts.compare_acceptance", a, b)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(json.loads(result.stdout)["counts"]["regressed"], 4)
            self.assertEqual(self.run_module("scripts.compare_acceptance", a, a).returncode, 0)
            b.write_text('{"duplicate":1,"duplicate":2}', encoding="utf-8")
            self.assertEqual(self.run_module("scripts.compare_acceptance", a, b).returncode, 2)
        self.assertEqual(len(self.server.calls), 8)
        self.assertTrue(all("tools" not in body for body in self.server.calls))

    def test_truncated_exact_answer_is_not_pass(self):
        self.server.reason = "length"
        result = self.qualify()
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertEqual(report["cases"][0]["status"], "ERROR")
        self.assertFalse(report["success"])
        self.assertEqual(len(self.server.calls), 1)

    def test_missing_finish_reason_is_not_pass(self):
        self.server.reason = None
        result = self.qualify()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["cases"][0]["status"], "ERROR")

    def test_unavailable_model_no_generation(self):
        result = self.qualify("missing")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["cases"][0]["status"], "ERROR")
        self.assertEqual(self.server.calls, [])


if __name__ == "__main__":
    unittest.main()
