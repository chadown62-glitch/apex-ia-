"""Tests of offline split handling, summaries, and recorded outcome consistency."""
import gzip
import json
import unittest
from pathlib import Path

import numpy as np

from apex.research.transfer_audit import PairedScore, summarize_transfer
from transfer_stress import paired_stats, split_check


def read_result(filename):
    path = Path(__file__).with_name(filename)
    if path.exists():
        return json.loads(path.read_text())
    return json.loads(gzip.decompress(path.with_suffix(".json.gz").read_bytes()))


class TestStressProtocol(unittest.TestCase):
    def test_overlap_rejected(self):
        with self.assertRaises(ValueError):
            split_check([1, 2], [2, 3])
        split_check([1, 2], [3, 4], [5])

    def test_paired_statistics(self):
        result = paired_stats(np.array([0] * 5), np.array([1] * 5), np.array([1] * 5))
        self.assertEqual(result, (5, 0, .03125, 1.0))

    def test_all_cases_recorded_once(self):
        result = read_result("transfer_stress_results.json")
        rows = result["rows"]
        ids = {(r["series"], r["dataset"], r["seed"], r["task"], r["budget"]) for r in rows}
        self.assertEqual(len(rows), len(ids))
        self.assertEqual(len(ids), 144)

    def test_recorded_decisions_and_scores_match(self):
        result = read_result("transfer_stress_results.json")
        rows = result["rows"]
        for r in rows:
            expected = (r["confirm_wins"] >= 5 and r["confirm_p"] <= .01
                        and r["confirm_delta"] >= .04 and 5 * r["confirm_losses"] <= r["confirm_wins"])
            self.assertEqual(r["split_accepted"], expected)
            self.assertEqual(r["split_confirm"], r[r["split_choice"]] if expected else r["baseline"])
        for method in ("direct", "blend", "strict_direct", "strict_blend", "split_confirm"):
            summary = summarize_transfer([
                PairedScore(str(i), row["baseline"], row[method]) for i, row in enumerate(rows)
            ])
            observed = result["aggregate"][method]
            self.assertEqual(summary.cases, observed["cases"])
            self.assertEqual(summary.regressed, observed["regressed"])
            self.assertEqual(summary.improved, observed["improved"])
            self.assertAlmostEqual(summary.mean_delta, observed["mean_delta"])

    def test_control_coverage_matches_positive_cases(self):
        positive = read_result("transfer_stress_results.json")
        control = read_result("transfer_negative_control_results.json")
        key = lambda r: (r["series"], r["dataset"], r["seed"], r["task"], r["budget"])
        self.assertEqual({key(r) for r in positive["rows"]}, {key(r) for r in control["rows"]})
        # Baselines are identical: only the source training labels are changed.
        self.assertEqual({key(r): r["baseline"] for r in positive["rows"]},
                         {key(r): r["baseline"] for r in control["rows"]})

    def test_recorded_source_quality_and_confirmed_choice(self):
        r = read_result("transfer_source_check_results.json")
        for series in ("positive", "permuted_source"):
            rows = r[series]["rows"]
            self.assertEqual(len(rows), 144)
            for x in rows:
                classes = 10 if x["dataset"] == "digits" else 3
                self.assertEqual(x["source_quality_passed"],
                                 x["source_balanced_accuracy"] >= 1 / classes + .15)
                accepted = x["source_quality_passed"] and x["split_accepted"]
                self.assertEqual(x["source_checked_accepted"], accepted)
                self.assertEqual(x["source_checked"], x["split_confirm"] if accepted else x["baseline"])
