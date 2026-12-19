import unittest
from dataclasses import replace
from datetime import timedelta

from apex.memory.model import MemoryRelation, RelationType, VerificationStatus
from apex.memory_context import select_context
from apex.memory_vector_context import (
    EmbeddingBatch, RecordVector, prepare_embedding_inputs, select_vector_context, text_digest,
)
from tests.test_memory_context import NOW, record

QUERY = "résolution capteur"


def batch(rows, values=None, query=QUERY):
    values = values or [(1.0, 0.0)] * len(rows)
    return EmbeddingBatch("fixture-embedding", "a"*64, text_digest(query), (1.0, 0.0),
                          tuple(RecordVector(row.id, text_digest(row.content), vector)
                                for row, vector in zip(rows, values, strict=True)))


def select(rows, embeddings, relations=(), **kwargs):
    args = {"domain": "camera", "query": QUERY, "now": NOW, **kwargs}
    return select_vector_context(tuple(rows), tuple(relations), embeddings=embeddings, **args)


class MemoryVectorTests(unittest.TestCase):
    def test_semantic_candidate_without_lexical_overlap(self):
        row = record("dimensions image")
        self.assertEqual(select_context((row,), (), domain="camera", query=QUERY, now=NOW).status, "ABSTAIN")
        self.assertEqual(select([row], batch([row])).items[0].record_id, row.id)

    def test_vector_threshold_and_negative_cosine(self):
        a, b = record(), record("capteur")
        self.assertEqual(select([a, b], batch([a, b], [(0., 1.), (-1., 0.)])).status, "ABSTAIN")

    def test_hybrid_lexical_contribution(self):
        a, b = record("résolution capteur"), record("dimensions image")
        embeddings = batch([a, b], [(3., 4.), (1., 0.)])
        self.assertEqual(select([a, b], embeddings, max_items=1).items[0].record_id, b.id)
        self.assertEqual(select([a, b], embeddings, vector_weight=.2, max_items=1).items[0].record_id, a.id)

    def test_function_word_overlap_cannot_admit_below_threshold_record(self):
        examples = (
            ("What is the battery voltage?", "The camera image width is 640 pixels."),
            ("Quelle est la tension de la batterie ?", "La taille de l'image est 640 pixels."),
        )
        for query, text in examples:
            row = record(text)
            # E145: lexical relevance ignores function words, so it abstains too.
            self.assertEqual(select_context((row,), (), domain="camera", query=query, now=NOW).status,
                             "ABSTAIN")
            for vector in ((0., 1.), (-1., 0.), (1., 4.)):
                for weight in (.1, .6, .9, 1.):
                    with self.subTest(query=query, vector=vector, weight=weight):
                        result = select([row], batch([row], [vector], query=query),
                                        query=query, vector_weight=weight)
                        self.assertEqual(result.status, "ABSTAIN")

    def test_both_modes_apply_caller_threshold_before_rank(self):
        row = record("résolution capteur")
        vectors = batch([row], [(3., 4.)])
        for weight in (1., .6):
            self.assertEqual(select([row], vectors, vector_weight=weight,
                                    min_similarity=.59).status, "CANDIDATES")
            self.assertEqual(select([row], vectors, vector_weight=weight,
                                    min_similarity=.61).status, "ABSTAIN")

    def test_verified_only_and_domain(self):
        a = record()
        b = record(domain="other")
        c = record(verification_status=VerificationStatus.UNCERTAIN)
        d = record(evidence_for=())
        e = record(evidence_against=("counter",))
        result = select([a, b, c, d, e], batch([a]))
        self.assertEqual([item.record_id for item in result.items], [a.id])

    def test_reject_ineligible_embedding(self):
        a, b = record(), record(domain="other")
        with self.assertRaises(ValueError):
            select([a, b], batch([b]))

    def test_revision_and_expiry_no_fallback(self):
        old = record()
        current = record(supersedes_id=old.id, expires_at=NOW - timedelta(seconds=1))
        self.assertEqual(select([old, current], batch([])).status, "ABSTAIN")
        with self.assertRaises(ValueError):
            select([old, current], batch([old]))

    def test_contradiction_propagates_to_revision(self):
        a, b = record(), record()
        c = record(supersedes_id=a.id)
        rel = MemoryRelation.new(source_id=a.id, target_id=b.id, relation=RelationType.CONTRADICTS,
                                 provenance="fixture", created_by="core")
        self.assertEqual(select([a, b, c], batch([]), [rel]).status, "ABSTAIN")

    def test_ambiguous_snapshot_fails_closed(self):
        row = record(supersedes_id="missing")
        result = select([row], batch([]))
        self.assertEqual(result.status, "AMBIGUOUS_SNAPSHOT")
        self.assertFalse(result.items)

    def test_exact_record_digest(self):
        row = record()
        stale = batch([row])
        with self.assertRaises(ValueError):
            select([replace(row, content="new")], stale)

    def test_exact_query_digest(self):
        row = record()
        with self.assertRaises(ValueError):
            select([row], batch([row]), query="new query")

    def test_missing_and_duplicate_rejected(self):
        a, b = record(), record()
        with self.assertRaises(ValueError):
            select([a, b], batch([a]))
        with self.assertRaises(ValueError):
            select([a, b], batch([a, a]))

    def test_bad_vectors_rejected(self):
        row = record()
        for vector in ((0., 0.), (float("nan"), 1.), (float("inf"), 1.),
                       (True, 1.), (1.,), (1e7, 0.), [1., 0.]):
            with self.subTest(vector=vector), self.assertRaises(ValueError):
                select([row], batch([row], [vector]))

    def test_invalid_embedding_identity(self):
        row = record()
        for embeddings in (replace(batch([row]), model=""), replace(batch([row]), model_revision_sha256="bad")):
            with self.assertRaises(ValueError):
                select([row], embeddings)

    def test_invalid_score_settings(self):
        row = record()
        for opts in ({"vector_weight": 0}, {"vector_weight": True}, {"min_similarity": float("nan")},
                     {"min_similarity": 0}, {"min_similarity": 1.1}):
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                select([row], batch([row]), **opts)

    def test_budget_counts_provenance(self):
        row = record()
        self.assertEqual(select([row], batch([row]), char_budget=len(row.content)).status, "ABSTAIN")

    def test_ties_deterministic(self):
        a, b = record(), record()
        self.assertEqual(select([a, b], batch([a, b])), select([b, a], batch([b, a])))

    def test_cosine_scale_invariant(self):
        row = record()
        self.assertEqual(select([row], batch([row], [(1., 0.)])),
                         select([row], batch([row], [(100., 0.)])))

    def test_no_mutating_snapshot(self):
        row = record()
        old = replace(row)
        select([row], batch([row]))
        self.assertEqual(row, old)


class PrepareEmbeddingInputsTests(unittest.TestCase):
    def prepare(self, records, relations=(), **kwargs):
        opts = dict(domain="camera", query=QUERY, now=NOW)
        opts.update(kwargs)
        return prepare_embedding_inputs(tuple(records), tuple(relations), **opts)

    def test_exact_complete_deterministic_inputs(self):
        a, b = record("frame dimensions"), record("sensor voltage")
        result = self.prepare([a, b])
        self.assertEqual(result.status, "READY")
        self.assertEqual(result, self.prepare([b, a]))
        self.assertEqual(result.query_sha256, text_digest(QUERY))
        self.assertEqual({i.record_id: (i.text, i.content_sha256) for i in result.records},
                         {r.id: (r.content, text_digest(r.content)) for r in (a, b)})
        self.assertNotIn(a.content, repr(result))

    def test_eligibility_shared_with_vector_ranker(self):
        a = record()
        invalid = record(verification_status=VerificationStatus.UNCERTAIN)
        wrong_domain = record(domain="other")
        result = self.prepare([a, invalid, wrong_domain])
        self.assertEqual([x.record_id for x in result.records], [a.id])
        self.assertEqual(self.prepare([invalid]).status, "ABSTAIN")

    def test_ambiguous_snapshot_has_no_text(self):
        result = self.prepare([record(supersedes_id="missing")])
        self.assertEqual(result.status, "AMBIGUOUS_SNAPSHOT")
        self.assertEqual(result.records, ())

    def test_budget_exact_boundary_and_no_partial_batch(self):
        a, b = record(), record()
        cost = len(QUERY) + 64 + sum(len(r.id) + 64 + len(r.content) for r in (a, b))
        self.assertEqual(self.prepare([a, b], char_budget=cost).used_chars, cost)
        for opts in ({"char_budget": cost - 1}, {"max_items": 1}):
            with self.subTest(opts=opts):
                result = self.prepare([a, b], **opts)
                self.assertEqual(result.status, "BUDGET_EXCEEDED")
                self.assertEqual(result.records, ())
                self.assertEqual(result.used_chars, 0)
