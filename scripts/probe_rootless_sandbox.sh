#!/usr/bin/env bash
# Rootless sandbox feasibility probe (#38, docs/ROOTLESS_SANDBOX_DESIGN.md).
#
# Measures, as the CURRENT unprivileged user, which kernel and systemd
# mechanisms a rootless APEX sandbox could rely on. Read-only with respect to
# the host: no sudo, no install, no configuration change. The only writes are
# a temporary secret file under a mktemp directory (removed on exit) and
# transient cgroups inside a systemd-delegated scope (removed with the scope).
#
# Output: one line per probe, `probe=<name> result=<PASS|FAIL|NA> detail=<text>`.
# Exit code is always 0: this is a measurement, not a gate.
set -u
# Optional: a dedicated unshare binary covered by an AppArmor profile that
# grants `userns` (Ubuntu >= 23.10 restricts unprivileged user namespaces).
UNSHARE=${APEX_UNSHARE:-unshare}

emit() { printf 'probe=%s result=%s detail=%s\n' "$1" "$2" "$3"; }
run_ok() { "$@" >/dev/null 2>&1; }

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

# -- context -----------------------------------------------------------------
emit context.uid "NA" "uid=$(id -u) user=$(id -un)"
emit context.kernel "NA" "$(uname -r)"
emit context.cgroupfs "NA" "$(stat -fc %T /sys/fs/cgroup 2>/dev/null)"
emit context.self_cgroup "NA" "$(tr '\n' ' ' </proc/self/cgroup)"
emit context.unshare "NA" "$UNSHARE: $($UNSHARE --version 2>/dev/null | head -1)"
for key in kernel/unprivileged_userns_clone user/max_user_namespaces kernel/apparmor_restrict_unprivileged_userns; do
  value=$(cat "/proc/sys/$key" 2>/dev/null || echo absent)
  emit "context.sysctl.${key//\//.}" "NA" "$value"
done
if [ "$(id -u)" = 0 ]; then
  emit context.warning "NA" "running as root: results do not describe a rootless setup"
fi

# -- 1. user namespace --------------------------------------------------------
if run_ok $UNSHARE --user --map-root-user true; then
  emit userns.basic PASS "$UNSHARE --user --map-root-user works"
else
  emit userns.basic FAIL "$($UNSHARE --user --map-root-user true 2>&1 | head -1)"
fi

# -- 2. the full namespace set used by NAMESPACED, inside a user namespace ------
NS="$UNSHARE --user --map-root-user --mount --pid --net --ipc --uts --fork"
if run_ok $NS true; then
  emit userns.all_namespaces PASS "user+mount+pid+net+ipc+uts"
else
  emit userns.all_namespaces FAIL "$($NS true 2>&1 | head -1)"
fi

# -- 3. filesystem setup used by NAMESPACED -----------------------------------
out=$($NS bash -c 'mount --make-rprivate / && mount -t tmpfs -o size=16m tmpfs /tmp && mount -o remount,ro,bind / && touch /etc/apex_rootless_probe 2>&1; echo rc=$?' 2>&1 | tail -1)
case "$out" in
  rc=0) emit userns.fs_setup FAIL "root still writable after remount ($out)";;
  rc=*) emit userns.fs_setup PASS "tmpfs /tmp + read-only bind remount of / ok; write to /etc refused";;
  *) emit userns.fs_setup FAIL "$out";;
esac

# -- 4. network cut -----------------------------------------------------------
out=$($NS bash -c 'timeout 3 bash -c "exec 3<>/dev/tcp/1.1.1.1/443" 2>/dev/null && echo LEAK || echo blocked' 2>&1 | tail -1)
[ "$out" = blocked ] && emit userns.network_cut PASS "outbound TCP refused in new netns" || emit userns.network_cut FAIL "$out"

# -- 5. privilege: same-uid remap vs subordinate uid mapping -------------------
SECRET="$TMP/owner_only_secret"
echo "apex-rootless-probe-secret" >"$SECRET"
chmod 600 "$SECRET"
chmod 711 "$TMP"
# (a) --map-root-user maps only the invoking uid: a "dropped" payload is still
#     the invoking user on the host and can read that user's private files.
out=$($UNSHARE --user --map-root-user cat "$SECRET" 2>&1)
[ "$out" = "apex-rootless-probe-secret" ] \
  && emit priv.same_uid_remap_reads_owner_files PASS "confirmed: remap-only payload reads a 0600 file of the invoking user (this is the LOSS to avoid)" \
  || emit priv.same_uid_remap_reads_owner_files FAIL "$out"
# (b) subordinate ids: /etc/subuid entry + setuid newuidmap allow mapping a
#     distinct, unprivileged host uid range; dropping to it is a real drop.
sub=$(grep -E "^($(id -un)|$(id -u)):" /etc/subuid 2>/dev/null | head -1)
emit priv.subuid_entry "$([ -n "$sub" ] && echo PASS || echo FAIL)" "${sub:-no /etc/subuid entry for $(id -un)}"
nm=$(command -v newuidmap || true)
if [ -n "$nm" ]; then
  emit priv.newuidmap PASS "$nm $(stat -c %A "$nm")"
else
  emit priv.newuidmap FAIL "newuidmap not installed (uidmap package)"
fi
if [ -n "$sub" ] && [ -n "$nm" ] && $UNSHARE --help 2>&1 | grep -q -- '--map-auto'; then
  out=$($UNSHARE --user --map-root-user --map-auto setpriv --reuid=1000 --regid=1000 --clear-groups bash -c \
    "cat /proc/self/uid_map | tr -s ' ' | tr '\n' ';'; cat '$SECRET' 2>/dev/null && echo READ || echo DENIED" 2>&1 | tr '\n' ' ')
  case "$out" in
    *DENIED*) emit priv.subuid_drop PASS "dropped to a subordinate uid; owner's 0600 file not readable. maps: $out";;
    *READ*) emit priv.subuid_drop FAIL "owner's file still readable after drop: $out";;
    *) emit priv.subuid_drop FAIL "$out";;
  esac
else
  emit priv.subuid_drop NA "needs /etc/subuid entry, newuidmap and unshare --map-auto (util-linux >= 2.38)"
fi

# -- 6. cgroup delegation through the systemd user manager ----------------------
if ! command -v systemd-run >/dev/null; then
  emit cgroup.user_delegation NA "systemd-run absent"
else
  # systemd >= 254 expands $VAR and $$ in the command line of the unit by
  # default (observed: `echo $$` became `echo $`). Disable it when supported.
  SDRUN_OPTS=""
  systemd-run --help 2>&1 | grep -q -- '--expand-environment' && SDRUN_OPTS="--expand-environment=no"
  emit context.systemd "NA" "$(systemd-run --version 2>/dev/null | head -1) opts=[$SDRUN_OPTS]"
fi
if ! command -v systemd-run >/dev/null; then
  :
elif ! run_ok systemd-run --user --scope --quiet true; then
  emit cgroup.user_delegation FAIL "$(systemd-run --user --scope --quiet true 2>&1 | head -1)"
else
  out=$(systemd-run --user --scope --quiet $SDRUN_OPTS -p Delegate=yes bash -c '
    rel=$(sed -n "s/^0:://p" /proc/self/cgroup); cg=/sys/fs/cgroup$rel
    echo "scope=$rel controllers=[$(cat $cg/cgroup.controllers)] type=$(cat $cg/cgroup.type) procs=$(wc -l <$cg/cgroup.procs) subtree=[$(cat $cg/cgroup.subtree_control)]"
    # the scope itself holds this shell: move it to a leaf before delegating
    mkdir "$cg/leaf" "$cg/probe" || { echo "setup=FAIL mkdir"; exit; }
    # write from THIS shell (never from a $(...) subshell, whose pid differs)
    if ! echo $$ >"$cg/leaf/cgroup.procs"; then echo "setup=FAIL move self=$$"; exit; fi
    echo "remaining_in_scope=[$(tr "\n" , <"$cg/cgroup.procs")]"
    for c in cpu memory pids; do echo "+$c" >"$cg/cgroup.subtree_control" 2>/dev/null && echo "enable_$c=ok" || echo "enable_$c=FAIL"; done
    echo 33554432 >"$cg/probe/memory.max" 2>/dev/null && echo memory.max=ok || echo memory.max=FAIL
    echo 8 >"$cg/probe/pids.max" 2>/dev/null && echo pids.max=ok || echo pids.max=FAIL
    echo "50000 100000" >"$cg/probe/cpu.max" 2>/dev/null && echo cpu.max=ok || echo cpu.max=FAIL
    echo 0 >"$cg/probe/memory.swap.max" 2>/dev/null && echo memory.swap.max=ok || echo memory.swap.max=FAIL
    rmdir "$cg/probe"' 2>&1 | tr '\n' ' ')
  case "$out" in
    *cpu.max=ok*memory.swap.max=ok*) [[ "$out" == *memory.max=ok*pids.max=ok* ]] \
      && emit cgroup.user_delegation PASS "$out" || emit cgroup.user_delegation FAIL "$out";;
    *) emit cgroup.user_delegation FAIL "$out";;
  esac
fi
exit 0
