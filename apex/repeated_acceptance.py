"""Offline repeatability report for the existing fixed benign smoke cases.

Inputs are declared observations, not authenticated or independent evidence.
No model invocation, training, selection, promotion or activation occurs.
"""
from __future__ import annotations

import hashlib
import json

from apex.acceptance_comparison import compare_reports
from apex.model_acceptance import CASES, suite_fingerprint

SCHEMA = "apex.repeated-acceptance-input.v1"
MAX_PAIRS = 20


def _digest(report):
    # Exclude unrelated fields: changing an annotation does not make a new run.
    data = {key: report[key] for key in
            ("schema", "suite_sha256", "model", "backend")}
    data["settings"] = {**report["settings"], "temperature": float(report["settings"]["temperature"])}
    data["cases"] = [
        {"id": row["id"], "status": row["status"], "elapsed_s": float(row["elapsed_s"])}
        for row in report["cases"]
    ]
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


_RETENTION_KEYS = (
    "baseline_pass", "baseline_fail", "baseline_unknown",
    "retained_pass", "lost_pass", "unknown_after_pass",
    "new_pass", "stable_fail", "unknown_after_fail", "unknown_any",
)


def _observed_status(report, case_id):
    # The caller has already validated each report and its fixed case order.
    value = next((row["status"] for row in report["cases"] if row["id"] == case_id), None)
    return value if value in ("PASS", "FAIL") else "UNKNOWN"


def _count_retention(counters, reference, candidate):
    counters["baseline_" + reference.lower()] += 1
    if "UNKNOWN" in (reference, candidate):
        counters["unknown_any"] += 1
    if reference == "PASS":
        counters[{"PASS": "retained_pass", "FAIL": "lost_pass",
                  "UNKNOWN": "unknown_after_pass"}[candidate]] += 1
    elif reference == "FAIL":
        counters[{"PASS": "new_pass", "FAIL": "stable_fail",
                  "UNKNOWN": "unknown_after_fail"}[candidate]] += 1


def _retention_result(per_case):
    counts = {key: sum(row[key] for row in per_case.values()) for key in _RETENTION_KEYS}
    known = counts["baseline_pass"]
    # A missing candidate observation must not disappear from the denominator.
    fraction = (counts["retained_pass"] / known
                if known and not counts["unknown_after_pass"] else None)
    state = ("OBSERVED_LOSS" if counts["lost_pass"] else
             "UNKNOWN" if not known or counts["unknown_any"] else "NO_OBSERVED_LOSS")
    return {
        "scope": "declared fixed-case observations, not catastrophic-forgetting qualification",
        "counts": counts, "cases": per_case,
        "retention_fraction_of_known_baseline_passes": fraction,
        "status": state,
        "catastrophic_forgetting_verified": False,
    }


def compare_repetitions(data: dict) -> dict:
    if (not isinstance(data, dict) or set(data) != {"schema", "pairs"}
            or data["schema"] != SCHEMA):
        raise ValueError("invalid repeated comparison input")
    pairs = data["pairs"]
    if not isinstance(pairs, list) or not 2 <= len(pairs) <= MAX_PAIRS:
        raise ValueError("two to twenty declared pairs required")

    run_ids = set()
    seen_reference, seen_candidate = set(), set()
    scope = None
    statuses = ("unknown", "regressed", "improved", "equal")
    cases = {case.id: dict.fromkeys(statuses, 0) for case in CASES}
    retention = {case.id: dict.fromkeys(_RETENTION_KEYS, 0) for case in CASES}
    summaries = []
    for pair in pairs:
        if not isinstance(pair, dict) or set(pair) != {"id", "reference", "candidate"}:
            raise ValueError("invalid pair")
        run_id = pair["id"]
        if (not isinstance(run_id, str) or not run_id.strip() or len(run_id) > 80
                or run_id in run_ids):
            raise ValueError("unique run labels required")
        run_ids.add(run_id)
        reference, candidate = pair["reference"], pair["candidate"]
        comparison = compare_reports(reference, candidate)
        current_scope = (reference["model"], candidate["model"], reference["backend"],
                         candidate["backend"], reference["settings"])
        if reference["backend"] != candidate["backend"]:
            raise ValueError("before/after backend must be identical")
        if scope is None:
            scope = current_scope
        elif scope != current_scope:
            raise ValueError("repeated comparison scope differs")

        ref_sha, candidate_sha = _digest(reference), _digest(candidate)
        if ref_sha in seen_reference or candidate_sha in seen_candidate:
            raise ValueError("duplicate observation content")
        seen_reference.add(ref_sha)
        seen_candidate.add(candidate_sha)
        for row in comparison["cases"]:
            case_id = row["case"]
            cases[case_id][row["status"]] += 1
            _count_retention(retention[case_id], _observed_status(reference, case_id),
                             _observed_status(candidate, case_id))
        summaries.append({
            "id": run_id, "reference_observation_sha256": ref_sha,
            "candidate_observation_sha256": candidate_sha,
            "counts": comparison["counts"],
            "candidate_all_cases_pass": comparison["candidate_all_cases_pass"],
        })

    totals = {status: sum(value[status] for value in cases.values()) for status in statuses}
    return {
        "schema": "apex.repeated-acceptance.v1",
        "suite_sha256": suite_fingerprint(),
        "reference_model": scope[0], "candidate_model": scope[1],
        "backend": scope[2], "settings": dict(scope[4]),
        "declared_pairs": len(pairs), "case_observations": len(pairs) * len(CASES),
        "counts": totals, "cases": cases, "pairs": summaries,
        "retention": _retention_result(retention),
        "all_pairs_no_observed_regression": totals["unknown"] == totals["regressed"] == 0,
        "candidate_all_cases_pass_every_pair": all(
            summary["candidate_all_cases_pass"] for summary in summaries),
        "independence_verified": False, "runtime_qualification": False,
        "activation_authorized": False,
    }
