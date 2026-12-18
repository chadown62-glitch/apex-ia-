"""Offline summaries of explicitly supplied, scoped qualification observations.

Review flags are caller declarations. This module does not authenticate
evidence, qualify production, or authorize deployment.
"""
from __future__ import annotations

from collections import Counter

from apex.qualification_register import Evidence, FIRST_BATCH, PROPOSALS, Result, Scope, summarize

_INPUT_SCHEMA = "apex.qualification-register-input.v1"
_STATES = ("reviewed_real_pass", "real_pass", "real_fail", "simulated", "not_run")


def _safe_text(value: str) -> bool:
    # Do not let a label or evidence reference inject terminal control codes.
    return isinstance(value, str) and value.isprintable()


def _scope(data: dict) -> Scope:
    if not isinstance(data, dict) or set(data) != {"build", "environment", "model"}:
        raise ValueError("invalid scope fields")
    if not all(_safe_text(value) for value in data.values()):
        raise ValueError("invalid scope text")
    return Scope(**data)


def load_report(data: dict) -> dict:
    if (not isinstance(data, dict) or set(data) != {"schema", "scope", "entries"}
            or data["schema"] != _INPUT_SCHEMA or not isinstance(data["entries"], list)
            or len(data["entries"]) > len(PROPOSALS)):
        raise ValueError("invalid register input")
    scope = _scope(data["scope"])
    entries = []
    for row in data["entries"]:
        if (not isinstance(row, dict)
                or set(row) != {"proposal", "scope", "result", "evidence_ref", "reviewed"}
                or not isinstance(row["proposal"], str) or not isinstance(row["result"], str)
                or not _safe_text(row["evidence_ref"])):
            raise ValueError("invalid evidence fields")
        entries.append(Evidence(
            row["proposal"], _scope(row["scope"]), Result(row["result"]),
            row["evidence_ref"], row["reviewed"],
        ))
    summary = summarize(scope, tuple(entries))
    statuses = summary["statuses"]
    all_counts = Counter(statuses.values())
    first_counts = Counter(statuses[key] for key in FIRST_BATCH)
    refs = {entry.proposal: entry.evidence_ref for entry in entries}
    return {
        **summary,
        "counts_all": {key: all_counts[key] for key in _STATES},
        "counts_first_batch": {key: first_counts[key] for key in _STATES},
        "first_batch_remaining": sorted(key for key in FIRST_BATCH
                                        if statuses[key] != "reviewed_real_pass"),
        "observations": [
            {"proposal": key, "first_batch": key in FIRST_BATCH,
             "declared_status": statuses[key], "evidence_ref": refs.get(key)}
            for key in sorted(PROPOSALS)
        ],
        "production_qualified": False,
        "release_authorized": False,
    }


def render_text(report: dict) -> str:
    """Render a report produced by load_report; no action or network call."""
    scope = report["scope"]
    lines = [
        "APEX qualification register — declared evidence only",
        f"Build: {scope['build']} | Environment: {scope['environment']} | Model: {scope['model']}",
        f"Declared reviewed real passes: {report['declared_reviewed_real_pass_total']}/{report['target_total']}",
        f"First batch: {report['declared_reviewed_real_pass_first_batch']}/{report['first_batch_target']}",
        "Production qualification: NOT ESTABLISHED",
        "",
        "Status                      All   First batch",
    ]
    for status in _STATES:
        lines.append(f"{status:27} {report['counts_all'][status]:3}   "
                     f"{report['counts_first_batch'][status]:3}")
    lines.extend(["", "First-batch observations:"])
    for row in report["observations"]:
        if row["first_batch"]:
            suffix = f" — {row['evidence_ref']}" if row["evidence_ref"] else ""
            lines.append(f"{row['proposal']}  {row['declared_status']}{suffix}")
    lines.append("")
    lines.append(report["note"])
    return "\n".join(lines)
