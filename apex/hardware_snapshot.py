"""Read-only local hardware inventory. No model is loaded or trained."""
from __future__ import annotations

import ctypes
import os
import platform
import shutil
import subprocess
from pathlib import Path

from apex.obs.status import Measurement

_MIB = 1024 * 1024


def _positive_int(value):
    return type(value) is int and value > 0


def _memory(total, available):
    if not _positive_int(total) or type(available) is not int or not 0 <= available <= total:
        return {"total_bytes": Measurement.unknown().to_dict(),
                "available_bytes": Measurement.unknown().to_dict()}
    return {"total_bytes": Measurement.real(total).to_dict(),
            "available_bytes": Measurement.real(available).to_dict()}


def _linux_memory(text: str):
    values = {}
    for line in text.splitlines():
        key, sep, rest = line.partition(":")
        if sep and key in ("MemTotal", "MemAvailable"):
            fields = rest.split()
            if key in values or len(fields) != 2 or fields[1] != "kB" or not fields[0].isascii() or not fields[0].isdigit():
                raise ValueError("invalid meminfo")
            values[key] = int(fields[0]) * 1024
    return _memory(values.get("MemTotal"), values.get("MemAvailable"))


def _windows_memory():
    class MemoryStatus(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (key, ctypes.c_ulonglong) for key in ("total_phys", "avail_phys", "total_page",
            "avail_page", "total_virtual", "avail_virtual", "avail_extended")
        ]
    state = MemoryStatus()
    state.length = ctypes.sizeof(state)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(state)):
        return _memory(None, None)
    return _memory(state.total_phys, state.avail_phys)


def _parse_nvidia(text: str) -> list:
    """Parse only the fixed query's index, total MiB and free MiB fields."""
    devices = []
    seen = set()
    for line in text.splitlines():
        fields = [part.strip() for part in line.split(",")]
        if len(fields) != 3 or any(not f.isascii() or not f.isdigit() or len(f) > 10 for f in fields):
            raise ValueError("invalid NVIDIA inventory")
        index, total, free = map(int, fields)
        if index in seen or not 0 <= free <= total or total <= 0 or len(devices) >= 128:
            raise ValueError("invalid NVIDIA memory")
        seen.add(index)
        devices.append({"index": index, **_memory(total * _MIB, free * _MIB)})
    if not devices:
        raise ValueError("empty NVIDIA inventory")
    return sorted(devices, key=lambda row: row["index"])


def _nvidia_inventory():
    executable = shutil.which("nvidia-smi")
    if executable is None:
        return None
    try:
        result = subprocess.run(
            [executable, "--query-gpu=index,memory.total,memory.free", "--format=csv,noheader,nounits"],
            shell=False, stdin=subprocess.DEVNULL, capture_output=True, timeout=5,
            text=True, check=True,
        )
        return _parse_nvidia(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def snapshot(*, include_nvidia: bool = False) -> dict:
    """Host-visible values only; not process allocation or container limits."""
    system = platform.system()
    memory = _memory(None, None)
    try:
        if system == "Linux":
            with Path("/proc/meminfo").open(encoding="ascii") as stream:
                memory = _linux_memory(stream.read(65536))
        elif system == "Windows":
            memory = _windows_memory()
    except (OSError, ValueError, AttributeError, ctypes.ArgumentError):
        pass
    count = os.cpu_count()
    gpu = _nvidia_inventory() if include_nvidia else None
    return {
        "schema": "apex.hardware-snapshot.v1",
        "platform": system,
        "logical_cpu_count": (Measurement.real(count) if _positive_int(count) else Measurement.unknown()).to_dict(),
        "ram": memory,
        "nvidia_devices": (Measurement.real(gpu) if gpu is not None else Measurement.unknown()).to_dict(),
        "scope": "host-visible instantaneous inventory; not process peaks or container allocation limits",
    }


def assess_budget(memory: dict, *, required_bytes: int, margin_bytes: int) -> str:
    """Compare an explicitly supplied estimate to a snapshot; no fit guarantee."""
    if not _positive_int(required_bytes) or type(margin_bytes) is not int or margin_bytes < 0:
        raise ValueError("invalid budget")
    available = memory.get("available_bytes")
    if not isinstance(available, dict) or available.get("status") != "real":
        return "UNKNOWN"
    value = available.get("value")
    if type(value) is not int or value < 0:
        return "UNKNOWN"
    return "WITHIN_SNAPSHOT" if required_bytes + margin_bytes <= value else "EXCEEDS_SNAPSHOT"
