"""Descriptive comparison of two explicitly supplied qualification registers."""
from __future__ import annotations

from collections import Counter

from apex.qualification_register_report import load_report


def compare_registers(before_data: dict, after_data: dict) -> dict:
    """Compare declarations for distinct builds under the same model/environment.

    References and review flags are not authenticated. This comparison cannot
    establish causation, runtime compatibility, or release eligibility.
    """
    before = load_report(before_data)
    after = load_report(after_data)
    a, b = before["scope"], after["scope"]
    if a["environment"] != b["environment"] or a["model"] != b["model"]:
        raise ValueError("model or environment differs; comparison not valid")
    if a["build"] == b["build"]:
        raise ValueError("comparison requires distinct builds")
    counts = Counter()
    transitions = []
    for old, new in zip(before["observations"], after["observations"], strict=True):
        if old["proposal"] != new["proposal"] or old["first_batch"] != new["first_batch"]:
            raise ValueError("proposal layout mismatch")
        former, latter = old["declared_status"], new["declared_status"]
        if former == latter:
            category = "unchanged"
        elif former == "reviewed_real_pass":
            category = "declared_reviewed_pass_lost"
        elif latter == "reviewed_real_pass":
            category = "declared_reviewed_pass_gained"
        else:
            category = "other_status_change"
        counts[category] += 1
        # E146: the same declared status backed by a different reference is
        # still "unchanged" by status, but must not be silent.
        evidence_changed = old["evidence_ref"] != new["evidence_ref"]
        transitions.append({
            "proposal": old["proposal"],
            "first_batch": old["first_batch"],
            "before": former,
            "after": latter,
            "before_evidence_ref": old["evidence_ref"],
            "after_evidence_ref": new["evidence_ref"],
            "category": category,
            "evidence_ref_changed": evidence_changed,
            "new_declared_failure": latter == "real_fail" and former != "real_fail",
        })
    return {
        "schema": "apex.qualification-register-diff.v2",
        "before_scope": a,
        "after_scope": b,
        "target_total": before["target_total"],
        "first_batch_target": before["first_batch_target"],
        "counts": {key: counts[key] for key in (
            "unchanged", "declared_reviewed_pass_lost", "declared_reviewed_pass_gained",
            "other_status_change",
        )},
        "first_batch_reviewed_pass_losses": sum(
            row["first_batch"] and row["category"] == "declared_reviewed_pass_lost"
            for row in transitions
        ),
        "new_declared_failures": sum(row["new_declared_failure"] for row in transitions),
        "unchanged_status_evidence_changed": sum(
            row["category"] == "unchanged" and row["evidence_ref_changed"] for row in transitions
        ),
        "reviewed_pass_evidence_changed": sum(
            row["category"] == "unchanged" and row["before"] == "reviewed_real_pass"
            and row["evidence_ref_changed"] for row in transitions
        ),
        "transitions": transitions,
        "production_qualified": False,
        "release_authorized": False,
        "note": "Changes in caller declarations, not authenticated evidence or measured regressions.",
    }
