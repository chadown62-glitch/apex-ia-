import json
import subprocess
import sys
import tempfile
import unittest
from dataclasses import asdict, replace
from pathlib import Path

from apex.adapter_manifest import AdapterPlan, Method
from apex.corpus_profile import profile_corpus
from apex.corpus_quality import CorpusSplit, Example


def fixture():
    split = CorpusSplit(
        (Example("alpha", "shared", "group-a", "Source A", "Licence A"),
         Example("beta", "longer answer", "group-a", " source a ", "licence a")),
        (Example("gamma", "SHARED", "group-b", "source-b", "Licence B"),),
        (Example("delta", "unique", "group-c", "source-b", "Licence B"),),
    )
    hashes = split.summary()["partitions"]
    plan = AdapterPlan("fixture-model", "a" * 64, "fixture-licence", Method.LORA,
                       hashes["train"]["sha256"], hashes["validation"]["sha256"],
                       hashes["test"]["sha256"], 8, 16, 512, 10)
    return plan, split


class CorpusProfileTests(unittest.TestCase):
    def test_exact_aggregates(self):
        plan, split = fixture()
        report = profile_corpus(plan, split, max_characters=11)
        train = report["partitions"]["train"]
        self.assertEqual(report["examples_total"], 4)
        self.assertEqual(train["min_characters"], 11)
        self.assertEqual(train["median_characters"], 14)
        self.assertEqual(train["max_characters"], 17)
        self.assertEqual(train["examples_above_threshold"], 1)
        self.assertEqual(report["declared_distinct_sources"], 2)
        self.assertEqual(report["declared_distinct_licences"], 2)
        self.assertEqual(report["normalized_answer_values_shared_between_partitions"], 1)

    def test_privacy_no_raw_rows_or_labels(self):
        plan, split = fixture()
        output = json.dumps(profile_corpus(plan, split, max_characters=20))
        for value in ("alpha", "longer answer", "group-a", "Source A", "source-b", "Licence B"):
            self.assertNotIn(value, output)

    def test_never_authorizes(self):
        plan, split = fixture()
        report = profile_corpus(plan, split, max_characters=64000)
        for key in ("training_authorized", "licences_verified",
                    "semantic_leakage_verified", "tokenizer_budget_verified"):
            self.assertFalse(report[key])
        self.assertTrue(report["partition_integrity"])

    def test_threshold_strict(self):
        plan, split = fixture()
        for bad in (True, 0, -1, 64001, 2.5):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                profile_corpus(plan, split, max_characters=bad)

    def test_mismatched_digest(self):
        plan, split = fixture()
        with self.assertRaises(ValueError):
            profile_corpus(replace(plan, train_sha="b"*64), split, max_characters=12)

    def test_duplicate_prompt_fails(self):
        plan, split = fixture()
        altered = replace(split, validation=(replace(split.validation[0], prompt="ALPHA"),))
        with self.assertRaises(ValueError):
            profile_corpus(plan, altered, max_characters=12)

    def test_group_leakage_fails(self):
        plan, split = fixture()
        altered = replace(split, validation=(replace(split.validation[0], group="GROUP-A"),))
        with self.assertRaises(ValueError):
            profile_corpus(plan, altered, max_characters=12)

    def test_deterministic(self):
        plan, split = fixture()
        self.assertEqual(profile_corpus(plan, split, max_characters=11),
                         profile_corpus(plan, split, max_characters=11))

    def test_unicode_character_count_not_tokens(self):
        plan, split = fixture()
        split = replace(split, test=(Example("模型", "é", "g", "s", "l"),))
        plan = replace(plan, test_sha=split.summary()["partitions"]["test"]["sha256"])
        report = profile_corpus(plan, split, max_characters=3)
        self.assertEqual(report["partitions"]["test"]["max_characters"], 3)
        self.assertEqual(report["partitions"]["test"]["examples_above_threshold"], 0)


class CorpusProfileCLITests(unittest.TestCase):
    def run_cli(self, plan, split, threshold="12"):
        with tempfile.TemporaryDirectory() as folder:
            p, c = Path(folder) / "plan.json", Path(folder) / "corpus.json"
            p.write_text(json.dumps(asdict(plan)), encoding="utf-8")
            c.write_text(json.dumps(asdict(split)), encoding="utf-8")
            return subprocess.run([sys.executable, "-m", "scripts.profile_corpus", str(p), str(c),
                                   "--max-characters", threshold], capture_output=True,
                                  encoding="utf-8", timeout=10)

    def test_cli_valid(self):
        result = self.run_cli(*fixture())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["examples_total"], 4)

    def test_cli_invalid(self):
        result = self.run_cli(*fixture(), threshold="0")
        self.assertEqual(result.returncode, 2)
        self.assertIn("error", json.loads(result.stdout))
