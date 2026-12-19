import importlib.util
import unittest

from scripts.run_readiness_tests import READINESS_MODULES


class ReadinessRunnerTests(unittest.TestCase):
    def test_explicit_unique_package_names(self):
        self.assertEqual(len(READINESS_MODULES), len(set(READINESS_MODULES)))
        self.assertTrue(all(name.startswith("tests.test_") for name in READINESS_MODULES))

    def test_modules_present(self):
        for name in READINESS_MODULES:
            with self.subTest(module=name):
                self.assertIsNotNone(importlib.util.find_spec(name))

    def test_required_readiness_coverage(self):
        for name in ("tests.test_model_acceptance", "tests.test_lmstudio_provider",
                     "tests.test_memory_recall_eval", "tests.test_goal_quality",
                     "tests.test_qualification_receipt", "tests.test_adapter_preflight",
                     "tests.test_adapter_integrity", "tests.test_adapter_integrity_cli",
                     "tests.test_adapter_compatibility", "tests.test_repeated_acceptance",
                     "tests.test_repeated_acceptance_cli", "tests.test_retention_audit",
                     "tests.test_judge_panel_audit", "tests.test_qualification_register_report",
                     "tests.test_qualification_dashboard",
                     "tests.test_qualification_register_diff",
                     "tests.test_corpus_profile", "tests.test_tokenizer_profile",
                     "tests.test_technical_acceptance",
                     "tests.test_technical_comparison",
                     "tests.test_target_qualification",
                     "tests.test_memory_vector_context",
                     "tests.test_memory_mode_eval",
                     "tests.test_local_embedding_recipe",
                     "tests.test_local_chat",
                     "tests.test_feature_matrix"):
            self.assertIn(name, READINESS_MODULES)
