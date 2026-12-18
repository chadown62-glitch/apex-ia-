"""Containment acceptance gates (#38, review of PR #39).

Each negative path injects ONE deterministic fault into a real
`LinuxNamespaceSandbox` run and proves three things:
  1. the result is never SUCCESS;
  2. the failure is surfaced (`error_detail` and `facts["containment_error"]`);
  3. when the fault happens before launch, the payload never ran.

The payload is `echo PAYLOAD_RAN`, so "never ran" is checked on stdout, and
for setup faults also by asserting that `subprocess.Popen` was never called.
"""

from __future__ import annotations

import os
import unittest
from unittest import mock

from apex.sandbox import detect as detect_mod
from apex.sandbox import linux_namespace as ln
from apex.sandbox.detect import CGROUP_ROOT, V2_PARENT, detect_capabilities
from apex.sandbox.linux_namespace import ContainmentSetupError, LinuxNamespaceSandbox, placement_patterns
from apex.sandbox.model import ExecutionStatus, ResourceLimits, SandboxSpec

_REPORT = detect_capabilities()
_needs_sandbox = unittest.skipUnless(
    _REPORT.is_available, f"NAMESPACED sandbox not available here ({_REPORT.level.value})"
)
_PAYLOAD = ("bash", "-c", "echo PAYLOAD_RAN")


def _spec(command: tuple[str, ...] = _PAYLOAD, **overrides) -> SandboxSpec:
    limits = {"cpu_cores": 1.0, "memory_mb": 64, "pids_limit": 16, "timeout_s": 6, "disk_mb": 16,
              "network": "none"}
    limits.update(overrides)
    return SandboxSpec(mission_id="m", clone_id="c", command=command, limits=ResourceLimits(**limits))


def _apex_cgroups() -> set[str]:
    found: set[str] = set()
    for controller in ("cpu", "memory", "pids"):
        base = os.path.join(CGROUP_ROOT, controller)
        if os.path.isdir(base):
            found |= {os.path.join(base, d) for d in os.listdir(base) if d.startswith("apex_")}
    if os.path.isdir(V2_PARENT):
        found |= {os.path.join(V2_PARENT, d) for d in os.listdir(V2_PARENT) if d.startswith("apex_")}
    return found


class _SandboxCase(unittest.TestCase):
    def setUp(self) -> None:
        self.sandbox = LinuxNamespaceSandbox(capability_report=_REPORT)
        self.before = _apex_cgroups()

    def tearDown(self) -> None:
        for path in _apex_cgroups() - self.before:  # never leave an injected leak behind
            os.rmdir(path)

    def assertRefusedBeforeLaunch(self, result, reason_fragment: str) -> None:
        self.assertIs(result.status, ExecutionStatus.FAILED)
        self.assertNotIn("PAYLOAD_RAN", result.stdout)
        self.assertIs(result.facts["containment_confirmed"], False)
        self.assertIs(result.facts["payload_started"], False)
        self.assertIn(reason_fragment, result.facts["containment_error"])
        self.assertEqual(result.error_detail, result.facts["containment_error"])
        self.assertEqual(_apex_cgroups(), self.before, "a refused run must not leak cgroups")


@_needs_sandbox
class TestRefusalWhenMandatoryControlsAreUnavailable(_SandboxCase):
    def test_a_limit_the_kernel_refuses_to_write_refuses_the_run(self) -> None:
        real = LinuxNamespaceSandbox._write_limit

        def refuse_memory(sandbox, path, filename, value):
            if filename in ("memory.limit_in_bytes", "memory.max"):
                raise ContainmentSetupError(f"injected: {filename} refused")
            return real(sandbox, path, filename, value)

        with mock.patch.object(LinuxNamespaceSandbox, "_write_limit", refuse_memory), \
                mock.patch.object(ln.subprocess, "Popen", side_effect=AssertionError("payload launched")):
            result = self.sandbox.execute(_spec())
        self.assertRefusedBeforeLaunch(result, "injected")

    def test_a_limit_that_reads_back_differently_refuses_the_run(self) -> None:
        """Models a kernel that accepts a write but clamps the value."""
        real = LinuxNamespaceSandbox._write_limit

        def clamp_pids(sandbox, path, filename, value):
            return real(sandbox, path, filename, "3" if filename == "pids.max" else value)

        with mock.patch.object(LinuxNamespaceSandbox, "_write_limit", clamp_pids), \
                mock.patch.object(ln.subprocess, "Popen", side_effect=AssertionError("payload launched")):
            result = self.sandbox.execute(_spec(pids_limit=16))
        self.assertRefusedBeforeLaunch(result, "pids.max relu '3', attendu '16'")

    def test_active_swap_without_a_swap_bound_refuses_the_run(self) -> None:
        real_exists = os.path.exists

        def no_swap_file(path):
            if path.endswith(("memory.swap.max", "memory.memsw.limit_in_bytes")):
                return False
            return real_exists(path)

        with mock.patch.object(ln, "_swap_active", return_value=True), \
                mock.patch.object(ln.os.path, "exists", side_effect=no_swap_file), \
                mock.patch.object(ln.subprocess, "Popen", side_effect=AssertionError("payload launched")):
            result = self.sandbox.execute(_spec())
        self.assertRefusedBeforeLaunch(result, "swap actif")

    def test_an_unknown_cgroup_mount_refuses_the_run(self) -> None:
        with mock.patch.object(ln, "_cgroup_mount_for", return_value=None), \
                mock.patch.object(ln.subprocess, "Popen", side_effect=AssertionError("payload launched")):
            result = self.sandbox.execute(_spec())
        self.assertRefusedBeforeLaunch(result, "montage cgroup introuvable")

    def test_placement_not_seen_in_proc_self_cgroup_stops_before_the_payload(self) -> None:
        """The wrapper runs, but /proc/self/cgroup never matches: it must exit
        before `exec`, so the payload's own output can never appear."""
        with mock.patch.object(ln, "placement_patterns", return_value=["^0::/apex/never_this_cgroup$"]):
            result = self.sandbox.execute(_spec())
        self.assertIs(result.status, ExecutionStatus.FAILED)
        self.assertNotIn("PAYLOAD_RAN", result.stdout)
        self.assertIs(result.facts["containment_confirmed"], False)
        self.assertEqual(result.exit_code.value, ln._PLACEMENT_FAILED_EXIT)
        self.assertIn("non confirmé", result.error_detail)
        self.assertEqual(_apex_cgroups(), self.before)

    def test_a_payload_exiting_125_itself_is_not_mistaken_for_a_placement_failure(self) -> None:
        result = self.sandbox.execute(_spec(("bash", "-c", "echo PAYLOAD_RAN; exit 125")))
        self.assertIn("PAYLOAD_RAN", result.stdout)
        self.assertIs(result.facts["containment_confirmed"], True)
        self.assertNotIn("containment_error", result.facts)


@_needs_sandbox
class TestCleanupFailureIsSurfaced(_SandboxCase):
    def test_a_cgroup_that_cannot_be_removed_prevents_success(self) -> None:
        real_rmdir = os.rmdir

        def refuse_rmdir(path, *args, **kwargs):
            name = os.path.basename(path)
            if name.startswith("apex_") and not name.startswith("apex_detect"):
                raise OSError(16, "injected: Device or resource busy")
            return real_rmdir(path, *args, **kwargs)

        with mock.patch.object(ln.os, "rmdir", side_effect=refuse_rmdir), \
                mock.patch.object(ln.time, "sleep"):
            result = self.sandbox.execute(_spec())
        self.assertIn("PAYLOAD_RAN", result.stdout)  # the payload did run, contained
        self.assertIs(result.status, ExecutionStatus.FAILED, "a leaked cgroup must never report SUCCESS")
        self.assertIn("nettoyage du confinement incomplet", result.error_detail)
        self.assertTrue(result.facts["containment_cleanup_errors"])


@_needs_sandbox
class TestPositivePathStaysClean(_SandboxCase):
    def test_success_is_confirmed_and_the_marker_never_leaks_into_stderr(self) -> None:
        result = self.sandbox.execute(_spec(("bash", "-c", "echo PAYLOAD_RAN; echo err 1>&2")))
        self.assertIs(result.status, ExecutionStatus.SUCCESS)
        self.assertIs(result.facts["containment_confirmed"], True)
        self.assertNotIn("APEX_CONTAINMENT_OK", result.stderr)
        self.assertEqual(result.stderr, "err\n")

    def test_a_payload_cannot_forge_confirmation_by_printing_a_marker(self) -> None:
        result = self.sandbox.execute(
            _spec(("bash", "-c", "echo APEX_CONTAINMENT_OK 0000 1>&2; echo PAYLOAD_RAN"))
        )
        self.assertIn("APEX_CONTAINMENT_OK 0000", result.stderr)  # its own output, kept verbatim
        self.assertIs(result.facts["containment_confirmed"], True)  # confirmed by the wrapper's nonce


class TestPlacementPatterns(unittest.TestCase):
    def test_v1_and_v2_patterns_match_real_proc_cgroup_lines(self) -> None:
        import re

        mounts = {
            "/sys/fs/cgroup/cpu/apex_x": ("/sys/fs/cgroup/cpu", "/"),
            "/sys/fs/cgroup/apex/apex_x": ("/sys/fs/cgroup", "/"),
        }
        with mock.patch.object(ln, "_cgroup_mount_for", side_effect=lambda p: mounts[p]):
            v1, = placement_patterns({"cpu": "/sys/fs/cgroup/cpu/apex_x"})
            v2, = placement_patterns({"unified": "/sys/fs/cgroup/apex/apex_x"})
        self.assertRegex("1:cpu:/apex_x", v1)
        self.assertRegex("4:cpu,cpuacct:/apex_x", v1)
        self.assertNotRegex("1:cpu:/", v1)
        self.assertNotRegex("1:cpu://apex_x", v1)
        self.assertRegex("0::/apex/apex_x", v2)
        self.assertIsNone(re.search(v2, "0::/apex/apex_x_other"))

    def test_mount_root_is_prefixed_under_a_cgroup_namespace(self) -> None:
        with mock.patch.object(ln, "_cgroup_mount_for", return_value=("/sys/fs/cgroup", "/user.slice")):
            pattern, = placement_patterns({"unified": "/sys/fs/cgroup/apex/apex_x"})
        self.assertRegex("0::/user.slice/apex/apex_x", pattern)


class TestCapabilityReportCompatibilityAndEffects(unittest.TestCase):
    def test_historical_fact_keys_are_still_present(self) -> None:
        facts = _REPORT.facts
        for key in ("cgroups_v1", "cgroups_v1_per_controller", "cgroups", "cgroups_version",
                    "cgroups_per_controller"):
            self.assertIn(key, facts)
        if facts["cgroups_version"] == "v1":
            self.assertEqual(facts["cgroups_v1"], facts["cgroups"])
            self.assertEqual(facts["cgroups_v1_per_controller"], facts["cgroups_per_controller"])
        else:
            self.assertIsNone(facts["cgroups_v1"])

    def test_host_side_effects_are_declared(self) -> None:
        effects = _REPORT.facts["host_side_effects"]
        self.assertEqual(set(effects), {"persistent_created_now", "persistent_in_place", "transient"})
        self.assertTrue(effects["transient"])
        if _REPORT.facts["cgroups_version"] == "v1":
            self.assertEqual(effects["persistent_created_now"], [])
            self.assertEqual(effects["persistent_in_place"], [])

    def test_v2_parent_creation_is_reported_as_a_persistent_effect(self) -> None:
        """Deterministic, on a fake cgroup v2 tree in a temp dir."""
        import tempfile

        with tempfile.TemporaryDirectory() as root:
            with open(os.path.join(root, "cgroup.subtree_control"), "w") as fh:
                fh.write("cpu")
            parent = os.path.join(root, "apex")

            real_makedirs = os.makedirs

            def makedirs_with_control(path, *a, **kw):
                real_makedirs(path, *a, **kw)
                with open(os.path.join(path, "cgroup.subtree_control"), "w") as fh:
                    fh.write("")

            with mock.patch.object(detect_mod, "CGROUP_ROOT", root), \
                    mock.patch.object(detect_mod, "V2_PARENT", parent), \
                    mock.patch.object(detect_mod.os, "makedirs", side_effect=makedirs_with_control):
                path, effects = detect_mod.ensure_v2_parent_with_effects()
                # A plain file keeps what was written ("+memory +pids"); the
                # kernel would expose the resulting set. Emulate that state.
                for control in (os.path.join(root, "cgroup.subtree_control"),
                                os.path.join(parent, "cgroup.subtree_control")):
                    with open(control, "w") as fh:
                        fh.write("cpu memory pids")
                _, again = detect_mod.ensure_v2_parent_with_effects()
        self.assertEqual(path, parent)
        self.assertEqual(len(effects), 3, effects)
        self.assertIn("+memory +pids", effects[0])
        self.assertIn("créé", effects[1])
        self.assertEqual(again, [], "an idempotent second call has no new effect")


if __name__ == "__main__":
    unittest.main()
