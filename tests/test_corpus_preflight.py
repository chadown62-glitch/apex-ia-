import unittest
from dataclasses import replace

from apex.adapter_manifest import AdapterPlan, Method
from apex.corpus_preflight import verify_corpus
from apex.corpus_quality import Example, CorpusSplit, split_corpus


def setup():
    examples = tuple(Example(f"question {i}", f"answer {i}", f"group-{i//2}",
                             "fixture", "fixture") for i in range(20))
    split = split_corpus(examples, seed=7)
    return split, plan_for(split)


def plan_for(split):
    parts = split.summary()["partitions"]
    return AdapterPlan("model", "a"*64, "fixture", Method.LORA,
                       *(parts[key]["sha256"] for key in ("train", "validation", "test")),
                       8, 16, 512, 10)


class CorpusPreflightTests(unittest.TestCase):
    def test_exact_binding(self):
        split, plan = setup()
        result = verify_corpus(split, plan)
        self.assertTrue(result["partition_integrity"])
        self.assertFalse(result["training_authorized"])
        self.assertFalse(result["licences_verified"])
        self.assertFalse(result["semantic_leakage_verified"])
        self.assertEqual(result["plan_sha256"], plan.fingerprint)
        self.assertNotIn("question", str(result))

    def test_modified_answer_detected(self):
        split, plan = setup()
        new = replace(split, train=(replace(split.train[0], answer="changed"), *split.train[1:]))
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            verify_corpus(new, plan)

    def test_cross_partition_duplicate_even_matching_digests(self):
        split, _ = setup()
        sample = replace(split.train[0], prompt=split.train[0].prompt.upper(), group="new")
        new = replace(split, test=(*split.test, sample))
        with self.assertRaisesRegex(ValueError, "duplicate prompt"):
            verify_corpus(new, plan_for(new))

    def test_group_leak_even_matching_digests(self):
        split, _ = setup()
        sample = replace(split.test[0], group=split.train[0].group.upper())
        new = replace(split, test=(sample, *split.test[1:]))
        with self.assertRaisesRegex(ValueError, "group leakage"):
            verify_corpus(new, plan_for(new))

    def test_empty_partition_rejected(self):
        split, plan = setup()
        with self.assertRaises(ValueError):
            verify_corpus(replace(split, test=()), plan)

    def test_order_changes_digest(self):
        split, plan = setup()
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            verify_corpus(replace(split, train=tuple(reversed(split.train))), plan)

    def test_mutable_partition_rejected(self):
        split, plan = setup()
        with self.assertRaises(ValueError):
            verify_corpus(replace(split, test=list(split.test)), plan)

    def test_swapped_partitions_rejected(self):
        split, plan = setup()
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            verify_corpus(CorpusSplit(split.train, split.test, split.validation), plan)


if __name__ == "__main__":
    unittest.main()
