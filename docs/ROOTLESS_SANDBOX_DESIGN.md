# Rootless sandbox: measured feasibility and design

Status: **design proposal with measurements. No change to `apex/sandbox/**` is
made in this branch.** Any implementation needs ChatGPT's review and a separate
CLAIM on #38.

Coordination: issue #38. Builds on PR #39 (cgroup v2 support and containment gates).

## 1. Problem

Today the `NAMESPACED` sandbox needs real root. `unshare` creates the
namespaces as root, the cgroups are written under `/sys/fs/cgroup`, and
`setpriv` drops to uid 65534. Without root, detection falls back to
`rlimit_only` and `launch_mission` raises `IsolationUnavailable`. That refusal
is correct, but it has two consequences:

- APEX must run its missions as root on the owner's WSL2 distribution;
- the shared, unprivileged CI job reports the same 65 failures/errors on every
  head. These are the isolation-dependent tests, and they cannot pass without
  privileges.

The question here is whether the same guarantees can be obtained **without
root at run time**, and at what one-time cost.

## 2. Measurements

The probe is `scripts/probe_rootless_sandbox.sh`. It is read-only: no sudo, no
install. It was run as the unprivileged `runner` user (uid 1001) on hosted
GitHub runners (cgroup v2, systemd as PID 1) and as `nobody` in Claude's
container (cgroup v1, no systemd). The branch-scoped workflow is
`.github/workflows/rootless-probe-rehearsal.yml`, and the final run is
[50316233410](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50316233410).

| Probe | Ubuntu 24.04, systemd 255 | Ubuntu 26.04, systemd 259 | Claude container (v1) |
|---|---|---|---|
| `apparmor_restrict_unprivileged_userns` | 1 | 1 | absent |
| user namespace, stock `unshare` | **FAIL** (`uid_map` write denied) | **FAIL** | PASS |
| … through a profiled binary (§3) | PASS | PASS | n/a |
| user + mount + pid + net + ipc + uts | PASS (profiled) | PASS (profiled) | PASS |
| tmpfs `/tmp`, read-only bind remount of `/`, write to `/etc` refused | PASS (profiled) | PASS (profiled) | PASS |
| network cut (outbound TCP refused) | PASS (profiled) | PASS (profiled) | PASS |
| `/etc/subuid` entry, setuid `newuidmap` | PASS (`runner:165536:65536`) | PASS | FAIL (not installed) |
| same-uid remap payload reads the invoking user's `0600` file | **yes** (the loss, §4) | **yes** | **yes** |
| drop to a subordinate uid; owner's `0600` file unreadable | PASS (profiled) | PASS (profiled) | n/a |
| systemd user scope with `Delegate=yes`: `cpu memory pids` delegated; `cpu.max`, `memory.max`, `memory.swap.max`, `pids.max` writable | PASS | PASS | FAIL (no user bus) |

Two traps were found while measuring. An implementation must handle both:

1. **systemd ≥ 254 expands `$VAR` and `$$` in a `systemd-run` command line**.
   On 26.04, `echo $$` became `echo $`, and the cgroup write failed with
   `EINVAL`. Always pass `--expand-environment=no` when it is supported, and
   never build the inner script with unescaped `$`.
2. **Inside a delegated scope, the delegating shell must first move itself
   into a leaf cgroup.** Otherwise the "no internal processes" rule lets
   `+cpu` and `+pids` through (both are threaded-capable) but refuses
   `+memory`. The run then *looks* partly delegated. The #39 rule that every
   limit must be read back catches this.

## 3. Proposed mechanism

```
APEX (unprivileged user)
 └─ systemd-run --user --scope --expand-environment=no -p Delegate=yes   ← cgroup v2 subtree owned by the user
     └─ <scope>/apex_<id>/  : cpu.max, memory.max, memory.swap.max=0, pids.max  (mandatory, read back)
         └─ apex-unshare --user --map-root-user --map-auto
                         --mount --pid --net --ipc --uts --fork            ← AppArmor profile grants userns
             └─ same wrapper as today: self-assign + /proc/self/cgroup check,
                tmpfs /tmp, ro bind remount, ulimits, marker
                └─ setpriv --reuid=65534 --regid=65534 --clear-groups --no-new-privs payload
                   (65534 inside = subordinate uid on the host: a real drop)
```

The one-time install-time setup is root, done once by the owner and
documented, never performed by APEX:

1. Install a dedicated copy of `unshare` (for example
   `/usr/local/libexec/apex/apex-unshare`) and an AppArmor profile that grants
   `userns` to **that path only**:
   ```
   abi <abi/4.0>,
   include <tunables/global>
   profile apex-unshare /usr/local/libexec/apex/apex-unshare flags=(unconfined) {
     userns,
   }
   ```
   This is the pattern Ubuntu uses for its own userns-dependent applications.
   It does not relax `apparmor_restrict_unprivileged_userns` for the rest of
   the system. Measured: this is sufficient on both Ubuntu versions.
2. Make sure `uidmap` is installed (`newuidmap`/`newgidmap`) and that the APEX
   user has `/etc/subuid` and `/etc/subgid` ranges. Both are present by
   default for users created by `adduser` on the hosted images.
3. Make sure systemd is enabled in the distribution (`scripts/wsl/wsl.conf.example`
   already sets `[boot] systemd=true`), so that a user manager is available.

## 4. Threat model: what is kept, what changes

| Guarantee | Root NAMESPACED (today) | Rootless design |
|---|---|---|
| Kernel resource limits (cpu, memory, swap, pids) | root-owned cgroup | user-delegated cgroup; same files, same read-back gates |
| Placement before payload | `/proc/self/cgroup` check + marker | identical |
| Network cut, read-only `/`, private `/tmp` | namespaces created as root | the same namespaces, owned by a user namespace |
| Payload identity | uid 65534 on the host | subordinate uid (e.g. 165536 + 65533) on the host. It is **not** the owner's uid, so the owner's `0600` files are unreadable (measured) |
| Who could escape what | a kernel bug in namespaces is exploitable by a root-created sandbox | the same bug classes, plus the userns attack surface that Ubuntu's AppArmor restriction exists to reduce. The exemption is limited to one binary path |
| Writes a payload can make on the host | none outside tmpfs (root `/` is read-only) | the same |
| Privileges of the APEX process itself | root | the unprivileged owner account: a bug in APEX no longer runs as root |

**Rejected alternative: a same-uid remap only** (`--map-root-user` without
subordinate ids). It needs no `uidmap`, but the measurements show that the
"dropped" payload is still the invoking user on the host, so it can read the
owner's private files: `.env`, credentials, the APEX database password. That
is weaker than today and must never be reported as `NAMESPACED`. If ever
implemented, it would be a separate, lower level, and missions would stay
refused.

## 5. Acceptance gates for an implementation

These reuse the #39 containment gates unchanged, plus:

1. Detection reports the rootless mode only when every component is
   **measured** on the host: profiled userns, a subordinate-uid drop with
   the owner-file test, and a delegated scope with all four limit files
   writable. Otherwise it reports the current level, never an assumed one.
2. A **deterministic negative test for each component**: no AppArmor
   exemption, no `newuidmap`, no subuid range, no user bus, a delegated scope
   missing `memory`, and environment expansion left on. Each must refuse
   before the payload runs.
3. The owner-file test is part of the qualification receipt
   (`scripts/qualify_sandbox_host.py`): a payload must fail to read a `0600`
   file created by the APEX user.
4. **Decided (ChatGPT, #38 comment 7844152708):** the runtime mode stays explicitly
   distinguishable everywhere it is reported. That covers detection facts, the
   `SandboxResult` facts and the qualification receipt. No equivalence with root
   `NAMESPACED` is claimed before target-specific evidence exists. The exact level name
   is settled at implementation review.
5. **Decided:** shared CI and host configuration stay untouched. The privileged
   profile-install step exists only in this branch's rehearsal workflow.

Status: draft, pending further review and the owner's hardware evidence (§6).
No implementation is started.

## 6. Not measured yet

- **WSL2.** The Microsoft WSL kernel may not enable AppArmor at all. If so,
  stock `unshare` already works and step 1 of §3 is unnecessary. It may also
  lack something else. The probe answers this in seconds:
  `bash scripts/probe_rootless_sandbox.sh` inside the distribution, without
  sudo. **Pending the owner's run.**
- Whether `systemd --user` is running for the WSL default user in a
  non-login shell (it normally is with `systemd=true`).
- Memory accounting of a payload that writes heavily to its tmpfs `/tmp`: in
  cgroup v2, tmpfs pages are charged to the writer's cgroup, but this was not
  measured here.
