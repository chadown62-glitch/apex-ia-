import unittest
from dataclasses import replace

from apex.adapter_compatibility import assess_compatibility, BASE_SCHEMA, ADAPTER_SCHEMA
from apex.adapter_manifest import AdapterCandidate, Method
from tests.test_adapter_manifest import plan


def metadata(p, candidate):
    return (
        {"schema": BASE_SCHEMA, "model_id": p.base_model, "revision_sha256": p.base_revision_sha,
         "context_capacity": p.context_tokens, "methods": [p.method.value]},
        {"schema": ADAPTER_SCHEMA, "base_model": p.base_model,
         "base_revision_sha256": p.base_revision_sha,
         "artifact_sha256": candidate.adapter_sha, "method": p.method.value,
         "rank": p.rank, "alpha": p.alpha},
    )


class TestDeclaredCompatibility(unittest.TestCase):
    def setUp(self):
        self.p = plan()
        self.c = AdapterCandidate(self.p.fingerprint, "e"*64, self.p.base_revision_sha)
        self.base, self.adapter = metadata(self.p, self.c)

    def verify(self):
        return assess_compatibility(self.p, self.c, self.base, self.adapter)

    def test_equal_declared_metadata_not_runtime_qualification(self):
        result = self.verify()
        self.assertEqual(result["declared_compatibility"], "DECLARED_MATCH")
        self.assertEqual(set(result["checks"].values()), {"MATCH"})
        self.assertFalse(result["runtime_compatibility_verified"])
        self.assertFalse(result["activation_authorized"])

    def test_every_missing_field_unknown(self):
        for target in (self.base, self.adapter):
            for key in set(target) - {"schema"}:
                with self.subTest(key=key):
                    saved = target.pop(key)
                    self.assertEqual(self.verify()["declared_compatibility"], "UNKNOWN")
                    target[key] = saved

    def test_mismatch_beats_unknown(self):
        self.base.pop("context_capacity")
        self.adapter["rank"] = self.p.rank + 1
        self.assertEqual(self.verify()["declared_compatibility"], "MISMATCH")

    def test_identity_checks(self):
        for key, value in (("model_id", "different"), ("revision_sha256", "f"*64),
                           ("context_capacity", self.p.context_tokens - 1),
                           ("methods", ["qlora"])):
            with self.subTest(key=key):
                previous = self.base[key]
                self.base[key] = value
                self.assertEqual(self.verify()["declared_compatibility"], "MISMATCH")
                self.base[key] = previous

    def test_all_adapter_fields_checked(self):
        for key, value in (("base_model", "wrong"), ("base_revision_sha256", "f"*64),
                           ("artifact_sha256", "f"*64), ("method", "qlora"),
                           ("rank", 9), ("alpha", 17)):
            with self.subTest(key=key):
                previous = self.adapter[key]
                self.adapter[key] = value
                self.assertEqual(self.verify()["declared_compatibility"], "MISMATCH")
                self.adapter[key] = previous

    def test_null_is_unknown(self):
        self.base["revision_sha256"] = None
        self.assertEqual(self.verify()["declared_compatibility"], "UNKNOWN")

    def test_invalid_claims(self):
        for key, value in (("rank", True), ("alpha", 0), ("method", "invented"),
                           ("artifact_sha256", "short")):
            with self.subTest(key=key):
                previous = self.adapter[key]
                self.adapter[key] = value
                with self.assertRaises(ValueError):
                    self.verify()
                self.adapter[key] = previous

    def test_invalid_methods(self):
        for value in ("lora", ["lora", "lora"], ["unknown"], [True]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.base["methods"] = value
                self.verify()

    def test_no_supported_methods_is_known_mismatch(self):
        self.base["methods"] = []
        self.assertEqual(self.verify()["declared_compatibility"], "MISMATCH")

    def test_context_capacity_bool_invalid(self):
        self.base["context_capacity"] = True
        with self.assertRaises(ValueError):
            self.verify()

    def test_unknown_schema_or_field_rejected(self):
        self.base["extra"] = "value"
        with self.assertRaises(ValueError):
            self.verify()
        del self.base["extra"]
        self.adapter["schema"] = "wrong"
        with self.assertRaises(ValueError):
            self.verify()

    def test_plan_mismatch_rejected(self):
        self.p = replace(self.p, method=Method.QLORA)
        with self.assertRaises(ValueError):
            self.verify()

    def test_qlora_explicit_support_required(self):
        p = replace(self.p, method=Method.QLORA)
        candidate = replace(self.c, plan_sha=p.fingerprint)
        base, adapter = metadata(p, candidate)
        self.assertEqual(assess_compatibility(p, candidate, base, adapter)
                         ["declared_compatibility"], "DECLARED_MATCH")
        base["methods"] = ["lora"]
        self.assertEqual(assess_compatibility(p, candidate, base, adapter)
                         ["declared_compatibility"], "MISMATCH")
