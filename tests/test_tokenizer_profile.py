import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import types
import unittest
from dataclasses import asdict, replace
from pathlib import Path
from unittest.mock import patch

from apex.tokenizer_profile import SUPPORTED_TOKENIZERS_VERSION, TOKENIZER_LIMIT, profile_tokenizer
from tests.test_corpus_profile import fixture


class ExampleTokenizer:
    """Dependency double only: each character maps to a token."""
    def __init__(self):
        self.truncation = True
        self.padding = True
        self.calls = []

    def no_truncation(self):
        self.truncation = False

    def no_padding(self):
        self.padding = False

    def encode(self, text, *, add_special_tokens):
        if self.truncation or self.padding or add_special_tokens:
            raise RuntimeError("counting settings not configured")
        self.calls.append(text)
        return types.SimpleNamespace(ids=[0] * len(text))


class TokenizerProfileTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "tokenizer.json"
        self.path.write_bytes(b'{"fixture":true}')
        self.sha = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.plan, self.split = fixture()
        self.backend = ExampleTokenizer()
        self.module = types.SimpleNamespace(
            __version__=SUPPORTED_TOKENIZERS_VERSION,
            Tokenizer=types.SimpleNamespace(from_str=lambda raw: self.backend))

    def run_profile(self, **kwargs):
        with patch.dict(sys.modules, {"tokenizers": self.module}):
            return profile_tokenizer(kwargs.pop("plan", self.plan), kwargs.pop("split", self.split),
                                     tokenizer_path=kwargs.pop("tokenizer_path", self.path),
                                     tokenizer_sha256=kwargs.pop("tokenizer_sha256", self.sha))

    def test_receipt_records_backend_version(self):
        report = self.run_profile()
        self.assertEqual(report["schema"], "apex.tokenizer-profile.v2")
        self.assertEqual(report["backend_version"], SUPPORTED_TOKENIZERS_VERSION)

    def test_unqualified_backend_version_refused(self):
        # E148 (#51 finding): tokenizers 1.0.0 changed the API; refuse clearly.
        for version in ("1.0.0", "0.23.4", None):
            with self.subTest(version=version):
                self.module.__version__ = version
                with self.assertRaisesRegex(ValueError, "unsupported tokenizers backend version"):
                    self.run_profile()
                self.assertEqual(self.backend.calls, [])

    def test_exact_segment_counts(self):
        report = self.run_profile()
        self.assertEqual(report["examples_total"], 4)
        self.assertEqual(report["partitions"]["train"]["min_segment_sum_tokens"], 11)
        self.assertEqual(report["partitions"]["train"]["segment_sum_tokens_total"], 28)
        self.assertEqual(report["partitions"]["train"]["median_segment_sum_tokens"], 14)
        self.assertEqual(len(self.backend.calls), 8)
        self.assertFalse(self.backend.truncation)
        self.assertFalse(self.backend.padding)

    def test_scope_and_claims(self):
        report = self.run_profile()
        self.assertEqual(report["tokenizer_sha256"], self.sha)
        self.assertEqual(report["plan_sha256"], self.plan.fingerprint)
        for key in ("model_tokenizer_compatibility_verified", "chat_template_accounted",
                    "training_context_fit_verified", "training_authorized"):
            self.assertFalse(report[key])

    def test_exceeds_threshold_descriptive(self):
        row = replace(self.split.train[0], prompt="a" * 140)
        split = replace(self.split, train=(row,) + self.split.train[1:])
        plan = replace(self.plan, context_tokens=128,
                       train_sha=split.summary()["partitions"]["train"]["sha256"])
        report = self.run_profile(plan=plan, split=split)
        self.assertEqual(report["examples_above_plan_context"], 1)
        self.assertFalse(report["training_context_fit_verified"])

    def test_omits_raw_text_and_path(self):
        serialized = json.dumps(self.run_profile())
        for value in ("alpha", "longer answer", "group-a", "Source A", str(self.path)):
            self.assertNotIn(value, serialized)

    def test_changed_tokenizer_rejected_before_encoding(self):
        self.path.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            self.run_profile()
        self.assertEqual(self.backend.calls, [])

    def test_bad_digest(self):
        for value in ("bad", "A"*64, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.run_profile(tokenizer_sha256=value)

    def test_missing_file(self):
        with self.assertRaises(ValueError):
            self.run_profile(tokenizer_path=self.path.with_name("missing.json"))

    def test_oversized_file(self):
        with self.path.open("wb") as stream:
            stream.truncate(TOKENIZER_LIMIT + 1)
        with self.assertRaisesRegex(ValueError, "size"):
            self.run_profile()

    def test_bad_corpus_rejected_first(self):
        plan = replace(self.plan, train_sha="b"*64)
        with self.assertRaises(ValueError):
            self.run_profile(plan=plan)
        self.assertEqual(self.backend.calls, [])

    def test_missing_optional_backend(self):
        with patch.dict(sys.modules, {"tokenizers": None}), self.assertRaisesRegex(ValueError, "unavailable"):
            profile_tokenizer(self.plan, self.split, tokenizer_path=self.path, tokenizer_sha256=self.sha)

    def test_backend_load_error_redacted(self):
        def fail(_):
            raise RuntimeError("sensitive artifact content")
        self.module.Tokenizer.from_str = fail
        with self.assertRaisesRegex(ValueError, "^tokenizer artifact could not be loaded$"):
            self.run_profile()

    def test_encode_error_redacted(self):
        def fail(*args, **kwargs):
            raise RuntimeError("sensitive row")
        self.backend.encode = fail
        with self.assertRaisesRegex(ValueError, "^tokenizer could not encode a corpus segment$"):
            self.run_profile()

    def test_zero_counts_visible(self):
        self.backend.encode = lambda *a, **k: types.SimpleNamespace(ids=[])
        report = self.run_profile()
        self.assertEqual(report["partitions"]["train"]["zero_token_segments"], 4)

    def test_cli_mismatch(self):
        p, c = self.path.with_name("plan.json"), self.path.with_name("corpus.json")
        p.write_text(json.dumps(asdict(self.plan)), encoding="utf-8")
        c.write_text(json.dumps(asdict(self.split)), encoding="utf-8")
        result = subprocess.run([sys.executable, "-m", "scripts.profile_tokenizer", str(p),
                                 str(c), str(self.path), "--tokenizer-sha256", "0"*64],
                                capture_output=True, encoding="utf-8", timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertIn("error", json.loads(result.stdout))


@unittest.skipUnless(importlib.util.find_spec("tokenizers"), "optional local tokenizers backend absent")
class OptionalNativeTokenizerTests(unittest.TestCase):
    def test_real_wordlevel_fixture(self):
        from tokenizers import Tokenizer, models, pre_tokenizers
        tokenizer = Tokenizer(models.WordLevel({"[UNK]": 0, "alpha": 1, "shared": 2}, unk_token="[UNK]"))
        tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tokenizer.json"
            tokenizer.save(str(path))
            sha = hashlib.sha256(path.read_bytes()).hexdigest()
            plan, split = fixture()
            result = profile_tokenizer(plan, split, tokenizer_path=path, tokenizer_sha256=sha)
        self.assertEqual(result["partitions"]["train"]["min_segment_sum_tokens"], 2)
        self.assertEqual(result["examples_total"], 4)

    def test_native_disables_saved_padding_truncation_and_special_tokens(self):
        from tokenizers import Tokenizer, models, pre_tokenizers, processors
        tokenizer = Tokenizer(models.WordLevel(
            {"[UNK]": 0, "alpha": 1, "shared": 2, "[END]": 3, "[PAD]": 4}, unk_token="[UNK]"))
        tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
        tokenizer.post_processor = processors.TemplateProcessing(
            single="$A [END]", special_tokens=[("[END]", 3)])
        tokenizer.enable_truncation(max_length=2)
        tokenizer.enable_padding(length=8, pad_id=4, pad_token="[PAD]")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tokenizer.json"
            tokenizer.save(str(path))
            sha = hashlib.sha256(path.read_bytes()).hexdigest()
            plan, split = fixture()
            split = replace(split, train=(replace(split.train[0], prompt="alpha alpha alpha"), split.train[1]))
            plan = replace(plan, train_sha=split.summary()["partitions"]["train"]["sha256"])
            result = profile_tokenizer(plan, split, tokenizer_path=path, tokenizer_sha256=sha)
        self.assertEqual(result["partitions"]["train"]["max_segment_sum_tokens"], 4)
        self.assertEqual(result["partitions"]["train"]["segment_sum_tokens_total"], 7)

    def test_native_cli_success(self):
        from tokenizers import Tokenizer, models, pre_tokenizers
        tokenizer = Tokenizer(models.WordLevel({"[UNK]": 0, "alpha": 1, "shared": 2}, unk_token="[UNK]"))
        tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "tokenizer.json"
            tokenizer.save(str(path))
            sha = hashlib.sha256(path.read_bytes()).hexdigest()
            plan, split = fixture()
            p, c = root / "plan.json", root / "corpus.json"
            p.write_text(json.dumps(asdict(plan)), encoding="utf-8")
            c.write_text(json.dumps(asdict(split)), encoding="utf-8")
            result = subprocess.run([sys.executable, "-m", "scripts.profile_tokenizer", str(p),
                                     str(c), str(path), "--tokenizer-sha256", sha],
                                    capture_output=True, encoding="utf-8", timeout=10)
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout)
        self.assertEqual(data["examples_total"], 4)
        self.assertEqual(data["tokenizer_sha256"], sha)
        self.assertFalse(data["training_authorized"])
