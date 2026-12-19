import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from unittest.mock import MagicMock, Mock, patch
from urllib.error import HTTPError, URLError

from apex.models.model import GenerationResult
from apex.obs.status import Measurement
from apex.qualification_register import Scope
from apex.target_qualification import _runtime_preflight, qualify_target
from apex.model_acceptance import CASES as SMOKE_CASES
from apex.technical_acceptance import CASES as TECHNICAL_CASES
from apex.technical_comparison import compare_technical_reports
from scripts.qualify_target_pc import main

ANSWERS = {case.prompt: case.answer for case in SMOKE_CASES}
ANSWERS.update({case.prompt: case.expected_json for case in TECHNICAL_CASES})


def hardware(gpu=True, ram=True):
    def measure(value):
        return {"status": "real", "value": value}
    return {"schema": "apex.hardware-snapshot.v1", "platform": "fixture",
            "ram": {"total_bytes": measure(16 * 1024**3),
                    "available_bytes": measure(8 * 1024**3)} if ram else {},
            "nvidia_devices": measure([{"index": 0, "total_bytes": measure(8 * 1024**3),
                                       "available_bytes": measure(5 * 1024**3)}]) if gpu else
            {"status": "unknown", "value": None}}


class TargetQualificationTests(unittest.TestCase):
    def setUp(self):
        self.scope = Scope("build-fixture", "test-fixture", "model-fixture")
        self.provider = Mock()
        self.provider.generate.side_effect = lambda req: GenerationResult(
            text=ANSWERS[req.prompt], model_used=self.scope.model,
            tokens_prompt=Measurement.unknown(), tokens_completion=Measurement.unknown(),
            finish_reason="stop", elapsed_s=0.1)
        self.preflight = patch("apex.target_qualification._runtime_preflight",
                               return_value={"status": "READY", "runtime_reachable": True,
                                             "selected_model_listed": True, "timeout_s": 2})
        self.preflight_mock = self.preflight.start()
        self.addCleanup(self.preflight.stop)

    def evaluate(self, *, inventory=None, backend="ollama", gpu_index=0, **kwargs):
        with patch("apex.target_qualification.get_default_provider", return_value=self.provider) as factory, \
                patch("apex.target_qualification.snapshot", side_effect=inventory or [hardware(), hardware()]) as snap:
            report = qualify_target(self.scope, backend=backend, gpu_index=gpu_index, **kwargs)
        return report, factory, snap

    def test_complete_recipe(self):
        result, factory, snap = self.evaluate()
        self.assertEqual(self.provider.generate.call_count, 20)
        self.assertEqual(snap.call_count, 2)
        self.assertEqual(result["smoke"]["passed"], 4)
        self.assertEqual(result["technical"]["passed"], 16)
        self.assertTrue(result["ready_for_manual_review"])
        self.assertFalse(result["production_qualified"])
        self.assertFalse(result["training_authorized"])
        self.assertEqual(factory.call_args.args[0].url, "http://127.0.0.1:11434")
        self.assertEqual(factory.call_args.kwargs, {"local_qualification": True})
        self.preflight_mock.assert_called_once_with("ollama", 1234, self.scope.model, 120)
        self.assertTrue(result["runtime_reachable"])

    def test_preflight_failure_skips_provider_and_preserves_inventory(self):
        for status, reachable, listed in (
                ("UNAVAILABLE", False, None), ("LISTING_HTTP_ERROR", True, None),
                ("LISTING_INVALID", True, None), ("MODEL_NOT_LISTED", True, False),
                ("MODEL_IDENTITY_UNCONFIRMED", True, True)):
            with self.subTest(status=status):
                self.preflight_mock.return_value = {"status": status, "runtime_reachable": reachable,
                                                    "selected_model_listed": listed, "timeout_s": 2}
                report, factory, snap = self.evaluate()
                factory.assert_not_called()
                self.provider.generate.assert_not_called()
                self.assertEqual(report["smoke_status"], "NOT_RUN")
                self.assertEqual(report["technical_status"], "NOT_RUN")
                self.assertFalse(report["ready_for_manual_review"])
                self.assertFalse(report["provider_setup_error"])
                self.assertIs(report["runtime_reachable"], reachable)
                self.assertEqual(snap.call_count, 2)


    def test_lmstudio_loopback_and_request_settings(self):
        result, factory, snap = self.evaluate(backend="lmstudio", port=1235, context=4096, timeout=30)
        endpoint = factory.call_args.args[0]
        self.assertEqual(endpoint.url, "http://127.0.0.1:1235/v1")
        self.assertEqual(endpoint.max_context, 4096)
        request = self.provider.generate.call_args.args[0]
        self.assertEqual((request.max_tokens, request.timeout_s, request.temperature), (256, 30, 0.0))
        self.assertEqual(result["settings"]["context"], 4096)

    def test_no_gpu_probe_without_explicit_index(self):
        result, _, snap = self.evaluate(gpu_index=None, inventory=[hardware(False), hardware(False)])
        self.assertTrue(result["ready_for_manual_review"])
        self.assertIsNone(result["hardware"]["selected_gpu_index"])
        self.assertTrue(all(call.kwargs == {"include_nvidia": False} for call in snap.call_args_list))

    def test_unknown_gpu_blocks_manual_review(self):
        result, _, _ = self.evaluate(inventory=[hardware(), hardware(False)])
        self.assertTrue(result["technical"]["all_passed"])
        self.assertFalse(result["ready_for_manual_review"])
        self.assertIsNone(result["hardware"]["after_available"]["selected_vram_available_bytes"])

    def test_unknown_ram_blocks_manual_review(self):
        result, _, _ = self.evaluate(inventory=[hardware(ram=False), hardware()])
        self.assertFalse(result["ready_for_manual_review"])

    def test_inventory_exception_kept_unknown(self):
        result, _, _ = self.evaluate(inventory=[OSError("sensitive path"), hardware()])
        self.assertIsNone(result["hardware"]["before"])
        self.assertNotIn("sensitive path", json.dumps(result))
        self.assertFalse(result["ready_for_manual_review"])

    def test_smoke_failure_blocks_technical(self):
        original = self.provider.generate.side_effect
        self.provider.generate.side_effect = lambda req: (
            GenerationResult("wrong", self.scope.model, Measurement.unknown(), Measurement.unknown(),
                             "stop", 0.1) if req.prompt == SMOKE_CASES[0].prompt else original(req))
        result, _, snap = self.evaluate()
        self.assertEqual(self.provider.generate.call_count, 4)
        self.assertEqual(result["technical_status"], "NOT_RUN")
        self.assertIsNone(result["technical"])
        self.assertFalse(result["ready_for_manual_review"])
        self.assertEqual(snap.call_count, 2)

    def test_incomplete_response_stops(self):
        self.provider.generate.side_effect = lambda req: GenerationResult(
            "partial", self.scope.model, Measurement.unknown(), Measurement.unknown(), "length", 0.1)
        result, _, _ = self.evaluate()
        self.assertEqual(self.provider.generate.call_count, 1)
        self.assertEqual(result["smoke"]["cases"][0]["status"], "ERROR")
        self.assertEqual(result["smoke_termination_diagnostic"], "TOKEN_LIMIT")
        self.assertIsNone(result["technical"])

    def test_explicit_budget_and_technical_length_diagnostic(self):
        original = self.provider.generate.side_effect
        self.provider.generate.side_effect = lambda req: (
            GenerationResult("partial", self.scope.model, Measurement.unknown(), Measurement.unknown(),
                             "length", 0.1) if req.prompt == TECHNICAL_CASES[0].prompt else original(req))
        report, _, _ = self.evaluate(context=4096, max_tokens=1024)
        self.assertEqual(report["settings"]["max_tokens"], 1024)
        self.assertTrue(all(call.args[0].max_tokens == 1024 for call in self.provider.generate.call_args_list))
        self.assertEqual(self.provider.generate.call_count, 20)
        self.assertEqual(report["technical"]["cases"][0]["status"], "TOKEN_LIMIT")
        self.assertEqual(report["technical"]["passed"], 15)
        self.assertFalse(report["ready_for_manual_review"])

    def test_model_identity_mismatch_stops(self):
        self.provider.generate.side_effect = lambda req: GenerationResult(
            "42", "different", Measurement.unknown(), Measurement.unknown(), "stop", 0.1)
        result, _, _ = self.evaluate()
        self.assertEqual(result["smoke"]["cases"][0]["status"], "MODEL_MISMATCH")
        self.assertEqual(self.provider.generate.call_count, 1)

    def test_technical_failure_keeps_hardware(self):
        original = self.provider.generate.side_effect
        self.provider.generate.side_effect = lambda req: (
            GenerationResult("null", self.scope.model, Measurement.unknown(), Measurement.unknown(),
                             "stop", 0.1) if req.prompt == TECHNICAL_CASES[0].prompt else original(req))
        result, _, _ = self.evaluate()
        self.assertEqual(result["smoke_status"], "PASS")
        self.assertEqual(result["technical"]["passed"], 15)
        self.assertFalse(result["ready_for_manual_review"])
        self.assertEqual(result["hardware"]["after_available"]["ram_available_bytes"], 8*1024**3)

    def test_provider_setup_error(self):
        with patch("apex.target_qualification.get_default_provider", side_effect=RuntimeError("secret")), \
                patch("apex.target_qualification.snapshot", return_value=hardware()):
            result = qualify_target(self.scope, backend="ollama", gpu_index=0)
        self.assertTrue(result["provider_setup_error"])
        self.assertIsNone(result["smoke"])
        self.assertEqual(result["technical_status"], "NOT_RUN")
        self.assertNotIn("secret", json.dumps(result))

    def test_report_comparable(self):
        result, _, _ = self.evaluate()
        comparison = compare_technical_reports(result["technical"], result["technical"])
        self.assertEqual(comparison["counts"]["unchanged_pass"], 16)

    def test_no_raw_prompt_or_output(self):
        result, _, _ = self.evaluate()
        wire = json.dumps(result)
        self.assertNotIn(SMOKE_CASES[0].prompt, wire)
        self.assertNotIn(TECHNICAL_CASES[0].prompt, wire)

    def test_reject_invalid_settings_before_probe(self):
        with patch("apex.target_qualification.snapshot") as snap:
            for opts in ({"backend": "remote"}, {"backend": "ollama", "timeout": 301},
                         {"backend": "lmstudio", "port": 0}, {"backend": "ollama", "gpu_index": True},
                         {"backend": "ollama", "max_tokens": 0},
                         {"backend": "ollama", "context": 512, "max_tokens": 513}):
                with self.subTest(opts=opts), self.assertRaises(ValueError):
                    qualify_target(self.scope, **opts)
            snap.assert_not_called()
            self.preflight_mock.assert_not_called()


class RuntimePreflightTests(unittest.TestCase):
    def run_probe(self, payload=None, *, backend="ollama", port=1234, timeout=120, error=None):
        opener = MagicMock()
        if error is not None:
            opener.open.side_effect = error
        else:
            raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
            opener.open.return_value.__enter__.return_value.read.return_value = raw
        with patch("apex.target_qualification.urllib.request.build_opener",
                   return_value=opener) as factory:
            report = _runtime_preflight(backend, port, "model-fixture", timeout)
        return report, opener, factory

    def test_ollama_exact_listing_and_bounded_fixed_request(self):
        report, opener, factory = self.run_probe({
            "models": [{"name": "model-fixture", "model": "model-fixture"},
                       {"name": "private-inventory"}]})
        self.assertEqual(report["status"], "READY")
        self.assertTrue(report["runtime_reachable"])
        self.assertNotIn("private-inventory", json.dumps(report))
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, "http://127.0.0.1:11434/api/tags")
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(opener.open.call_args.kwargs["timeout"], 2)
        self.assertEqual(factory.call_args.args[0].proxies, {})
        self.assertEqual(factory.call_args.args[1].__class__.__name__, "_NoRedirect")
        opener.open.return_value.__enter__.return_value.read.assert_called_once_with(1024*1024+1)

    def test_lmstudio_exact_port_and_existing_local_token(self):
        with patch.dict("os.environ", {"APEX_LOCAL_MODEL_TOKEN": "fixture-local-key"}):
            report, opener, _ = self.run_probe({"data": [{"id": "model-fixture"}]},
                                               backend="lmstudio", port=1235, timeout=1)
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, "http://127.0.0.1:1235/v1/models")
        self.assertEqual(request.get_header("Authorization"), "Bearer fixture-local-key")
        self.assertEqual(opener.open.call_args.kwargs["timeout"], 1)
        self.assertEqual(report["status"], "READY")
        self.assertNotIn("fixture-local-key", json.dumps(report))

    def test_unreachable_and_http_error_are_distinct(self):
        report, _, _ = self.run_probe(error=URLError("private exception"))
        self.assertEqual(report["status"], "UNAVAILABLE")
        self.assertFalse(report["runtime_reachable"])
        self.assertNotIn("private exception", json.dumps(report))
        report, _, _ = self.run_probe(error=HTTPError("http://127.0.0.1:11434/api/tags",
                                                    401, "private response", {}, None))
        self.assertEqual(report["status"], "LISTING_HTTP_ERROR")
        self.assertTrue(report["runtime_reachable"])
        self.assertNotIn("private response", json.dumps(report))

    def test_model_absent_not_unreachable_or_prefix_match(self):
        report, _, _ = self.run_probe({"models": [{"name": "model-fixture:other"}]})
        self.assertEqual(report["status"], "MODEL_NOT_LISTED")
        self.assertTrue(report["runtime_reachable"])
        self.assertFalse(report["selected_model_listed"])

    def test_conflicting_or_remote_declared_identity_refused(self):
        for extra in ({"remote_host": "redacted"}, {"remote_model": "remote"},
                      {"model": "different"}):
            report, _, _ = self.run_probe({"models": [{"name": "model-fixture", **extra}]})
            self.assertEqual(report["status"], "MODEL_IDENTITY_UNCONFIRMED")

    def test_invalid_or_oversized_listing_not_model_absence(self):
        for payload in (b"not JSON", b"x"*(1024*1024+1), b'{"models":[],"models":[]}',
                        b'{"models":[],"unexpected":NaN}', {"models": {}},
                        {"models": [None]}, {"models": [{"id": "bad"}]},
                        {"models": [{"name": "model-fixture"}]*2}):
            with self.subTest(payload_type=type(payload)):
                report, _, _ = self.run_probe(payload)
                self.assertEqual(report["status"], "LISTING_INVALID")
                self.assertIsNone(report["selected_model_listed"])


class TargetCLITests(unittest.TestCase):
    def test_cli_invalid(self):
        with patch.object(sys, "argv", ["qualify_target_pc", "--build", "b", "--environment", "e",
                                         "--model", "m", "--timeout", "301"]), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(), 2)
        self.assertIn("error", json.loads(out.getvalue()))

    def test_cli_ready_or_not_ready(self):
        for ready, code in ((True, 0), (False, 1)):
            with self.subTest(ready=ready), \
                    patch.object(sys, "argv", ["qualify_target_pc", "--build", "b", "--environment", "e", "--model", "m"]), \
                    patch("scripts.qualify_target_pc.qualify_target", return_value={"ready_for_manual_review": ready}), \
                    redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(), code)
                self.assertIs(json.loads(out.getvalue())["ready_for_manual_review"], ready)
