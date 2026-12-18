# WSL2 / cgroup v2 sandbox qualification

Status: **procedure ready, target not yet measured.** No claim is made that
APEX's sandbox works on the owner's WSL2 machine until the receipt described
below has been produced on that machine and reviewed.

Coordination: issue #38 (mission approved in comment 7841577912). Depends on
PR #39 (cgroup v2 support in `apex/sandbox`), and this branch is based on that PR's head.

## 1. Purpose

`apex.missions.execution.launch_mission` refuses to run a mission unless the
`NAMESPACED` sandbox is available (`IsolationUnavailable` otherwise). PR #39
made that sandbox work on cgroup v2 hosts and proved it on a GitHub-hosted
runner. The target deployment is a Windows PC running a WSL2 distribution
(ADR-0005), which has not been measured yet. This document defines how to
qualify that machine reproducibly. It also defines what counts as a pass,
and how the results are reported.

## 2. Target environment

| Item | Target | Recorded in the receipt as |
|---|---|---|
| Host OS | Windows 10/11 with WSL2 (not WSL1) | `environment.wsl.*` |
| Kernel | Microsoft WSL2 kernel (`*-microsoft-standard-WSL2`) | `environment.kernel_release`, `environment.proc_version` |
| Distribution | The dedicated APEX distribution (Ubuntu expected) | `environment.os_release` |
| Init | systemd enabled (`scripts/wsl/wsl.conf.example`) | `environment.pid1_comm` (`systemd` expected) |
| cgroup layout | v2 unified at `/sys/fs/cgroup`; v1/hybrid is also supported and recorded as such | `environment.cgroup_mounts`, `detection.facts.cgroups_version` |
| Controllers | `cpu memory pids` available at the root | `environment.cgroup_root_controllers`, `environment.cgroup_root_subtree_control` |
| Tools | `unshare`, `setpriv` (util-linux), `bash`, `python3` | `environment.tools` |
| APEX | Commit containing PR #39 and this script | `environment.apex_git_sha`, `environment.apex_git_dirty` |

`scripts/wsl/wslconfig.example` and `scripts/wsl/wsl.conf.example` describe
the recommended WSL configuration. The qualification does **not** apply them.
It records the state it finds.

## 3. Prerequisites (operator)

All of these already exist on a standard APEX install. The script checks for
them but never provides them:

1. A WSL2 distribution with an APEX checkout on the Linux filesystem (not
   under `/mnt/c`), at a commit that contains PR #39.
2. A Python 3.12 virtual environment with APEX installed (`pip install -e .`
   or the launcher's existing venv).
3. `sudo` rights inside the distribution. The probes need root to create
   namespaces and cgroups and to drop privileges. The script never escalates
   on its own.

Nothing is downloaded or installed, and no WSL, systemd or kernel setting is
changed. The only host writes are the sandbox's own transient cgroups. They
are removed after each probe, and the receipt proves the removal with the
`cgroup_cleanup` probe.

## 4. Procedure

From the APEX checkout, inside the WSL2 distribution:

```bash
# 1. Environment only (no root, nothing executed in the sandbox)
python scripts/qualify_sandbox_host.py --environment-only --output wsl2-environment.json

# 2. Full qualification (explicit root, same interpreter and venv)
sudo -E env "PATH=$PATH" "$(command -v python)" scripts/qualify_sandbox_host.py --output wsl2-qualification.json
echo "exit code: $?"   # 0 QUALIFIED, 1 NOT_QUALIFIED, 2 refused

# 3. Optional: the sandbox test suites on the same host
sudo -E env "PATH=$PATH" "$(command -v python)" -m unittest \
  tests.test_qualify_sandbox_host tests.test_sandbox_detect tests.test_sandbox_security -v
```

Without root, step 2 exits with code 2 and writes nothing. That refusal is
deliberate.

Run time is about 10 seconds. Attach both JSON files, unedited, to issue #38.

## 5. Probes and acceptance criteria

Every probe runs a real process through `LinuxNamespaceSandbox.execute`, the
production code path. A probe that raises an exception counts as failed,
never as skipped.

| Probe | Limit applied | Pass criterion |
|---|---|---|
| `privilege_drop` | `setpriv` to nobody | `uid gid` printed inside = `65534 65534` |
| `root_readonly` | `/` remounted read-only | `touch /etc/...` fails and no file appears on the host |
| `network_cut` | new network namespace | TCP connect to `1.1.1.1:443` raises `OSError` |
| `memory_limit` | 32 MiB | status `oom_killed`, the line after the allocation is never printed |
| `pids_limit` | 5 pids, 30 forks attempted | fewer than 30 forks succeed and `pids_peak <= 5` |
| `cpu_quota` | 0.5 core | a 3 s single-thread busy loop gets `cpu_time / wall_time <= 0.65` |
| `timeout_kill` | 2 s timeout on a 30 s sleep | status `timeout`, elapsed `< 6 s` |
| `cgroup_cleanup` | none | no `apex_*` cgroup left that was not there before |

Each sandbox-executing probe also requires every run it made to report
`containment_confirmed: true`, with no `containment_error`. That means mandatory limits were read
back, placement was seen in `/proc/self/cgroup` and the read-only remount
was done before the payload started (PR #39 containment gates). A probe that
meets its own criterion without that confirmation fails.

The verdict is `QUALIFIED` only when detection reports `namespaced` **and**
every probe passes. Any other outcome is `NOT_QUALIFIED`, and
`failed_probes` lists the failing probes.

The CPU probe measures enforcement, not the value written to `cpu.max`.
Its discriminating power is shown by the counter-proof test
`test_cpu_probe_discriminates_an_unthrottled_process`. Under a 4-core quota,
the same loop must exceed the 0.65 ceiling.

## 6. Known risks to watch on WSL2

These are hypotheses, not observations. The receipt settles each one:

- **systemd owns the cgroup tree.** APEX creates `/sys/fs/cgroup/apex` and
  enables `+cpu +memory +pids` in the root `cgroup.subtree_control`. If
  systemd or the kernel refuses this, detection falls back below `namespaced`
  and `detection.detail` says why.
- **Swap.** The recommended `.wslconfig` enables 16 GB of swap. APEX writes
  `memory.swap.max = 0`. Without swap accounting, that file may be missing,
  and a process could swap instead of being OOM-killed. `memory_limit` would
  then fail, and that failure is the correct outcome.
- **Hybrid layout.** Older WSL setups mount the v1 controllers plus a
  `cgroup2` tree at `/sys/fs/cgroup/unified`. APEX then uses the v1 path.
  `cgroups_version` in the receipt shows which path was qualified.
- **Interop disabled.** `wsl.conf.example` sets `[interop] enabled=false`,
  so `wsl_interop_present` is expected to be `false` on a hardened
  distribution. That is not a failure. `is_wsl2` relies on the kernel
  release only.

## 7. Results

The two sections stay separate. A rehearsal result is never reported as a
WSL2 result.

### 7.1 Rehearsals (not WSL2)

| Host | cgroups | Run | Verdict | Notes |
|---|---|---|---|---|
| Claude development container | v1 | local, commit e85031d | QUALIFIED | CPU share 0.502 under a 0.5 quota; memory peak 32.0 MiB at OOM; 3 of 30 forks, pids peak 5; timeout after 2.025 s |
| GitHub-hosted `ubuntu-latest` (Ubuntu 26.04.1, kernel 7.0.0-1024-azure, PID 1 systemd, root subtree_control `cpuset cpu io memory pids`) | v2 | [run 50304591748](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50304591748), commit e85031d | QUALIFIED | CPU share 0.508 under a 0.5 quota; memory peak 32.0 MiB at OOM; 3 of 30 forks, pids peak 5; timeout after 2.007 s; no leaked cgroup. Refusal without root (exit 2, no file) and the environment-only mode were also checked. 12/12 tests ran as root, none skipped |

### 7.2 Target WSL2 machine

**Pending: owner hardware run.** Nothing is claimed here until the owner
posts `wsl2-environment.json` and `wsl2-qualification.json` on #38. Once
they are posted, record the machine (kernel, distribution, `cgroups_version`,
git SHA), the verdict, and every failed probe with its observed values. A
`NOT_QUALIFIED` result is reported as such, with the failing probe, and is
not retried until it passes.
