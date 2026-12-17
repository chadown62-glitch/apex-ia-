"""Tests for class and example-level regression accounting."""
import gzip
import json
import unittest
from pathlib import Path

import numpy as np

from class_recall_audit import class_deltas, metrics, summarize


def read_result(filename):
    path = Path(__file__).with_name(filename)
    if path.exists():
        return json.loads(path.read_text())
    return json.loads(gzip.decompress(path.with_suffix(".json.gz").read_bytes()))


class TestRecallAudit(unittest.TestCase):
    def test_equal_aggregate_hides_class_loss(self):
        y = np.array([0, 0, 1, 1])
        base = np.array([0, 0, 0, 1])
        cand = np.array([0, 1, 1, 1])
        r = metrics(base, cand, y)
        self.assertEqual(r["accuracy_delta"], 0)
        self.assertEqual(r["balanced_accuracy_delta"], 0)
        self.assertEqual((r["class0_recall_delta"], r["class1_recall_delta"]), (-.5, .5))
        self.assertEqual((r["examples_improved"], r["examples_regressed"]), (1, 1))

    def test_global_gain_can_hide_individual_loss(self):
        y = np.array([0, 0, 0, 1, 1, 1])
        base = np.array([0, 0, 1, 0, 0, 1])
        cand = np.array([1, 0, 0, 1, 1, 1])
        r = metrics(base, cand, y)
        self.assertGreater(r["accuracy_delta"], 0)
        self.assertEqual(r["examples_regressed"], 1)

    def test_reject_empty_and_single_class(self):
        for y in ([], [0, 0]):
            with self.subTest(y=y), self.assertRaises(ValueError):
                class_deltas(y, y, y)

    def test_reject_misalignment(self):
        with self.assertRaises(ValueError):
            class_deltas([0, 1], [1], [0, 1])

    def test_saved_totals_and_decisions(self):
        for name, arms in (
            ("class_recall_audit_results.json", ("direct", "source", "class")),
            ("selective_recall_audit_results.json", ("direct", "source", "class", "selective")),
        ):
            result = read_result(name)
            self.assertEqual(len(result["rows"]), 288)
            keys = {(r["condition"], r["series"], r["dataset"], r["seed"], r["task"], r["budget"])
                    for r in result["rows"]}
            self.assertEqual(len(keys), 288)
            for condition in ("compatible", "permuted"):
                rows = [r for r in result["rows"] if r["condition"] == condition]
                for arm in arms:
                    self.assertEqual(summarize(rows, arm), result["report"][condition][arm])
                    for r in rows:
                        if not r[f"{arm}_selected"]:
                            self.assertEqual(r[arm]["examples_regressed"], 0)
                            self.assertEqual(r[arm]["examples_improved"], 0)
