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

    def test_token_limit_is_regression_and_other_cases_measured(self):
        a = report()
        b = evaluate_technical_model("fixture", lambda prompt:
            TechnicalCompletion("fixture", next(c.expected_json for c in CASES if c.prompt == prompt),
                                "length" if prompt == CASES[0].prompt else "stop"))
        b.update(backend=a["backend"], settings=a["settings"])
        result = compare_technical_reports(a, b)
        # E144: observed non-pass at the identical recorded budget (was incomparable in E142).
        self.assertEqual(result["counts"]["regression"], 1)
        self.assertEqual(result["counts"]["incomparable"], 0)
        self.assertEqual(result["counts"]["unchanged_pass"], 15)
        self.assertEqual(result["net_pass_delta"], -1)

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


class TokenLimitComparisonTests(unittest.TestCase):
    """E144: TOKEN_LIMIT at an identical recorded budget is an observed non-pass."""

    @staticmethod
    def run_with(statuses):
        answers = {case.prompt: case.expected_json for case in CASES}
        by_prompt = {CASES[i].prompt: status for i, status in statuses.items()}

        def generate(prompt):
            status = by_prompt.get(prompt, "PASS")
            if status == "TOKEN_LIMIT":
                return TechnicalCompletion("fixture", "<think>unfinished", "length")
            if status == "FAIL":
                return TechnicalCompletion("fixture", "null", "stop")
            if status == "ERROR":
                raise RuntimeError("fixture")
            return TechnicalCompletion("fixture", answers[prompt], "stop")
        data = evaluate_technical_model("fixture", generate)
        data["backend"] = "ollama"
        data["settings"] = {"context": 4096, "timeout": 120, "max_tokens": 1024, "temperature": 0.0}
        return data

    def test_pass_to_token_limit_is_regression(self):
        limited = self.run_with({0: "TOKEN_LIMIT", 1: "TOKEN_LIMIT", 2: "TOKEN_LIMIT"})
        result = compare_technical_reports(self.run_with({}), limited)
        self.assertEqual(result["counts"]["regression"], 3)
        self.assertEqual(result["counts"]["incomparable"], 0)
        self.assertTrue(result["complete_comparison"])
        self.assertEqual(result["net_pass_delta"], -3)
        self.assertFalse(result["no_observed_case_regression"])
        self.assertEqual(sum(row["regression"] for row in result["domains"].values()), 3)
        self.assertEqual([row["candidate"] for row in result["transitions"][:3]], ["TOKEN_LIMIT"] * 3)
        self.assertEqual(result["schema"], "apex.technical-comparison.v3")

    def test_token_limit_to_pass_is_gain(self):
        result = compare_technical_reports(self.run_with({4: "TOKEN_LIMIT"}), self.run_with({}))
        self.assertEqual(result["counts"]["gain"], 1)
        self.assertEqual(result["transitions"][4]["reference"], "TOKEN_LIMIT")

    def test_token_limit_and_fail_are_unchanged_failures(self):
        result = compare_technical_reports(self.run_with({0: "TOKEN_LIMIT", 1: "FAIL"}),
                                           self.run_with({0: "FAIL", 1: "TOKEN_LIMIT"}))
        self.assertEqual(result["counts"]["unchanged_fail"], 2)
        self.assertEqual(result["counts"]["regression"], 0)

    def test_error_remains_incomparable(self):
        result = compare_technical_reports(self.run_with({}), self.run_with({5: "ERROR"}))
        self.assertEqual(result["counts"]["incomparable"], len(CASES) - 5)
        self.assertIsNone(result["net_pass_delta"])
        self.assertFalse(result["complete_comparison"])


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
