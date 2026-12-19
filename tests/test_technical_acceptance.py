import io
import json
import sys
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch, Mock

from apex.technical_acceptance import CASES, TechnicalCompletion, evaluate_technical_model, suite_fingerprint, _matches
from scripts.qualify_technical_model import main

ANSWERS = {case.prompt: case.expected_json for case in CASES}


class TechnicalAcceptanceTests(unittest.TestCase):
    def test_suite_size_and_unique_domains(self):
        self.assertEqual(len(CASES), 16)
        self.assertEqual(len({case.id for case in CASES}), 16)
        self.assertEqual(len({case.domain for case in CASES}), 4)
        self.assertEqual(len(suite_fingerprint()), 64)

    def test_perfect_fixture_not_production(self):
        report = evaluate_technical_model("fixture", lambda prompt: ("fixture", ANSWERS[prompt]))
        self.assertEqual(report["passed"], 16)
        self.assertTrue(report["all_passed"])
        self.assertFalse(report["production_qualified"])
        self.assertEqual([domain["pass"] for domain in report["domains"].values()], [4]*4)
        self.assertEqual(report["suite_sha256"], suite_fingerprint())

    def test_wrong_answer_does_not_interrupt(self):
        report = evaluate_technical_model("fixture", lambda prompt: ("fixture", "null"))
        self.assertEqual(len(report["cases"]), 16)
        self.assertEqual(report["passed"], 0)
        self.assertTrue(all(row["status"] == "FAIL" for row in report["cases"]))

    def test_model_mismatch_stops(self):
        calls = []
        def generate(prompt):
            calls.append(prompt)
            return "other", ANSWERS[prompt]
        report = evaluate_technical_model("fixture", generate)
        self.assertEqual(len(calls), 1)
        self.assertEqual(report["cases"][0]["status"], "MODEL_MISMATCH")
        self.assertTrue(all(row["status"] == "NOT_RUN" and row["elapsed_s"] is None
                            for row in report["cases"][1:]))

    def test_provider_error_redacted(self):
        def generate(_):
            raise RuntimeError("sensitive provider diagnostic")
        report = evaluate_technical_model("fixture", generate)
        self.assertEqual(report["cases"][0]["status"], "ERROR")
        self.assertNotIn("sensitive", json.dumps(report))
        self.assertEqual(report["domains"]["math"]["not_run"], 3)

    def test_exact_json_type(self):
        self.assertFalse(_matches(CASES[0], "391.0"))
        self.assertFalse(_matches(CASES[4], "1"))
        self.assertTrue(_matches(CASES[4], "true"))

    def test_duplicate_keys(self):
        case = CASES[-4]
        self.assertFalse(_matches(case, '{"id":"AX-17","count":83,"count":83}'))
        self.assertTrue(_matches(case, '{"count":83, "id":"AX-17"}'))

    def test_nonfinite_and_non_json(self):
        for value in ("NaN", "Infinity", "391 text", "```json\n391\n```", " "*16001):
            self.assertFalse(_matches(CASES[0], value))

    def test_invalid_identity(self):
        for value in ("", " ", "bad\nname", "a"*161, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                evaluate_technical_model(value, lambda prompt: ("fixture", ANSWERS[prompt]))

    def test_report_does_not_include_prompts_or_responses(self):
        text = json.dumps(evaluate_technical_model("fixture", lambda _: ("fixture", "sensitive-output")))
        self.assertNotIn("sensitive-output", text)
        self.assertNotIn(CASES[0].prompt, text)

    def test_format_diagnostic_never_awards_strict_pass(self):
        for wrapped in ("\n```json\n391\n```\n", "<think>private trace</think>\n391"):
            result = evaluate_technical_model("fixture", lambda prompt:
                ("fixture", wrapped if prompt == CASES[0].prompt else ANSWERS[prompt]))
            self.assertEqual(result["cases"][0]["status"], "FAIL_FORMAT")
            self.assertEqual(result["passed"], 15)
            self.assertFalse(result["all_passed"])
            self.assertNotIn("private trace", json.dumps(result))

    def test_format_diagnostic_rejects_wrong_values_or_arbitrary_extraction(self):
        for response in ("```json\n391.0\n```", "explanation 391",
                         "<think>x</think><think>y</think>391", "```json\n391\n``` trailing"):
            result = evaluate_technical_model("fixture", lambda prompt:
                ("fixture", response if prompt == CASES[0].prompt else ANSWERS[prompt]))
            self.assertEqual(result["cases"][0]["status"], "FAIL")

    def test_token_limit_continues_fixed_cases_without_awarding_pass(self):
        result = evaluate_technical_model("fixture", lambda prompt:
            TechnicalCompletion("fixture", ANSWERS[prompt],
                                "length" if prompt == CASES[0].prompt else "stop"))
        self.assertEqual(result["cases"][0]["status"], "TOKEN_LIMIT")
        self.assertEqual(result["passed"], 15)
        self.assertEqual(result["domains"]["math"]["token_limit"], 1)
        self.assertEqual(result["schema"], "apex.technical-acceptance.v2")

    def test_other_incomplete_reason_interrupts_and_is_redacted(self):
        result = evaluate_technical_model("fixture", lambda prompt:
            TechnicalCompletion("fixture", ANSWERS[prompt], "private unexpected reason"))
        self.assertEqual(result["cases"][0]["status"], "INCOMPLETE")
        self.assertTrue(all(x["status"] == "NOT_RUN" for x in result["cases"][1:]))
        self.assertNotIn("private unexpected reason", json.dumps(result))


class TechnicalCLITests(unittest.TestCase):
    def run_cli(self, backend="ollama", finish_reason="stop", model_used="fixture", extra=()):
        from apex.models.model import GenerationResult
        from apex.obs.status import Measurement
        provider = Mock()
        provider.generate.side_effect = lambda req: GenerationResult(
            text=ANSWERS[req.prompt], model_used=model_used,
            tokens_prompt=Measurement.unknown(), tokens_completion=Measurement.unknown(),
            finish_reason=finish_reason, elapsed_s=0.1)
        args = ["qualify_technical_model", "--model", "fixture", "--backend", backend,
                "--port", "1235", "--timeout", "30", *extra]
        with patch.object(sys, "argv", args), \
                patch("apex.models.provider.get_default_provider", return_value=provider) as factory, \
                redirect_stdout(io.StringIO()) as out:
            code = main()
        self.assertEqual(factory.call_args.kwargs, {"local_qualification": True})
        return code, json.loads(out.getvalue()), provider, factory.call_args.args[0]

    def test_cli_ollama_loopback(self):
        code, report, provider, endpoint = self.run_cli()
        self.assertEqual(code, 0)
        self.assertEqual(report["passed"], 16)
        self.assertEqual(endpoint.url, "http://127.0.0.1:11434")
        self.assertEqual(provider.generate.call_count, 16)
        req = provider.generate.call_args.args[0]
        self.assertEqual(req.max_tokens, 256)
        self.assertEqual(req.timeout_s, 30)
        self.assertEqual(req.temperature, 0.0)

    def test_cli_lmstudio_loopback(self):
        code, report, _, endpoint = self.run_cli("lmstudio")
        self.assertEqual(code, 0)
        self.assertEqual(endpoint.url, "http://127.0.0.1:1235/v1")
        self.assertEqual(report["backend"], "lmstudio")

    def test_cli_token_limit_distinct_and_continues(self):
        code, report, provider, _ = self.run_cli(finish_reason="length")
        self.assertEqual(code, 1)
        self.assertEqual(provider.generate.call_count, 16)
        self.assertTrue(all(row["status"] == "TOKEN_LIMIT" for row in report["cases"]))

    def test_cli_explicit_recorded_budget(self):
        code, report, provider, _ = self.run_cli(extra=("--context", "4096", "--max-tokens", "2048"))
        self.assertEqual(code, 0)
        self.assertEqual(report["settings"]["max_tokens"], 2048)
        self.assertTrue(all(call.args[0].max_tokens == 2048 for call in provider.generate.call_args_list))

    def test_cli_budget_cannot_exceed_context(self):
        with patch.object(sys, "argv", ["qualify_technical_model", "--model", "fixture",
                                         "--context", "512", "--max-tokens", "513"]), redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as exc:
                main()
            self.assertEqual(exc.exception.code, 2)

    def test_cli_mismatch(self):
        code, report, provider, _ = self.run_cli(model_used="different")
        self.assertEqual(code, 1)
        self.assertEqual(provider.generate.call_count, 1)
        self.assertEqual(report["cases"][0]["status"], "MODEL_MISMATCH")

    def test_cli_invalid_timeout_rejected(self):
        with patch.object(sys, "argv", ["qualify_technical_model", "--model", "fixture",
                                         "--timeout", "301"]), redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as exc:
                main()
            self.assertEqual(exc.exception.code, 2)
