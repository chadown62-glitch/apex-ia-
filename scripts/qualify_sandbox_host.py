"""Qualify THIS host for APEX's NAMESPACED sandbox and write a JSON receipt.

Target: the owner's Windows + WSL2 machine (cgroup v2), see
`docs/WSL2_SANDBOX_QUALIFICATION.md`. Works on any Linux host; the receipt
records exactly which host was measured, so a GitHub runner rehearsal can
never be mistaken for a WSL2 result.

Guarantees, enforced by construction:
  - read-only with respect to the host: no package install, no download, no
    change to WSL/systemd/kernel configuration. The only writes are the
    sandbox's own transient cgroups (removed after each probe, leak-checked)
    and the optional `--output` file;
  - never escalates privileges: without root it refuses the probes (exit 2)
    and tells the operator to re-run it with sudo. `--environment-only`
    works without root;
  - every probe result is a measurement taken now on this host, never a
    default, a guess or a value copied from another machine.

Exit codes: 0 QUALIFIED, 1 NOT_QUALIFIED, 2 refused (not root) or usage error.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from typing import Any

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from apex.sandbox.detect import CGROUP_ROOT, V2_PARENT, detect_capabilities  # noqa: E402
from apex.sandbox.linux_namespace import LinuxNamespaceSandbox  # noqa: E402
from apex.sandbox.model import (  # noqa: E402
    ExecutionStatus,
    IsolationLevel,
    ResourceLimits,
    SandboxSpec,
)

ProbeOutcome = tuple[bool, dict[str, Any]]
SCHEMA_VERSION = 1
_GIT = shutil.which("git")
_V1_CONTROLLERS = ("cpu", "memory", "pids")
#: A single-threaded busy loop under `cpu_cores=0.5` must not get more than
#: this share of one CPU. 0.5 is the quota; the margin absorbs accounting
#: granularity (CFS period 100 ms) without accepting an unlimited process,
#: which measures ~1.0.
CPU_QUOTA_CORES = 0.5
CPU_SHARE_CEILING = 0.65


# -- environment ---------------------------------------------------------


def _read(path: str) -> str | None:
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read().strip()
    except OSError:
        return None


def _os_release(text: str | None) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in (text or "").splitlines():
        key, sep, value = line.partition("=")
        if sep:
            out[key.strip()] = value.strip().strip('"')
    return out


def wsl_markers(
    *, kernel_release: str, proc_version: str | None, env: dict[str, str], interop_present: bool
) -> dict[str, Any]:
    """Independent WSL signals, reported separately; `is_wsl2` needs the kernel
    release marker, the one signal WSL1 (no real Linux kernel) cannot fake."""
    release = kernel_release.lower()
    version = (proc_version or "").lower()
    return {
        "kernel_release_mentions_microsoft": "microsoft" in release,
        "kernel_release_mentions_wsl2": "wsl2" in release,
        "proc_version_mentions_microsoft": "microsoft" in version,
        "wsl_distro_name": env.get("WSL_DISTRO_NAME"),
        "wsl_interop_present": interop_present,
        "is_wsl2": "microsoft" in release and ("wsl2" in release or "standard" in release),
    }


def _cgroup_mounts(mounts_text: str | None) -> list[dict[str, str]]:
    rows = []
    for line in (mounts_text or "").splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[2] in ("cgroup", "cgroup2"):
            rows.append(
                {"mountpoint": parts[1], "fstype": parts[2], "options": parts[3] if len(parts) > 3 else ""}
            )
    return rows


def _git_sha() -> str | None:
    if _GIT is None:
        return None
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, absolute git path
            [_GIT, "-C", _REPO_ROOT, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=5
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.strip() or None


def _git_dirty() -> bool | None:
    if _GIT is None:
        return None
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, absolute git path
            [_GIT, "-C", _REPO_ROOT, "status", "--porcelain", "--untracked-files=no"],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return bool(proc.stdout.strip()) if proc.returncode == 0 else None


def _meminfo_total_kb(text: str | None) -> int | None:
    for line in (text or "").splitlines():
        if line.startswith("MemTotal:"):
            try:
                return int(line.split()[1])
            except (IndexError, ValueError):
                return None
    return None


def collect_environment() -> dict[str, Any]:
    release = platform.release()
    proc_version = _read("/proc/version")
    return {
        "kernel_release": release,
        "proc_version": proc_version,
        "wsl": wsl_markers(
            kernel_release=release,
            proc_version=proc_version,
            env=dict(os.environ),
            interop_present=os.path.exists("/proc/sys/fs/binfmt_misc/WSLInterop"),
        ),
        "os_release": {
            k: v
            for k, v in _os_release(_read("/etc/os-release")).items()
            if k in ("PRETTY_NAME", "ID", "VERSION_ID")
        },
        "pid1_comm": _read("/proc/1/comm"),
        "cgroup_mounts": _cgroup_mounts(_read("/proc/mounts")),
        "cgroup_root_controllers": _read(os.path.join(CGROUP_ROOT, "cgroup.controllers")),
        "cgroup_root_subtree_control": _read(os.path.join(CGROUP_ROOT, "cgroup.subtree_control")),
        "euid": os.geteuid(),
        "tools": {name: shutil.which(name) for name in ("unshare", "setpriv", "bash", "python3")},
        "cpu_count": os.cpu_count(),
        "mem_total_kb": _meminfo_total_kb(_read("/proc/meminfo")),
        "python": platform.python_version(),
        "apex_git_sha": _git_sha(),
        "apex_git_dirty": _git_dirty(),
    }


# -- probes --------------------------------------------------------------


def _limits(**overrides: Any) -> ResourceLimits:
    values: dict[str, Any] = {
        "cpu_cores": 1.0,
        "memory_mb": 64,
        "pids_limit": 16,
        "timeout_s": 8,
        "disk_mb": 16,
        "network": "none",
    }
    values.update(overrides)
    return ResourceLimits(**values)


def _spec(name: str, command: tuple[str, ...], **overrides: Any) -> SandboxSpec:
    return SandboxSpec(
        mission_id=f"qualify-{name}", clone_id="qualify", command=command, limits=_limits(**overrides)
    )


def apex_cgroup_dirs() -> list[str]:
    """Every APEX-owned cgroup currently present, both layouts."""
    found: list[str] = []
    for controller in _V1_CONTROLLERS:
        base = os.path.join(CGROUP_ROOT, controller)
        if os.path.isdir(base):
            found += [os.path.join(base, d) for d in os.listdir(base) if d.startswith("apex_")]
    if os.path.isdir(V2_PARENT):
        found += [os.path.join(V2_PARENT, d) for d in os.listdir(V2_PARENT) if d.startswith("apex_")]
    return sorted(found)


def _probe(
    name: str,
    expected: str,
    run: Callable[[], tuple[bool, dict[str, Any]]],
    executions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """`executions` collects the facts of every sandbox run made by `run`.
    A probe passes only if its own criterion holds AND every one of those
    runs was confirmed contained before the payload started."""
    started = time.perf_counter()
    if executions is not None:
        executions.clear()
    try:
        passed, observed = run()
    except Exception as exc:  # a probe that cannot run is a failed probe, never a skipped one
        passed, observed = False, {"error": f"{type(exc).__name__}: {exc}"}
    if executions is not None:
        confirmed = bool(executions) and all(
            e.get("containment_confirmed") is True and "containment_error" not in e for e in executions
        )
        observed = {**observed, "containment_confirmed": confirmed}
        errors = [e["containment_error"] for e in executions if "containment_error" in e]
        if errors:
            observed["containment_errors"] = errors
        passed = passed and confirmed
    return {
        "name": name,
        "expected": expected,
        "passed": bool(passed),
        "observed": observed,
        "duration_s": round(time.perf_counter() - started, 3),
    }


def run_probes(sandbox: LinuxNamespaceSandbox) -> list[dict[str, Any]]:
    executions: list[dict[str, Any]] = []

    def execute(spec: SandboxSpec) -> Any:
        result = sandbox.execute(spec)
        executions.append(dict(result.facts))
        return result

    def privilege_drop() -> ProbeOutcome:
        r = execute(_spec("uid", ("python3", "-c", "import os; print(os.getuid(), os.getgid())")))
        ids = r.stdout.split()
        return ids == ["65534", "65534"], {"status": r.status.value, "uid_gid": ids}

    def root_readonly() -> ProbeOutcome:
        r = execute(_spec("ro", ("bash", "-c", "touch /etc/apex_qualify_must_not_exist 2>&1; echo rc=$?")))
        created = os.path.exists("/etc/apex_qualify_must_not_exist")
        return (not created) and "rc=0" not in r.stdout, {
            "stdout": r.stdout.strip()[-200:],
            "host_file_created": created,
        }

    def network_cut() -> ProbeOutcome:
        script = (
            "import socket\ns = socket.socket(); s.settimeout(2)\n"
            "try:\n    s.connect(('1.1.1.1', 443)); print('LEAK')\n"
            "except OSError as e:\n    print('blocked', e)\n"
        )
        r = execute(_spec("net", ("python3", "-c", script)))
        return r.stdout.startswith("blocked"), {"stdout": r.stdout.strip()[-200:]}

    def memory_limit() -> ProbeOutcome:
        script = (
            "chunks = []\nfor i in range(2000):\n    b = bytearray(1024 * 1024)\n"
            "    for j in range(0, len(b), 4096):\n        b[j] = 1\n    chunks.append(b)\n"
            "print('should not print')\n"
        )
        r = execute(_spec("mem", ("python3", "-c", script), memory_mb=32, timeout_s=15))
        peak = r.memory_peak_mb.value
        ok = r.status is ExecutionStatus.OOM_KILLED and "should not print" not in r.stdout
        return ok, {
            "status": r.status.value,
            "limit_mb": 32,
            "memory_peak_mb": peak,
            "memory_peak_status": r.memory_peak_mb.status.value,
        }

    def pids_limit() -> ProbeOutcome:
        script = (
            "import os, time\nkids = []\nfor i in range(30):\n    try:\n        pid = os.fork()\n"
            "        if pid == 0:\n            time.sleep(1.5); os._exit(0)\n        kids.append(pid)\n"
            "    except OSError:\n        pass\nprint('forked', len(kids))\ntime.sleep(1.0)\n"
        )
        r = execute(_spec("pids", ("python3", "-c", script), pids_limit=5, timeout_s=10))
        try:
            forked = int(r.stdout.split()[1])
        except (IndexError, ValueError):
            forked = None
        peak = r.pids_peak.value
        ok = forked is not None and forked < 30 and peak is not None and peak <= 5
        return ok, {
            "status": r.status.value,
            "limit": 5,
            "forks_attempted": 30,
            "forks_succeeded": forked,
            "pids_peak": peak,
        }

    def cpu_quota() -> ProbeOutcome:
        script = (
            "import time\nw0 = time.monotonic(); c0 = time.process_time()\n"
            "while time.monotonic() - w0 < 3.0:\n    pass\n"
            "print(time.process_time() - c0, time.monotonic() - w0)\n"
        )
        r = execute(_spec("cpu", ("python3", "-c", script), cpu_cores=CPU_QUOTA_CORES, timeout_s=15))
        cpu_s: float | None = None
        wall_s: float | None = None
        share: float | None = None
        try:
            cpu_s, wall_s = (float(x) for x in r.stdout.split()[:2])
            share = round(cpu_s / wall_s, 3)
        except (ValueError, ZeroDivisionError):
            pass
        ok = share is not None and share <= CPU_SHARE_CEILING
        return ok, {
            "status": r.status.value,
            "quota_cores": CPU_QUOTA_CORES,
            "ceiling": CPU_SHARE_CEILING,
            "cpu_s": cpu_s,
            "wall_s": wall_s,
            "measured_share": share,
        }

    def timeout_kill() -> ProbeOutcome:
        r = execute(_spec("timeout", ("python3", "-c", "import time; time.sleep(30)"), timeout_s=2))
        elapsed = r.elapsed_s.value
        return r.status is ExecutionStatus.TIMEOUT and elapsed is not None and elapsed < 6, {
            "status": r.status.value,
            "timeout_s": 2,
            "elapsed_s": elapsed,
        }

    baseline = apex_cgroup_dirs()
    probes = [
        _probe("privilege_drop", "uid/gid 65534 inside the sandbox", privilege_drop, executions),
        _probe(
            "root_readonly", "write to /etc fails, nothing created on the host", root_readonly, executions
        ),
        _probe("network_cut", "outbound TCP connect fails", network_cut, executions),
        _probe(
            "memory_limit", "allocation past 32 MiB is OOM-killed by the kernel", memory_limit, executions
        ),
        _probe("pids_limit", "fewer than 30 forks succeed and pids peak <= 5", pids_limit, executions),
        _probe(
            "cpu_quota",
            f"busy loop gets <= {CPU_SHARE_CEILING} of a CPU under a {CPU_QUOTA_CORES} quota",
            cpu_quota,
            executions,
        ),
        _probe("timeout_kill", "a 30 s sleep is killed at the 2 s timeout", timeout_kill, executions),
    ]
    leaked = sorted(set(apex_cgroup_dirs()) - set(baseline))
    probes.append(
        {
            "name": "cgroup_cleanup",
            "expected": "no APEX cgroup left behind by the probes",
            "passed": not leaked,
            "observed": {"leaked": leaked, "preexisting": baseline},
            "duration_s": 0.0,
        }
    )
    return probes


# -- receipt -------------------------------------------------------------


def verdict(level: str, probes: list[dict[str, Any]] | None) -> str:
    if probes is None:
        return "ENVIRONMENT_ONLY"
    if level != IsolationLevel.NAMESPACED.value or not probes:
        return "NOT_QUALIFIED"
    return "QUALIFIED" if all(p["passed"] for p in probes) else "NOT_QUALIFIED"


def build_receipt(*, environment_only: bool) -> dict[str, Any]:
    environment = collect_environment()
    report = detect_capabilities()
    detection = {
        "level": report.level.value,
        "namespaces": report.namespaces_available,
        "cgroups": report.cgroups_available,
        "privilege_drop": report.privilege_drop_available,
        "network_isolation": report.network_isolation_available,
        "docker_daemon_reachable": report.docker_daemon_reachable,
        "seccomp": report.seccomp_available,
        "detail": report.detail,
        "facts": report.facts,
    }
    probes = None
    if not environment_only and report.is_available:
        probes = run_probes(LinuxNamespaceSandbox(capability_report=report))
    elif not environment_only:
        probes = []
    return {
        "schema_version": SCHEMA_VERSION,
        "tool": "scripts/qualify_sandbox_host.py",
        "generated_at_utc": _dt.datetime.now(_dt.UTC).isoformat(timespec="seconds"),
        "scope": "this host, at this instant; says nothing about any other machine",
        "environment": environment,
        "detection": detection,
        "probes": probes,
        "failed_probes": [p["name"] for p in probes or [] if not p["passed"]],
        "verdict": verdict(report.level.value, probes),
    }


def main(argv: list[str] | None = None, *, euid: int | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--output", help="write the JSON receipt to this file (default: stdout)")
    parser.add_argument(
        "--environment-only",
        action="store_true",
        help="record environment and detection only; no sandbox probe, no root needed",
    )
    args = parser.parse_args(argv)

    if not args.environment_only and (os.geteuid() if euid is None else euid) != 0:
        print(
            "refused: the sandbox probes need root (namespaces, cgroups, privilege drop).\n"
            "This script never escalates by itself. Re-run it explicitly, e.g.:\n"
            '  sudo -E env "PATH=$PATH" "$(command -v python)" scripts/qualify_sandbox_host.py '
            "--output qualification.json\n"
            "or use --environment-only to record the environment without root.",
            file=sys.stderr,
        )
        return 2

    receipt = build_receipt(environment_only=args.environment_only)
    text = json.dumps(receipt, indent=2, sort_keys=True, default=str)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    else:
        print(text)
    print(
        f"verdict: {receipt['verdict']}"
        + (f" (failed: {', '.join(receipt['failed_probes'])})" if receipt["failed_probes"] else ""),
        file=sys.stderr,
    )
    return {"QUALIFIED": 0, "ENVIRONMENT_ONLY": 0}.get(receipt["verdict"], 1)


if __name__ == "__main__":
    raise SystemExit(main())
