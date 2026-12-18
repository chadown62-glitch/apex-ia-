"""Combine existing corpus checks with explicit caller-supplied memory estimates.

This is a non-executing inventory comparison, not a training launcher.
"""
from __future__ import annotations

from apex.adapter_manifest import AdapterPlan
from apex.corpus_preflight import verify_corpus
from apex.corpus_quality import CorpusSplit
from apex.qualification_receipt import hardware_available


def _budget(available, required, margin):
    if type(required) is not int or required <= 0 or type(margin) is not int or margin < 0:
        raise ValueError("positive estimate and nonnegative margin required")
    if available is None:
        return "UNKNOWN"
    return "WITHIN_SNAPSHOT" if required + margin <= available else "EXCEEDS_SNAPSHOT"


def preflight(plan: AdapterPlan, split: CorpusSplit, hardware: dict, *, gpu_index: int,
              ram_estimate_bytes: int, vram_estimate_bytes: int,
              ram_margin_bytes: int, vram_margin_bytes: int) -> dict:
    if type(gpu_index) is not int or gpu_index < 0:
        raise ValueError("select one GPU explicitly")
    corpus = verify_corpus(split, plan)
    ram, vram = hardware_available(hardware, gpu_index)
    ram_state = _budget(ram, ram_estimate_bytes, ram_margin_bytes)
    vram_state = _budget(vram, vram_estimate_bytes, vram_margin_bytes)
    return {"schema": "apex.adapter-preflight.v1", "plan_sha256": plan.fingerprint,
            "corpus_integrity": corpus["partition_integrity"],
            "selected_gpu_index": gpu_index,
            "ram": {"available_bytes": ram, "estimate_bytes": ram_estimate_bytes,
                    "margin_bytes": ram_margin_bytes, "status": ram_state},
            "vram": {"available_bytes": vram, "estimate_bytes": vram_estimate_bytes,
                     "margin_bytes": vram_margin_bytes, "status": vram_state},
            "within_declared_snapshot_budgets": ram_state == vram_state == "WITHIN_SNAPSHOT",
            "licences_verified": False, "semantic_leakage_verified": False,
            "training_authorized": False,
            "scope": "caller-estimated memory compared with declared availability, not actual training fit"}
