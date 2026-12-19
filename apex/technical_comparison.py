"""Descriptive paired comparison of fixed public local technical benchmarks."""
from __future__ import annotations

import math
from collections import Counter

from apex.technical_acceptance import CASES, _INTERRUPTS, _STATUSES, suite_fingerprint

_LEGACY_KNOWN = frozenset({"PASS", "FAIL", "ERROR", "MODEL_MISMATCH", "NOT_RUN"})
# Observed strict outcomes under the matched, recorded protocol. TOKEN_LIMIT is
# an observed non-pass at the identical recorded token budget (E144), not an
# unknown: PASS -> TOKEN_LIMIT is a regression. ERROR, INCOMPLETE,
# MODEL_MISMATCH and NOT_RUN remain incomparable.
_COMPARABLE = frozenset({"PASS", "FAIL", "FAIL_FORMAT", "TOKEN_LIMIT"})
_CATEGORIES = ("unchanged_pass", "unchanged_fail", "gain", "regression", "incomparable")


def _settings(report: dict) -> dict:
    settings = report.get("settings")
    if (report.get("backend") not in {"ollama", "lmstudio"} or not isinstance(settings, dict)
            or set(settings) != {"context", "timeout", "max_tokens", "temperature"}
            or type(settings["context"]) is not int or not 512 <= settings["context"] <= 131072
            or type(settings["timeout"]) is not int or not 1 <= settings["timeout"] <= 300
            or type(settings["max_tokens"]) is not int
            or not 1 <= settings["max_tokens"] <= min(settings["context"], 8192)
            or (report["schema"] == "apex.technical-acceptance.v1" and settings["max_tokens"] != 256)
            or type(settings["temperature"]) not in (int, float) or settings["temperature"] != 0):
        raise ValueError("invalid or missing benchmark settings")
    return settings


def _validate(report: dict) -> tuple[dict, list[dict]]:
    if (not isinstance(report, dict) or report.get("schema") not in
            ("apex.technical-acceptance.v1", "apex.technical-acceptance.v2")
            or report.get("suite_sha256") != suite_fingerprint()
            or type(report.get("total")) is not int or report["total"] != len(CASES)
            or not isinstance(report.get("model"), str) or not report["model"].strip()
            or len(report["model"]) > 160 or not report["model"].isprintable()
            or report.get("production_qualified") is not False):
        raise ValueError("invalid technical report identity")
    settings = _settings(report)
    legacy = report["schema"] == "apex.technical-acceptance.v1"
    known = _LEGACY_KNOWN if legacy else frozenset(_STATUSES)
    interrupts = {"ERROR", "MODEL_MISMATCH"} if legacy else _INTERRUPTS
    rows = report.get("cases")
    if not isinstance(rows, list) or len(rows) != len(CASES):
        raise ValueError("incomplete case list")
    interrupted = False
    for case, row in zip(CASES, rows, strict=True):
        if (not isinstance(row, dict) or set(row) != {"id", "domain", "status", "elapsed_s"}
                or row["id"] != case.id or row["domain"] != case.domain
                or not isinstance(row["status"], str) or row["status"] not in known):
            raise ValueError("case identity or state mismatch")
        state = row["status"]
        elapsed = row["elapsed_s"]
        if interrupted:
            if state != "NOT_RUN" or elapsed is not None:
                raise ValueError("invalid interrupted case")
        else:
            if (state == "NOT_RUN" or type(elapsed) not in (int, float)
                    or not 0 <= elapsed <= 86400 or not math.isfinite(elapsed)):
                raise ValueError("invalid completed case")
        interrupted = interrupted or state in interrupts
    passed = sum(row["status"] == "PASS" for row in rows)
    if (type(report.get("passed")) is not int or report["passed"] != passed
            or report.get("all_passed") is not (passed == len(CASES))):
        raise ValueError("summary mismatch")
    domains = report.get("domains")
    expected = {}
    for case in CASES:
        if case.domain not in expected:
            subset = [row for row in rows if row["domain"] == case.domain]
            expected[case.domain] = {"total": len(subset), **{
                state.lower(): sum(row["status"] == state for row in subset) for state in known
            }}
    if not isinstance(domains, dict) or set(domains) != set(expected):
        raise ValueError("domain summary mismatch")
    for domain, counts in expected.items():
        actual = domains[domain]
        if (not isinstance(actual, dict) or set(actual) != set(counts)
                or any(type(actual[k]) is not int or actual[k] != value for k, value in counts.items())):
            raise ValueError("domain count mismatch")
    return settings, rows


def compare_technical_reports(reference: dict, candidate: dict) -> dict:
    ref_settings, before = _validate(reference)
    can_settings, after = _validate(candidate)
    if (reference["schema"] != candidate["schema"] or reference["backend"] != candidate["backend"]
            or ref_settings != can_settings):
        raise ValueError("protocol, backend or generation settings differ")
    counts = Counter()
    domains: dict[str, Counter] = {}
    transitions = []
    for old, new in zip(before, after, strict=True):
        a, b = old["status"], new["status"]
        if a not in _COMPARABLE or b not in _COMPARABLE:
            category = "incomparable"
        elif (a == "PASS") == (b == "PASS"):
            category = "unchanged_pass" if a == "PASS" else "unchanged_fail"
        else:
            category = "gain" if b == "PASS" else "regression"
        counts[category] += 1
        domains.setdefault(old["domain"], Counter())[category] += 1
        transitions.append({"id": old["id"], "domain": old["domain"],
                            "reference": a, "candidate": b, "category": category})
    complete = counts["incomparable"] == 0
    return {
        "schema": ("apex.technical-comparison.v1" if reference["schema"] == "apex.technical-acceptance.v1"
                   else "apex.technical-comparison.v3"),
        "suite_sha256": suite_fingerprint(),
        "reference_model": reference["model"],
        "candidate_model": candidate["model"],
        "backend": reference["backend"],
        "settings": dict(ref_settings),
        "counts": {key: counts[key] for key in _CATEGORIES},
        "domains": {domain: {key: row[key] for key in _CATEGORIES} for domain, row in domains.items()},
        "complete_comparison": complete,
        "net_pass_delta": counts["gain"] - counts["regression"] if complete else None,
        "no_observed_case_regression": complete and counts["regression"] == 0,
        "transitions": transitions,
        "production_qualified": False,
        "note": "Caller-supplied public synthetic benchmark reports; no authenticated identity, hardware equivalence, held-out quality or release claim.",
    }
