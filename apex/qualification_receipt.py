"""Offline local-test receipt combining a smoke-test report and hardware report.

Labels are declared, not an authenticated build or environment attestation.
A review-ready receipt does not qualify any production feature.
"""
from __future__ import annotations

import hashlib
import json

from apex.acceptance_comparison import _validate
from apex.qualification_register import Scope


def _sha(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _measurement(memory: dict, key: str) -> int | None:
    reading = memory.get(key)
    if not isinstance(reading, dict) or reading.get("status") != "real":
        return None
    value = reading.get("value")
    return value if type(value) is int and value >= 0 else None


def hardware_available(report: dict, gpu_index: int | None = None) -> tuple[int | None, int | None]:
    """Declared available RAM and selected GPU memory; never sum devices."""
    if not isinstance(report, dict) or report.get("schema") != "apex.hardware-snapshot.v1":
        raise ValueError("invalid hardware snapshot")
    ram = report.get("ram")
    if not isinstance(ram, dict):
        raise ValueError("RAM measurement required")
    total, available = _measurement(ram, "total_bytes"), _measurement(ram, "available_bytes")
    available = available if total is not None and total > 0 and available is not None and available <= total else None
    if gpu_index is None:
        return available, None
    if type(gpu_index) is not int or gpu_index < 0:
        raise ValueError("explicit nonnegative GPU index required")
    gpu = report.get("nvidia_devices")
    if not isinstance(gpu, dict) or gpu.get("status") != "real" or not isinstance(gpu.get("value"), list):
        return available, None
    found = [row for row in gpu["value"] if isinstance(row, dict) and type(row.get("index")) is int
             and row["index"] == gpu_index]
    if len(found) != 1:
        return available, None
    total, free = _measurement(found[0], "total_bytes"), _measurement(found[0], "available_bytes")
    return available, free if total is not None and total > 0 and free is not None and free <= total else None


def make_receipt(scope: Scope, acceptance: dict, hardware: dict, *, gpu_index: int | None = None) -> dict:
    if not isinstance(scope, Scope):
        raise ValueError("declared scope required")
    outcomes = _validate(acceptance)
    if acceptance["model"] != scope.model:
        raise ValueError("model labels differ")
    ram, vram = hardware_available(hardware, gpu_index)
    accepted = all(item.score == 100 for item in outcomes)
    return {"schema": "apex.qualification-receipt.v1",
            "scope": {"build": scope.build, "environment": scope.environment, "model": scope.model},
            "acceptance_sha256": _sha(acceptance), "hardware_sha256": _sha(hardware),
            "smoke_tests_pass": accepted, "ram_available_bytes": ram,
            "selected_gpu_index": gpu_index, "vram_available_bytes": vram,
            "ready_for_manual_review": accepted and ram is not None and (gpu_index is None or vram is not None),
            "production_qualified": False,
            "note": "declared reports, not attested build, hardware or model identity; availability is not fit"}
