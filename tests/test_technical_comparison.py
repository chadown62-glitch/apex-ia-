import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from apex.technical_acceptance import CASES, TechnicalCompletion, evaluate_technical_model
from apex.technical_comparison import compare_technical_reports


def report(model="fixture", failures=(), interrupted=False):
    answers = {case.prompt: case.expected_json for case in CASES}
    wrong = {CASES[i].prompt for i in failures}
    def generate(prompt):
        if interrupted:
            raise RuntimeError("fixture")
        return model, "null" if prompt in wrong else answers[prompt]
    data = evaluate_technical_model(model, generate)
    data["backend"] = "ollama"
    data["settings"] = {"context": 2048, "timeout": 120, "max_tokens": 256, "temperature": 0.0}
    return data


class TechnicalComparisonTests(unittest.TestCase):
    def test_equal_perfect(self):
        result = compare_technical_reports(report(), report("candidate"))
        self.assertEqual(result["counts"]["unchanged_pass"], 16)
        self.assertTrue(result["complete_comparison"])
        self.assertTrue(result["no_observed_case_regression"])
        self.assertEqual(result["net_pass_delta"], 0)
        self.assertFalse(result["production_qualified"])

    def test_gain_and_regression_not_hidden_by_equal_total(self):
        result = compare_technical_reports(report(failures=(0,)), report(failures=(4,)))
        self.assertEqual(result["counts"]["gain"], 1)
        self.assertEqual(result["counts"]["regression"], 1)
        self.assertEqual(result["net_pass_delta"], 0)
        self.assertEqual(result["domains"]["math"]["gain"], 1)
        self.assertEqual(result["domains"]["logic"]["regression"], 1)
        self.assertFalse(result["no_observed_case_regression"])

    def test_unknown_not_failure_or_pass(self):
        result = compare_technical_reports(report(), report(interrupted=True))
        self.assertEqual(result["counts"]["incomparable"], 16)
        self.assertIsNone(result["net_pass_delta"])
        self.assertFalse(result["complete_comparison"])
        self.assertFalse(result["no_observed_case_regression"])

    def test_unchanged_failure_remains_failure(self):
        result = compare_technical_reports(report(failures=(0,)), report(failures=(0,)))
        self.assertEqual(result["counts"]["unchanged_fail"], 1)
        self.assertFalse(result["production_qualified"])

    def test_settings_mismatch(self):
        a, b = report(), report()
        b["settings"]["context"] = 4096
        with self.assertRaises(ValueError):
            compare_technical_reports(a, b)

    def test_backend_mismatch(self):
        a, b = report(), report()
        b["backend"] = "lmstudio"
        with self.assertRaises(ValueError):
            compare_technical_reports(a, b)

    def test_bad_suite(self):
        a, b = report(), report()
        b["suite_sha256"] = "0"*64
        with self.assertRaises(ValueError):
            compare_technical_reports(a, b)

    def test_missing_case(self):
        a, b = report(), report()
        b["cases"].pop()
        with self.assertRaises(ValueError):
            compare_technical_reports(a, b)

    def test_reordered_cases(self):
        a, b = report(), report()
        b["cases"].reverse()
        with self.assertRaises(ValueError):
            compare_technical_reports(a, b)

    def test_inconsistent_totals(self):
        a, b = report(), report()
        b["passed"] = 1
        with self.assertRaises(ValueError):
            compare_technical_reports(a, b)

    def test_inconsistent_domain(self):
        a, b = report(), report()
        b["domains"]["math"]["pass"] = True
        with self.assertRaises(ValueError):
            compare_technical_reports(a, b)

    def test_interruption_consistency(self):
        a, b = report(), report(interrupted=True)
        b["cases"][1].update(status="PASS", elapsed_s=0.1)
        with self.assertRaises(ValueError):
            compare_technical_reports(a, b)

    def test_nonfinite_latency_rejected(self):
        a, b = report(), report()
        b["cases"][0]["elapsed_s"] = float("nan")
        with self.assertRaises(ValueError):
            compare_technical_reports(a, b)

    def test_no_mutating_inputs(self):
        a, b = report(), report(failures=(0,))
        original = copy.deepcopy((a, b))
        compare_technical_reports(a, b)
        self.assertEqual((a, b), original)

    def test_token_limit_observed_regression_with_matching_budget(self):
        a = report()
        a["settings"]["max_tokens"] = 1024
        limited = {CASES[i].prompt for i in (0, 1, 4)}
        b = evaluate_technical_model("fixture", lambda prompt:
            TechnicalCompletion("fixture", next(c.expected_json for c in CASES if c.prompt == prompt),
                                "length" if prompt in limited else "stop"))
        b.update(backend=a["backend"], settings=a["settings"])
        result = compare_technical_reports(a, b)
        self.assertEqual(result["counts"]["incomparable"], 0)
        self.assertEqual(result["counts"]["regression"], 3)
        self.assertEqual(result["counts"]["unchanged_pass"], 13)
        self.assertEqual(result["domains"]["math"]["regression"], 2)
        self.assertEqual(result["domains"]["logic"]["regression"], 1)
        self.assertEqual(result["net_pass_delta"], -3)
        self.assertTrue(result["complete_comparison"])
        self.assertFalse(result["no_observed_case_regression"])
        self.assertEqual(result["transitions"][0]["candidate"], "TOKEN_LIMIT")
        reverse = compare_technical_reports(b, a)
        self.assertEqual(reverse["counts"]["gain"], 3)
        self.assertEqual(reverse["net_pass_delta"], 3)
        self.assertEqual(compare_technical_reports(b, b)["counts"]["unchanged_fail"], 3)
        self.assertEqual(result["schema"], "apex.technical-comparison.v3")

    def test_token_limit_regression_remains_visible_with_later_unknowns(self):
        a = report()
        def generate(prompt):
            if prompt == CASES[0].prompt:
                return TechnicalCompletion("fixture", "partial", "length")
            raise RuntimeError("fixture error")
        b = evaluate_technical_model("fixture", generate)
        b.update(backend=a["backend"], settings=a["settings"])
        result = compare_technical_reports(a, b)
        self.assertEqual(result["counts"]["regression"], 1)
        self.assertEqual(result["counts"]["incomparable"], 15)
        self.assertFalse(result["complete_comparison"])
        self.assertFalse(result["no_observed_case_regression"])
        self.assertIsNone(result["net_pass_delta"])

    def test_format_failure_remains_strict_failure(self):
        a = report(failures=(0,))
        b = evaluate_technical_model("fixture", lambda prompt:
            ("fixture", "```json\n391\n```" if prompt == CASES[0].prompt
             else next(c.expected_json for c in CASES if c.prompt == prompt)))
        b.update(backend=a["backend"], settings=a["settings"])
        self.assertEqual(compare_technical_reports(a, b)["counts"]["unchanged_fail"], 1)
        self.assertEqual(compare_technical_reports(report(), b)["counts"]["regression"], 1)

    def test_matching_variable_budget_required(self):
        a, b = report(), report()
        a["settings"]["max_tokens"] = b["settings"]["max_tokens"] = 1024
        self.assertTrue(compare_technical_reports(a, b)["complete_comparison"])
        b["settings"]["max_tokens"] = 512
        with self.assertRaises(ValueError):
            compare_technical_reports(a, b)
        a["settings"]["max_tokens"] = b["settings"]["max_tokens"] = 2049
        with self.assertRaises(ValueError):
            compare_technical_reports(a, b)

    def test_legacy_reports_compatible_only_with_same_protocol(self):
        a = report()
        legacy = copy.deepcopy(a)
        legacy["schema"] = "apex.technical-acceptance.v1"
        for counts in legacy["domains"].values():
            for key in ("fail_format", "token_limit", "incomplete"):
                del counts[key]
        self.assertEqual(compare_technical_reports(legacy, legacy)["schema"], "apex.technical-comparison.v1")
        with self.assertRaises(ValueError):
            compare_technical_reports(legacy, a)


class TechnicalComparisonCLITests(unittest.TestCase):
    def run_cli(self, a, b):
        with tempfile.TemporaryDirectory() as directory:
            p, q = Path(directory)/"a.json", Path(directory)/"b.json"
            p.write_text(json.dumps(a), encoding="utf-8")
            q.write_text(json.dumps(b), encoding="utf-8")
            return subprocess.run([sys.executable, "-m", "scripts.compare_technical_acceptance",
                                   str(p), str(q)], capture_output=True, encoding="utf-8", timeout=10)

    def test_valid_even_if_regression(self):
        result = self.run_cli(report(), report(failures=(0,)))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["counts"]["regression"], 1)

    def test_invalid(self):
        result = self.run_cli(report(), {})
        self.assertEqual(result.returncode, 2)
