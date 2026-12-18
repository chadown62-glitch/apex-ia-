"""Offline comparison of explicitly supplied synthetic acceptance reports.

Report contents are declarations, not authenticated evidence of real inference.
No model loading, training, or deployment is triggered by comparison.
"""
from __future__ import annotations

import math

from apex.model_acceptance import CASES, suite_fingerprint
from apex.paired_quality import CaseOutcome, compare

_IDS = frozenset(case.id for case in CASES)


def _validate(report: dict) -> tuple[CaseOutcome, ...]:
    if not isinstance(report, dict) or report.get("schema") != "apex.model-acceptance.v1":
        raise ValueError("unrecognized report schema")
    if report.get("suite_sha256") != suite_fingerprint():
        raise ValueError("suite differs from current fixed cases")
    model = report.get("model")
    if not isinstance(model, str) or not model.strip() or len(model) > 1024:
        raise ValueError("model identity required")
    if report.get("backend") not in ("ollama", "lmstudio"):
        raise ValueError("backend required")
    settings = report.get("settings")
    if not isinstance(settings, dict) or set(settings) != {"context", "timeout", "max_tokens", "temperature"}:
        raise ValueError("missing settings")
    for key, lo, hi in (("context", 512, 131072), ("timeout", 1, 300), ("max_tokens", 256, 256)):
        if type(settings[key]) is not int or not lo <= settings[key] <= hi:
            raise ValueError("invalid setting")
    if type(settings["temperature"]) not in (int, float) or settings["temperature"] != 0:
        raise ValueError("invalid temperature")
    rows = report.get("cases")
    if not isinstance(rows, list) or not 1 <= len(rows) <= len(_IDS):
        raise ValueError("invalid cases")
    if type(report.get("total")) is not int or report["total"] != len(_IDS):
        raise ValueError("incorrect total")
    results = {}
    stopped = False
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError("invalid case row")
        key, status = row.get("id"), row.get("status")
        if not isinstance(key, str) or key != CASES[index].id or key in results or stopped:
            raise ValueError("unexpected or repeated case")
        if not isinstance(status, str) or status not in ("PASS", "FAIL", "ERROR", "MODEL_MISMATCH"):
            raise ValueError("invalid status")
        elapsed = row.get("elapsed_s")
        if type(elapsed) not in (int, float) or not 0 <= elapsed <= 86400 or not math.isfinite(elapsed):
            raise ValueError("invalid elapsed time")
        results[key] = 100 if status == "PASS" else 0 if status == "FAIL" else None
        stopped = status in ("ERROR", "MODEL_MISMATCH")
    if len(results) != len(_IDS) and not stopped:
        raise ValueError("unexplained missing cases")
    passed = sum(score == 100 for score in results.values())
    if type(report.get("passed")) is not int or report["passed"] != passed:
        raise ValueError("inconsistent passed count")
    if type(report.get("success")) is not bool or report["success"] != (passed == len(_IDS)):
        raise ValueError("inconsistent success flag")
    return tuple(CaseOutcome(key, key, results.get(key)) for key in sorted(_IDS))


def compare_reports(reference: dict, candidate: dict) -> dict:
    base, new = _validate(reference), _validate(candidate)
    if reference["settings"] != candidate["settings"]:
        raise ValueError("settings differ; comparison not controlled")
    result = compare(base, new, expected_ids=_IDS)
    result["candidate_all_cases_pass"] = candidate["success"]
    result["reference_model"] = reference["model"]
    result["candidate_model"] = candidate["model"]
    result["reference_backend"] = reference["backend"]
    result["candidate_backend"] = candidate["backend"]
    result["suite_sha256"] = suite_fingerprint()
    result["scope"] = "declared fixed synthetic cases only; not authenticated or production qualification"
    return result
