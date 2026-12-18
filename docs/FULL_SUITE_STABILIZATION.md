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

## Not covered / remaining

- Unprivileged execution still (correctly) refuses missions: isolation needs root or a delegated cgroup subtree.
  Rootless delegation is not implemented.
- The definitive CI change belongs in `.github/workflows/readiness.yml` (ChatGPT's path, PR #36): run the
  full-discovery jobs as root. Proposed in issue #38; not edited here.
- Not validated on the user's Windows/WSL2 machine. WSL2 with cgroup v2 is the expected beneficiary.
- Locally, 4 `tests.test_launcher` failures appear only in Claude's own container (its `rm` is a session wrapper
  that the fixture cannot symlink); they pass with the real `/usr/bin/rm` and do not occur on GitHub.
