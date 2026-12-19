"""Run the explicitly maintained APEX readiness regression subset.

Requires Python 3.12+ and PyYAML; SQLAlchemy enables SQLite memory integration. Does not claim full
repository coverage or real model inference; loopback HTTP fixtures are used.
"""
from __future__ import annotations

import argparse
import unittest

READINESS_MODULES = (
    "tests.test_acceptance_comparison",
    "tests.test_repeated_acceptance",
    "tests.test_retention_audit",
    "tests.test_repeated_acceptance_cli",
    "tests.test_adapter_manifest",
    "tests.test_adapter_integrity",
    "tests.test_adapter_compatibility",
    "tests.test_adapter_integrity_cli",
    "tests.test_adapter_preflight",
    "tests.test_adapter_preflight_cli",
    "tests.test_agents_model",
    "tests.test_competency_profile",
    "tests.test_confidence_calibrator",
    "tests.test_config",
    "tests.test_corpus_preflight",
    "tests.test_corpus_quality",
    "tests.test_costgain_estimator",
    "tests.test_curriculum_strategy",
    "tests.test_goal_evidence",
    "tests.test_goal_quality",
    "tests.test_hardware_snapshot",
    "tests.test_hypothesis_generator",
    "tests.test_inference_metrics",
    "tests.test_judge_calibration",
    "tests.test_judge_panel_audit",
    "tests.test_judge_qualification",
    "tests.test_lmstudio_provider",
    "tests.test_feature_matrix",
    "tests.test_local_chat",
    "tests.test_local_model_probe",
    "tests.test_memory_context",
    "tests.test_memory_model",
    "tests.test_memory_recall_eval",
    "tests.test_mission_local_provider",
    "tests.test_missions_dependencies",
    "tests.test_missions_model",
    "tests.test_model_acceptance",
    "tests.test_models_model",
    "tests.test_models_ollama",
    "tests.test_obs_and_registry",
    "tests.test_obs_capability",
    "tests.test_obs_status",
    "tests.test_ollama_completion_integrity",
    "tests.test_paired_quality",
    "tests.test_policy",
    "tests.test_qualification_receipt",
    "tests.test_qualification_register",
    "tests.test_qualification_register_report",
    "tests.test_qualification_dashboard",
    "tests.test_qualification_register_diff",
    "tests.test_corpus_profile",
    "tests.test_tokenizer_profile",
    "tests.test_technical_acceptance",
    "tests.test_technical_comparison",
    "tests.test_target_qualification",
    "tests.test_memory_vector_context",
    "tests.test_memory_mode_eval",
    "tests.test_local_embedding_recipe",
    "tests.test_readiness_runner",
    "tests.test_review_text_cli",
    "tests.test_shared_context_service",
    "tests.test_shared_context_sqlite",
    "tests.test_skills_model",
    "tests.test_specialties",
    "tests.test_stattest",
    "tests.test_tasks_model",
    "tests.test_text_review",
    "tests.test_weakness_detector",
)

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromNames(READINESS_MODULES)
    result = unittest.TextTestRunner(verbosity=2 if args.verbose else 1).run(suite)
    print(f"Readiness subset: {result.testsRun} executed, "
          f"{len(result.failures)} failed, {len(result.errors)} errors, "
          f"{len(result.skipped)} skipped. Full repository acceptance is separate.")
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
