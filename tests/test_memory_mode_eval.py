import json
import unittest
from dataclasses import replace

from apex.memory_mode_eval import RecallCase, compare_memory_modes
from apex.memory_recall_eval import RecallExpectation
from tests.test_memory_context import NOW, record
from tests.test_memory_vector_context import QUERY, batch

MODEL = "fixture-embedding"
REVISION = "a"*64


def case(name="case-a", *, mode="gain"):
    if mode == "gain":
        row = record("dimensions image")
        return RecallCase(RecallExpectation(name, frozenset({row.id}), frozenset()),
                          (row,), (), "camera", QUERY, NOW, batch([row]))
    if mode == "regression":
        row = record("résolution capteur")
        return RecallCase(RecallExpectation(name, frozenset({row.id}), frozenset()),
                          (row,), (), "camera", QUERY, NOW, batch([row], [(0., 1.)]))
    if mode == "abstain":
        row = record("dimensions image")
        return RecallCase(RecallExpectation(name, frozenset(), frozenset({row.id})),
                          (row,), (), "camera", QUERY, NOW, batch([row], [(0., 1.)]))
    raise ValueError("bad fixture")


def evaluate(cases, **kwargs):
    opts = {"embedding_model": MODEL, "embedding_revision_sha256": REVISION, **kwargs}
    return compare_memory_modes(tuple(cases), **opts)


class MemoryModeTests(unittest.TestCase):
    def test_paired_gain(self):
        result = evaluate([case()])
        self.assertEqual(result["paired"]["vector"]["counts"]["gain"], 1)
        self.assertEqual(result["paired"]["hybrid"]["counts"]["gain"], 1)
        self.assertEqual(result["modes"]["lexical"]["recall_all_expected"], 0)
        self.assertEqual(result["modes"]["vector"]["recall_all_expected"], 1)
        self.assertFalse(result["production_qualified"])

    def test_hybrid_reports_true_lexical_regression_when_embedding_misses(self):
        result = evaluate([case(mode="regression")])
        self.assertEqual(result["paired"]["vector"]["counts"]["regression"], 1)
        self.assertEqual(result["paired"]["hybrid"]["counts"]["regression"], 1)
        self.assertEqual(result["schema"], "apex.memory-mode-eval.v3")
        self.assertEqual(result["settings"]["lexical_protocol"], "stopword-filtered-v1")
        self.assertEqual(result["settings"]["hybrid_protocol"], "cosine-gated-rerank-v2")

    def test_unrelated_function_word_overlap_abstains_in_all_modes(self):
        query = "What is the battery voltage?"
        row = record("The camera image width is 640 pixels.")
        a = RecallCase(RecallExpectation("unrelated", frozenset(), frozenset({row.id})),
                       (row,), (), "camera", query, NOW, batch([row], [(0., 1.)], query=query))
        result = evaluate([a])
        # E145: function-word-only overlap no longer admits the record lexically.
        for mode in ("lexical", "vector", "hybrid"):
            self.assertEqual(result["modes"][mode]["counts"]["forbidden_retrieved"], 0)
        self.assertEqual(result["paired"]["hybrid"]["counts"]["unchanged_pass"], 1)

    def test_equal_totals_do_not_hide_regression(self):
        result = evaluate([case("gain"), case("loss", mode="regression")])
        summary = result["paired"]["vector"]
        self.assertEqual(summary["net_exact_case_delta"], 0)
        self.assertEqual(summary["counts"]["gain"], 1)
        self.assertEqual(summary["counts"]["regression"], 1)

    def test_missing_vectors_unknown(self):
        result = evaluate([replace(case(mode="regression"), embeddings=None)])
        self.assertEqual(result["diagnostics"][0]["vector_input"], "MISSING")
        self.assertEqual(result["modes"]["lexical"]["counts"]["exact_cases"], 1)
        self.assertEqual(result["modes"]["vector"]["counts"]["unknown_cases"], 1)
        self.assertIsNone(result["paired"]["vector"]["net_exact_case_delta"])

    def test_invalid_vector_unknown_not_false_negative(self):
        a = case()
        result = evaluate([replace(a, embeddings=replace(a.embeddings, query_sha256="b"*64))])
        self.assertEqual(result["diagnostics"][0]["vector_input"], "INVALID")
        self.assertEqual(result["modes"]["hybrid"]["counts"]["unknown_cases"], 1)

    def test_ambiguous_snapshot_unknown_all(self):
        a = case()
        a = replace(a, records=(replace(a.records[0], supersedes_id="missing"),))
        result = evaluate([a])
        self.assertEqual(result["diagnostics"][0]["vector_input"], "AMBIGUOUS_SNAPSHOT")
        self.assertTrue(all(v["counts"]["unknown_cases"] == 1 for v in result["modes"].values()))

    def test_abstention(self):
        result = evaluate([case(mode="abstain")])
        self.assertTrue(all(v["abstention_accuracy"] == 1 for v in result["modes"].values()))

    def test_forbidden_recall_measured(self):
        a = case()
        a = replace(a, expectation=RecallExpectation("only-forbidden", frozenset(), frozenset({a.records[0].id})))
        result = evaluate([a])
        self.assertEqual(result["modes"]["vector"]["counts"]["forbidden_retrieved"], 1)
        self.assertEqual(result["paired"]["vector"]["counts"]["regression"], 1)

    def test_model_mismatch_rejected(self):
        a = case()
        with self.assertRaises(ValueError):
            evaluate([replace(a, embeddings=replace(a.embeddings, model="other"))])

    def test_duplicate_case_rejected(self):
        with self.assertRaises(ValueError):
            evaluate([case(), case()])

    def test_invalid_parameters(self):
        for opts in ({"hybrid_weight": 1}, {"hybrid_weight": 0}, {"min_similarity": 0},
                     {"embedding_revision_sha256": "bad"}, {"embedding_model": ""}):
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                evaluate([case()], **opts)

    def test_budget_same_for_all_modes(self):
        result = evaluate([case()], char_budget=1)
        self.assertTrue(all(v["counts"]["retrieved"] == 0 for v in result["modes"].values()))

    def test_report_contains_no_memory_or_vector_payload(self):
        a = case()
        wire = json.dumps(evaluate([a]))
        self.assertNotIn(a.records[0].content, wire)
        self.assertNotIn(a.records[0].id, wire)
        self.assertNotIn(a.query, wire)
        self.assertNotIn("query_vector", wire)

    def test_permutation_determinism(self):
        a, b = case("B"), case("A", mode="regression")
        self.assertEqual(evaluate([a, b]), evaluate([b, a]))

    def test_case_count_bound(self):
        a = case()
        with self.assertRaises(ValueError):
            evaluate([a]*257)
