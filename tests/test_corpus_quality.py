import unittest

from apex.corpus_quality import Example, split_corpus


def examples():
    return tuple(Example(f"question {g}/{n}", f"answer {n}", f"group-{g}",
                         "authorized-fixture", "fixture") for g in range(10) for n in range(2))


class TestCorpusQuality(unittest.TestCase):
    def test_group_disjointness_and_counts(self):
        rows = examples()
        split = split_corpus(rows, seed=7)
        groups = [{e.group for e in part} for part in (split.train, split.validation, split.test)]
        self.assertFalse(groups[0] & groups[1] or groups[1] & groups[2] or groups[0] & groups[2])
        self.assertEqual(len(split.train) + len(split.validation) + len(split.test), len(rows))
        self.assertEqual([len(g) for g in groups], [6, 2, 2])

    def test_order_independent(self):
        rows = examples()
        self.assertEqual(split_corpus(rows, seed=1), split_corpus(tuple(reversed(rows)), seed=1))

    def test_duplicate_prompt_rejected(self):
        rows = examples()
        dup = Example(rows[0].prompt.upper(), "different answer", "new", "fixture", "fixture")
        with self.assertRaises(ValueError):
            split_corpus((*rows, dup), seed=1)

    def test_unicode_and_whitespace(self):
        rows = examples()
        a = Example("café   test", "a", "newA", "fixture", "fixture")
        b = Example("cafe\u0301 test", "b", "newB", "fixture", "fixture")
        with self.assertRaises(ValueError):
            split_corpus((*rows, a, b), seed=1)

    def test_group_aliases_kept_together(self):
        rows = examples()
        a = Example("new prompt", "a", " GROUP-0 ", "fixture", "fixture")
        split = split_corpus((*rows, a), seed=1)
        self.assertTrue(any(a in part and rows[0] in part for part in
                            (split.train, split.validation, split.test)))
        self.assertEqual(sum(p["groups"] for p in split.summary()["partitions"].values()), 10)

    def test_missing_provenance(self):
        with self.assertRaises(ValueError):
            Example("q", "a", "g", "", "fixture")

    def test_missing_licence(self):
        with self.assertRaises(ValueError):
            Example("q", "a", "g", "s", "")

    def test_not_enough_groups(self):
        rows = tuple(Example(str(i), "a", "one", "s", "fixture") for i in range(3))
        with self.assertRaises(ValueError):
            split_corpus(rows, seed=1)

    def test_invalid_budget(self):
        for v in (0, 50, True, 2.5):
            with self.subTest(v=v), self.assertRaises(ValueError):
                split_corpus(examples(), seed=1, test_percent=v)

    def test_summary_does_not_expose_text(self):
        summary = split_corpus(examples(), seed=1).summary()
        self.assertNotIn("question", str(summary))
        for info in summary["partitions"].values():
            self.assertEqual(len(info["sha256"]), 64)

    def test_seed_campaign(self):
        rows = examples()
        for seed in range(100):
            split = split_corpus(rows, seed=seed)
            groups = [{e.group for e in part} for part in (split.train, split.validation, split.test)]
            self.assertEqual(sum(map(len, groups)), len(set.union(*groups)))


if __name__ == "__main__":
    unittest.main()
