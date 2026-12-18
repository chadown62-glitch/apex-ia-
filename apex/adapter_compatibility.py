"""Conservative comparison of declared base and adapter metadata.

These comparisons are not runtime compatibility tests. Metadata must come
from an independently trusted local inventory; no model code is executed.
"""
from __future__ import annotations

from apex.adapter_manifest import AdapterCandidate, AdapterPlan, Method

BASE_SCHEMA = "apex.declared-base.v1"
ADAPTER_SCHEMA = "apex.declared-adapter.v1"

BASE_FIELDS = {"schema", "model_id", "revision_sha256", "context_capacity", "methods"}
ADAPTER_FIELDS = {"schema", "base_model", "base_revision_sha256", "artifact_sha256",
                  "method", "rank", "alpha"}


def _identity(value):
    return isinstance(value, str) and 0 < len(value) <= 160 and bool(value.strip())


def _digest(value):
    return isinstance(value, str) and len(value) == 64 and all(
        c in "0123456789abcdef" for c in value)


def _integer(value, low, high):
    return type(value) is int and low <= value <= high


def _method(value):
    return isinstance(value, str) and value in {item.value for item in Method}


def _methods(value):
    return (isinstance(value, list)
            and all(_method(item) for item in value)
            and len(set(value)) == len(value))


def _validate(data, schema, fields, validators):
    if (not isinstance(data, dict) or data.get("schema") != schema
            or not set(data) <= fields):
        raise ValueError("invalid declared metadata schema")
    for key, validator in validators.items():
        value = data.get(key)
        if value is not None and not validator(value):
            raise ValueError("invalid declared metadata value")


def assess_compatibility(plan: AdapterPlan, candidate: AdapterCandidate,
                         base: dict, adapter: dict) -> dict:
    """Compare separately declared metadata; unknowns never count as matches."""
    if not isinstance(plan, AdapterPlan) or not isinstance(candidate, AdapterCandidate):
        raise ValueError("validated candidate and plan required")
    if not candidate.matches(plan):
        raise ValueError("candidate plan mismatch")
    _validate(base, BASE_SCHEMA, BASE_FIELDS, {
        "model_id": _identity, "revision_sha256": _digest,
        "context_capacity": lambda v: _integer(v, 1, 2**31 - 1),
        "methods": _methods,
    })
    _validate(adapter, ADAPTER_SCHEMA, ADAPTER_FIELDS, {
        "base_model": _identity, "base_revision_sha256": _digest,
        "artifact_sha256": _digest, "method": _method,
        "rank": lambda v: _integer(v, 1, 256),
        "alpha": lambda v: _integer(v, 1, 1024),
    })

    def status(value, predicate):
        if value is None:
            return "UNKNOWN"
        return "MATCH" if predicate(value) else "MISMATCH"

    checks = {
        "selected_model": status(base.get("model_id"), lambda v: v == plan.base_model),
        "selected_revision": status(base.get("revision_sha256"),
                                    lambda v: v == plan.base_revision_sha),
        "context_capacity": status(base.get("context_capacity"),
                                   lambda v: v >= plan.context_tokens),
        "declared_method_support": status(base.get("methods"), lambda v: plan.method.value in v),
        "adapter_base_model": status(adapter.get("base_model"), lambda v: v == plan.base_model),
        "adapter_base_revision": status(adapter.get("base_revision_sha256"),
                                        lambda v: v == plan.base_revision_sha),
        "adapter_artifact": status(adapter.get("artifact_sha256"),
                                   lambda v: v == candidate.adapter_sha),
        "adapter_method": status(adapter.get("method"), lambda v: v == plan.method.value),
        "adapter_rank": status(adapter.get("rank"), lambda v: v == plan.rank),
        "adapter_alpha": status(adapter.get("alpha"), lambda v: v == plan.alpha),
    }
    states = set(checks.values())
    overall = ("MISMATCH" if "MISMATCH" in states else
               "UNKNOWN" if "UNKNOWN" in states else "DECLARED_MATCH")
    return {
        "schema": "apex.adapter-compatibility.v1",
        "plan_sha256": plan.fingerprint,
        "artifact_sha256": candidate.adapter_sha,
        "checks": checks,
        "declared_compatibility": overall,
        "runtime_compatibility_verified": False,
        "activation_authorized": False,
    }
