# Full-suite stabilization: sandbox isolation on cgroup v2 hosts

Date: 2026-12-18. Owner: Claude. Coordination: issue #38. Base: PR #36 head `8671fdc`.

## Problem

The official full discovery (`python -m unittest discover -s tests -t . -v`) failed on GitHub-hosted
Linux with 65 failure/error identities, identical on the PR base and the candidate (E115).

## Diagnosis (MEASURED)

| Step | Environment | Result |
|---|---|---|
| Hosted log, run 50268422575 (`f6a75a9`) | unprivileged `runner`, cgroup v2 | 1,263 run — 31 failures, 34 errors, 78 skipped |
| Same command, Claude container (`8671fdc`) | root, cgroup v1 | 1,269 run — all 65 hosted identities pass |
| Experiment, run 50300993083 (`b98b922`) | root via `sudo`, cgroup v2 | 1,269 run — 28 failures, 34 errors, 78 skipped |
| This fix, run 50301831974 (`9e19996`) | root via `sudo`, cgroup v2 | **1,270 run — OK, 78 skipped** |

All 65 identities were tests that require the mandatory NAMESPACED sandbox (namespaces, cgroups, real
privilege drop, network cut) or depend on a real sandboxed run. Two causes stacked:

1. **Privileges (environment).** Unprivileged, `unshare` is refused (`Operation not permitted`), so isolation
   is correctly reported unavailable. The capability must be provided, not skipped: run the job as root.
2. **cgroup v2 (product defect).** `apex/sandbox` only drove cgroup v1 controllers
   (`/sys/fs/cgroup/{cpu,memory,pids}`). On cgroup v2 hosts (GitHub runners, Ubuntu 22.04+, recent WSL2) it
   fell back to `rlimit_only` even as root, and every mission refused to run.

A third, minor issue: `test_docker_daemon_is_honestly_reported_unreachable` asserted a fixed machine state
(daemon absent), which is false on GitHub runners.

## Changes

- `apex/sandbox/detect.py`: `cgroup_layout()` reads the real layout; v2 is checked by creating a cgroup under a
  dedicated `/sys/fs/cgroup/apex` parent (cpu/memory/pids delegated via `cgroup.subtree_control`), writing a
  limit per controller and removing it. Facts: `cgroups`, `cgroups_version`, `cgroups_per_controller`.
- `apex/sandbox/linux_namespace.py`: on v2, one cgroup carries `cpu.max`, `memory.max`, `memory.swap.max = 0`
  and `pids.max`; peaks and limit hits come from `memory.peak`, `memory.events` and `pids.events`. Self-assignment,
  straggler kill and cleanup are shared with v1. **v1 behaviour is unchanged.**
- Tests: the cgroup check and the leak counters follow the host layout (on v2 the old v1-only counters would
  have counted nothing and passed vacuously); the CPU quota test reads `cpu.max` on v2; the docker tests compare
  with an independent `GET /_ping` on the daemon socket. No test was skipped, removed or relaxed.
- `.github/workflows/full-suite-isolation.yml`: the official command run as root on a cgroup v2 runner.

## Evidence

- Local, cgroup v1, root: sandbox, scheduler, agents runtime and eval-runner suites — 96 run, OK (2 skipped).
- Hosted, cgroup v2, root: full discovery — 1,270 run, OK, 78 skipped (same skip count as base).

## Containment acceptance gates (review of 2026-12-18, #38)

ChatGPT's review of this PR asked for the following before integration. Each item maps to code and to a
deterministic test in `tests/test_sandbox_containment.py`. Fault-injection tests need a host where the
NAMESPACED sandbox is available and are skipped elsewhere.

| Requirement | Implementation | Negative-path test |
|---|---|---|
| Mandatory resource controls confirmed **before** payload execution | Every cpu/memory/pids limit write is mandatory (`_write_limit` raises) and is **read back** (`_verify_limits`). Any refusal or mismatch returns `FAILED` with `payload_started=False`; `Popen` is never called | write refused; value clamped on read-back |
| Swap cannot bypass the memory limit | If swap is active, a swap bound is mandatory: `memory.swap.max = 0` on v2, `memory.memsw.limit_in_bytes` equal to the memory limit on v1. Without one, the run is refused | active swap, no swap bound |
| Placement confirmed before payload execution | The wrapper's self-assignment is mandatory (`\|\| exit 125`, previously `\|\| true`) and is checked against `/proc/self/cgroup` (`placement_patterns`, mount-root aware). Only after that, and after the read-only remount, does it print a per-run nonce marker immediately before `exec`. No marker means `FAILED` and "containment not confirmed" | placement not seen; unknown cgroup mount; a payload exiting 125 itself; a payload printing a fake marker |
| Setup/cleanup failures surfaced, never a false SUCCESS | `_cleanup_cgroups` returns its errors, with a bounded retry for a just-killed process. A leak turns SUCCESS into FAILED, with `containment_cleanup_errors` | `rmdir` refused |
| Capability report describes host-side effects | `facts["host_side_effects"]` has three lists: `persistent_created_now` (v2 controller delegation and creation of `/sys/fs/cgroup/apex`, never undone), `persistent_in_place` and `transient` (probe cgroups and processes). Persistent effects are also appended to `detail` | fake v2 tree: three effects on the first call, none on the idempotent second call |
| Compatibility of renamed fields | The historical keys `cgroups_v1` and `cgroups_v1_per_controller` are restored with their original meaning on v1, and are `None` on v2, where the v1 probe is not run | key presence and equality on v1 |

On v1 the OOM verdict also reads `memory.oom_control` (`oom_kill`). With the swap bound in place, this
container's kernel reports the kill there while `memory.failcnt` stays at 0.

Privileged CI: `full-suite-isolation.yml` runs only on `push` to this branch and on manual dispatch, on a
disposable GitHub-hosted runner, with `permissions: contents: read` and no secrets. Ordinary PR jobs are not
given privileges. The earlier proposal to run `readiness.yml` discovery as root is withdrawn in favour of a
separate, opt-in privileged job, to be decided by the integrator.

## Not covered / remaining

- Unprivileged execution still (correctly) refuses missions: isolation needs root or a delegated cgroup subtree.
  Rootless delegation is not implemented.
- Which privileged job, if any, is added to shared CI is the integrator's decision (see above). `readiness.yml`
  is not edited here.
- Not validated on the user's Windows/WSL2 machine. WSL2 with cgroup v2 is the expected beneficiary.
- Locally, 4 `tests.test_launcher` failures appear only in Claude's own container (its `rm` is a session wrapper
  that the fixture cannot symlink); they pass with the real `/usr/bin/rm` and do not occur on GitHub.
