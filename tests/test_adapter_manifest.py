import unittest
from dataclasses import replace

from apex.adapter_manifest import AdapterCandidate, AdapterPlan, Method


def plan():
    return AdapterPlan("small-fixture", "a" * 64, "fixture", Method.LORA,
                       "b" * 64, "c" * 64, "d" * 64, 8, 16, 512, 10)


class TestAdapterManifest(unittest.TestCase):
    def test_digest_stable(self):
        self.assertEqual(plan().fingerprint, plan().fingerprint)

    def test_digest_changes(self):
        self.assertNotEqual(plan().fingerprint, replace(plan(), method=Method.QLORA).fingerprint)

    def test_duplicate_partitions_refused(self):
        with self.assertRaises(ValueError):
            replace(plan(), test_sha=plan().train_sha)

    def test_invalid_budget(self):
        for v in (0, True, 100001):
            with self.subTest(v=v), self.assertRaises(ValueError):
                replace(plan(), max_steps=v)

    def test_separate_candidate(self):
        p = plan()
        c = AdapterCandidate(p.fingerprint, "e" * 64, p.base_revision_sha)
        self.assertTrue(c.matches(p))
        self.assertFalse(c.matches(replace(p, base_revision_sha="f" * 64)))

    def test_base_cannot_be_adapter(self):
        p = plan()
        with self.assertRaises(ValueError):
            AdapterCandidate(p.fingerprint, p.base_revision_sha, p.base_revision_sha)

    def test_wrong_plan(self):
        p = plan()
        c = AdapterCandidate(p.fingerprint, "e" * 64, p.base_revision_sha)
        self.assertFalse(c.matches(replace(p, rank=16)))

    def test_invalid_digest(self):
        with self.assertRaises(ValueError):
            replace(plan(), train_sha="not sha")


if __name__ == "__main__":
    unittest.main()
