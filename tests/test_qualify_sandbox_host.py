"""Tests for scripts/qualify_sandbox_host.py.

Pure parts (WSL markers, verdict, refusal without root) run everywhere. The
end-to-end receipt and the CPU counter-proof run only where the NAMESPACED
sandbox is really available, as the other sandbox integration tests do.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest

from apex.sandbox.detect import detect_capabilities
from apex.sandbox.linux_namespace import LinuxNamespaceSandbox

_SCRIPT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "qualify_sandbox_host.py"
)
_spec = importlib.util.spec_from_file_location("qualify_sandbox_host", _SCRIPT)
qsh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(qsh)

_SANDBOX = detect_capabilities()
_needs_sandbox = unittest.skipUnless(
    os.geteuid() == 0 and _SANDBOX.is_available,
    f"NAMESPACED sandbox not available here ({_SANDBOX.level.value})",
)


class TestWslMarkers(unittest.TestCase):
    def test_wsl2_kernel_is_recognised(self) -> None:
        m = qsh.wsl_markers(
            kernel_release="6.6.87.2-microsoft-standard-WSL2",
            proc_version="Linux version 6.6.87.2-microsoft-standard-WSL2",
            env={"WSL_DISTRO_NAME": "Ubuntu-24.04"},
            interop_present=True,
        )
        self.assertTrue(m["is_wsl2"])
        self.assertEqual(m["wsl_distro_name"], "Ubuntu-24.04")

    def test_github_runner_kernel_is_not_wsl2(self) -> None:
        m = qsh.wsl_markers(
            kernel_release="6.11.0-1018-azure",
            proc_version="Linux version 6.11.0-1018-azure",
            env={},
            interop_present=False,
        )
        self.assertFalse(m["is_wsl2"])

    def test_env_variable_alone_does_not_make_a_host_wsl2(self) -> None:
        m = qsh.wsl_markers(
            kernel_release="6.8.0-45-generic",
            proc_version=None,
            env={"WSL_DISTRO_NAME": "spoofed"},
            interop_present=False,
        )
        self.assertFalse(m["is_wsl2"])


class TestVerdict(unittest.TestCase):
    def _probe(self, passed: bool) -> dict:
        return {"name": "x", "passed": passed}

    def test_all_probes_passing_on_namespaced_is_qualified(self) -> None:
        self.assertEqual(qsh.verdict("namespaced", [self._probe(True)] * 3), "QUALIFIED")

    def test_one_failing_probe_is_not_qualified(self) -> None:
        self.assertEqual(
            qsh.verdict("namespaced", [self._probe(True), self._probe(False)]), "NOT_QUALIFIED"
        )

    def test_no_probe_run_is_never_qualified(self) -> None:
        self.assertEqual(qsh.verdict("namespaced", []), "NOT_QUALIFIED")

    def test_weaker_isolation_is_not_qualified_even_if_probes_pass(self) -> None:
        self.assertEqual(qsh.verdict("rlimit_only", [self._probe(True)]), "NOT_QUALIFIED")

    def test_environment_only_is_labelled_as_such(self) -> None:
        self.assertEqual(qsh.verdict("namespaced", None), "ENVIRONMENT_ONLY")


class TestProbeRequiresContainment(unittest.TestCase):
    def test_a_probe_whose_run_was_not_confirmed_contained_fails(self) -> None:
        executions: list[dict] = []

        def run() -> tuple[bool, dict]:
            executions.append({"containment_confirmed": False, "containment_error": "injected"})
            return True, {}

        probe = qsh._probe("x", "criterion met", run, executions)
        self.assertFalse(probe["passed"])
        self.assertFalse(probe["observed"]["containment_confirmed"])
        self.assertEqual(probe["observed"]["containment_errors"], ["injected"])

    def test_a_probe_that_ran_nothing_in_the_sandbox_fails(self) -> None:
        probe = qsh._probe("x", "criterion met", lambda: (True, {}), [])
        self.assertFalse(probe["passed"])

    def test_confirmed_runs_keep_the_probe_verdict(self) -> None:
        executions: list[dict] = []

        def run() -> tuple[bool, dict]:
            executions.append({"containment_confirmed": True})
            return True, {}

        self.assertTrue(qsh._probe("x", "criterion met", run, executions)["passed"])


class TestRefusalWithoutRoot(unittest.TestCase):
    def test_probes_are_refused_without_root_and_nothing_is_written(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "r.json")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                rc = qsh.main(["--output", out], euid=1000)
            self.assertEqual(rc, 2)
            self.assertFalse(os.path.exists(out))
            self.assertIn("never escalates", err.getvalue())

    def test_environment_only_needs_no_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "r.json")
            with contextlib.redirect_stderr(io.StringIO()):
                rc = qsh.main(["--environment-only", "--output", out], euid=1000)
            self.assertEqual(rc, 0)
            with open(out, encoding="utf-8") as fh:
                receipt = json.load(fh)
            self.assertEqual(receipt["verdict"], "ENVIRONMENT_ONLY")
            self.assertIsNone(receipt["probes"])
            self.assertEqual(receipt["environment"]["kernel_release"], os.uname().release)


@_needs_sandbox
class TestEndToEnd(unittest.TestCase):
    def test_receipt_is_qualified_on_a_namespaced_host(self) -> None:
        receipt = qsh.build_receipt(environment_only=False)
        names = [p["name"] for p in receipt["probes"]]
        self.assertEqual(
            names,
            [
                "privilege_drop",
                "root_readonly",
                "network_cut",
                "memory_limit",
                "pids_limit",
                "cpu_quota",
                "timeout_kill",
                "cgroup_cleanup",
            ],
        )
        self.assertEqual(receipt["failed_probes"], [], json.dumps(receipt["probes"], indent=1, default=str))
        self.assertEqual(receipt["verdict"], "QUALIFIED")
        self.assertEqual(
            receipt["detection"]["facts"]["cgroups_version"],
            qsh.detect_capabilities().facts["cgroups_version"],
        )

    def test_cpu_probe_discriminates_an_unthrottled_process(self) -> None:
        """Counter-proof: the same busy loop with a 4-core quota must exceed the
        ceiling, otherwise the cpu_quota probe could pass without any limit."""
        script = (
            "import time\nw0 = time.monotonic(); c0 = time.process_time()\n"
            "while time.monotonic() - w0 < 2.0:\n    pass\n"
            "print(time.process_time() - c0, time.monotonic() - w0)\n"
        )
        r = LinuxNamespaceSandbox().execute(
            qsh._spec("cpu-control", ("python3", "-c", script), cpu_cores=4.0, timeout_s=10)
        )
        cpu_s, wall_s = (float(x) for x in r.stdout.split()[:2])
        self.assertGreater(cpu_s / wall_s, qsh.CPU_SHARE_CEILING)


if __name__ == "__main__":
    unittest.main()
