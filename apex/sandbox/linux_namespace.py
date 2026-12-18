"""LinuxNamespaceSandbox — le seul backend `SandboxProvider` implémenté.

Composition de mécanismes réels, chacun vérifié empiriquement (voir
`apex/sandbox/detect.py`) : namespaces Linux (mount/pid/net/ipc/uts),
cgroups v1 ou v2 selon la machine (cpu/memory/pids), abaissement de privilège réel (`setpriv`,
pas un remap de namespace cosmétique — voir la note de `detect.py`), racine
remontée en lecture seule, `/tmp` éphémère isolé, réseau coupé (y compris la
boucle locale vers l'hôte — donc vers PostgreSQL).

**Ce que ce backend NE fournit PAS**, à ne jamais prétendre : pas de jail de
filesystem complet (aucun `pivot_root` vers un rootfs minimal — la racine
reste visible en lecture seule, un fichier monde-lisible de l'hôte reste
lisible), pas de seccomp-bpf (aucun appel système n'est filtré). Registre :
`SandboxProvider` = STUB, niveau NAMESPACED — jamais "container-grade" ni
"fully isolated".
"""

from __future__ import annotations

import contextlib
import math
import os
import re
import shlex
import signal
import subprocess
import time
import uuid
from typing import Any

from apex.errors import IsolationUnavailable
from apex.obs.logging import redact
from apex.obs.status import Measurement
from apex.sandbox.detect import detect_capabilities, ensure_v2_parent
from apex.sandbox.model import (
    CancellationToken,
    ExecutionStatus,
    IsolationLevel,
    SandboxCapabilityReport,
    SandboxSpec,
)
from apex.sandbox.provider import SandboxProvider
from apex.sandbox.result import SandboxResult

#: Cap de capture stdout/stderr — une mission diagnostique ne produit pas de
#: volume important ; au-delà, tronquer plutôt que de laisser le processus
#: parent accumuler une sortie non bornée (limite documentée : `communicate()`
#: lit jusqu'à la fin AVANT que ce module ne tronque — voir docstring de
#: `_run_and_capture`).
_MAX_CAPTURE_BYTES = 64 * 1024

_V1_CONTROLLERS = ("cpu", "memory", "pids")

#: Code de sortie du script d'enrobage quand le placement dans les cgroups
#: n'a pas pu être établi ou vérifié — la charge utile n'est alors JAMAIS
#: lancée (sortie avant `exec`).
_PLACEMENT_FAILED_EXIT = 125


class ContainmentSetupError(Exception):
    """Une limite obligatoire n'a pas pu être posée ou relue : l'exécution
    est refusée avant tout lancement de la charge utile."""


def _swap_active() -> bool:
    """Au moins une zone de swap active (`/proc/swaps` au-delà de l'en-tête)."""
    try:
        with open("/proc/swaps") as fh:
            return len([line for line in fh if line.strip()]) > 1
    except OSError:
        return False


def _cgroup_mount_for(path: str) -> tuple[str, str] | None:
    """(point de montage, racine du montage) du cgroup qui contient `path`,
    lus dans /proc/self/mountinfo — le plus long préfixe gagne."""
    best: tuple[str, str] | None = None
    try:
        with open("/proc/self/mountinfo") as fh:
            for line in fh:
                left, _, right = line.partition(" - ")
                fields, fstype = left.split(), right.split()[:1]
                if len(fields) < 5 or fstype not in (["cgroup"], ["cgroup2"]):
                    continue
                root, mountpoint = fields[3], fields[4]
                if (path == mountpoint or path.startswith(mountpoint.rstrip("/") + "/")) and (
                    best is None or len(mountpoint) > len(best[0])
                ):
                    best = (mountpoint, root)
    except OSError:
        return None
    return best


def placement_patterns(cgroup_paths: dict[str, str]) -> list[str]:
    """Motifs `grep -E` que /proc/self/cgroup DOIT satisfaire une fois le
    processus placé — un par cgroup. Chemin attendu = racine du montage +
    chemin relatif au point de montage (correct aussi sous cgroup namespace)."""
    patterns: list[str] = []
    for key, path in cgroup_paths.items():
        mount = _cgroup_mount_for(path)
        if mount is None:
            raise ContainmentSetupError(f"montage cgroup introuvable pour {path}")
        mountpoint, root = mount
        parts = [p for p in (root.strip("/"), path[len(mountpoint):].strip("/")) if p]
        rel = "/" + "/".join(parts)  # jamais `normpath` : il conserve un « // » initial (POSIX)
        if key == "unified":
            patterns.append(f"^0::{re.escape(rel)}$")
        else:
            patterns.append(f"^[0-9]+:([^:]*,)?{re.escape(key)}(,[^:]*)?:{re.escape(rel)}$")
    return patterns


def _cgroup_base(controller: str, name: str) -> str:
    return f"/sys/fs/cgroup/{controller}/{name}"


class LinuxNamespaceSandbox(SandboxProvider):
    def __init__(self, *, capability_report: SandboxCapabilityReport | None = None) -> None:
        # Injectable pour les tests (simuler UNAVAILABLE sans changer la machine).
        self._cached_report = capability_report

    def _cgroup_version(self) -> str:
        """Disposition constatée par la détection (« v1 » par défaut pour un
        rapport injecté par un test sans ce fait)."""
        return str(self.detect().facts.get("cgroups_version", "v1"))

    def detect(self) -> SandboxCapabilityReport:
        if self._cached_report is None:
            self._cached_report = detect_capabilities()
        return self._cached_report

    # -- exécution ------------------------------------------------------

    def execute(self, spec: SandboxSpec, *, cancel_token: CancellationToken | None = None) -> SandboxResult:
        report = self.detect()
        if not report.is_available:
            raise IsolationUnavailable(
                "exécution de mission en sandbox",
                required="namespaced (namespaces + cgroups + privilège réel + réseau coupé)",
                available=report.level.value,
            )
        if spec.limits.network != "none":
            from apex.errors import NotImplementedYet

            raise NotImplementedYet(
                "réseau « proxy » en sandbox", phase=7, fallback="network=none uniquement pour l'instant",
            )

        cgroup_name = f"apex_{uuid.uuid4().hex[:16]}"
        cgroup_paths: dict[str, str] = {}
        try:
            self._create_cgroups(cgroup_name, spec, cgroup_paths)
            self._verify_limits(cgroup_paths, spec)
            patterns = placement_patterns(cgroup_paths)
        except (ContainmentSetupError, OSError) as exc:
            cleanup_errors = self._cleanup_cgroups(cgroup_paths)
            return self._containment_failure_result(
                spec, report, f"limites obligatoires non établies avant exécution : {exc}",
                cgroup_name=cgroup_name, cleanup_errors=cleanup_errors,
            )
        marker = f"APEX_CONTAINMENT_OK {uuid.uuid4().hex}"
        started = time.perf_counter()
        proc: subprocess.Popen | None = None
        timed_out = False
        stdout_bytes = stderr_bytes = b""
        creation_error: str | None = None

        try:
            argv = self._build_argv(spec, cgroup_paths, patterns=patterns, marker=marker)
            try:
                proc = subprocess.Popen(
                    argv,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    env=self._child_env(spec), start_new_session=True,
                )
            except OSError as exc:
                creation_error = str(exc)
            else:
                self._assign_cgroups(proc.pid, cgroup_paths)
                if cancel_token is not None:
                    # Enregistré APRÈS le vrai démarrage du processus — voir
                    # la docstring de CancellationToken._register pour la
                    # garantie contre la course avec une annulation demandée
                    # entre-temps. `start_new_session=True` fait que le pgid
                    # vaut le pid lui-même (même mécanisme que
                    # `_kill_process_group`, réutilisé ici, pas dupliqué).
                    cancel_token._register(
                        on_cancel=lambda p=proc: self._kill_process_group(p),
                        is_alive=lambda p=proc: self._process_group_alive(p),
                    )
                try:
                    stdout_bytes, stderr_bytes = proc.communicate(timeout=spec.limits.timeout_s)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    self._kill_process_group(proc)
                    stdout_bytes, stderr_bytes = proc.communicate()
        finally:
            elapsed_s = time.perf_counter() - started
            unified = cgroup_paths.get("unified")
            memory_peak_bytes, oom = self._read_memory_stats(cgroup_paths.get("memory") or unified)
            pids_peak, pid_limit_hit = self._read_pids_stats(cgroup_paths.get("pids") or unified)
            cleanup_errors = self._cleanup_cgroups(cgroup_paths)

        if creation_error is not None:
            return self._creation_failure_result(spec, report, creation_error)

        assert proc is not None
        returncode = proc.returncode
        exit_code = returncode if returncode is not None and returncode >= 0 else None
        signal_num = -returncode if returncode is not None and returncode < 0 else None

        stdout = stdout_bytes.decode("utf-8", errors="replace")
        stderr = stderr_bytes.decode("utf-8", errors="replace")
        # Preuve POSITIVE que confinement et placement étaient établis avant
        # la charge utile : le script d'enrobage n'émet ce marqueur (nonce
        # par exécution) qu'après avoir vérifié /proc/self/cgroup et monté la
        # racine en lecture seule, juste avant `exec`. Absent = la charge
        # utile n'a jamais démarré sous confinement confirmé.
        containment_confirmed = stderr.startswith(marker + "\n")
        if containment_confirmed:
            stderr = stderr[len(marker) + 1:]
        stdout_truncated = len(stdout) > _MAX_CAPTURE_BYTES
        stderr_truncated = len(stderr) > _MAX_CAPTURE_BYTES
        stdout = stdout[:_MAX_CAPTURE_BYTES]
        stderr = stderr[:_MAX_CAPTURE_BYTES]

        # Rédaction en profondeur (§72) : la sortie d'un programme exécuté en
        # sandbox peut contenir un secret (variable d'environnement échouée,
        # jeton codé en dur par erreur, etc.) — `SandboxResult.stdout`/`stderr`
        # ne passent aujourd'hui par AUCUN des deux seuls points de rédaction
        # du dépôt (`apex.obs.logging.JsonFormatter`, `DatabaseEventSink.
        # emit()`) : `apex.missions.execution.launch_mission` persiste
        # `result.stdout` tel quel dans `Mission.result`, et le dernier segment
        # de `stderr` (`_error_summary`) tel quel dans `Mission.error` — l'un
        # et l'autre exposés sans authentification par `GET /missions/{id}`.
        # Rédaction appliquée ici, à la source, pour couvrir ce chemin ET tout
        # consommateur futur de `SandboxResult`, jamais seulement le site
        # d'appel qui l'expose aujourd'hui.
        stdout = redact(stdout)
        stderr = redact(stderr)

        # Annulation explicitement demandée : un drapeau distinct, jamais
        # deviné depuis le seul signal 9 (qui coïncide avec un timeout ou
        # une limite de ressource — même principe que `timed_out` ci-dessus).
        cancelled = cancel_token.is_cancel_requested if cancel_token is not None else False

        status = self._classify(
            exit_code=exit_code, signal_num=signal_num, timed_out=timed_out,
            oom=oom, pid_limit_hit=pid_limit_hit, stderr=stderr, cancelled=cancelled,
        )
        containment_error: str | None = None
        if not containment_confirmed and not cancelled and not timed_out:
            containment_error = (
                "confinement non confirmé avant exécution (placement cgroup ou montage en échec) — "
                "charge utile non lancée"
            )
        elif cleanup_errors:
            containment_error = f"nettoyage du confinement incomplet : {'; '.join(cleanup_errors)}"
        if containment_error is not None and status in (ExecutionStatus.SUCCESS, ExecutionStatus.FAILED):
            status = ExecutionStatus.FAILED
        facts: dict[str, Any] = {
            "cgroup_name": cgroup_name, "isolation_detail": report.detail,
            "containment_confirmed": containment_confirmed,
        }
        if containment_error is not None:
            facts["containment_error"] = containment_error
        if cleanup_errors:
            facts["containment_cleanup_errors"] = list(cleanup_errors)

        return SandboxResult(
            mission_id=spec.mission_id,
            clone_id=spec.clone_id,
            status=status,
            isolation_level=report.level,
            exit_code=Measurement.real(exit_code) if exit_code is not None else Measurement.unknown(),
            signal=Measurement.real(signal_num) if signal_num is not None else Measurement.unknown(),
            elapsed_s=Measurement.real(round(elapsed_s, 3)),
            cpu_time_s=Measurement.unknown(),  # cpu.stat (v1) ne donne que throttling, pas le temps consommé
            memory_peak_mb=(
                Measurement.real(round(memory_peak_bytes / (1024 * 1024), 2))
                if memory_peak_bytes is not None else Measurement.unknown()
            ),
            pids_peak=Measurement.real(pids_peak) if pids_peak is not None else Measurement.unknown(),
            stdout=stdout, stderr=stderr,
            stdout_truncated=stdout_truncated, stderr_truncated=stderr_truncated,
            error_detail=(
                containment_error if containment_error is not None
                else None if status is ExecutionStatus.SUCCESS else self._error_summary(status, stderr)
            ),
            facts=facts,
        )

    def _kill_process_group(self, proc: subprocess.Popen) -> None:
        """`proc.kill()` seul ne suffit PAS ici : `proc.pid` est le processus
        `unshare` EXTÉRIEUR, qui se contente d'attendre son enfant forké
        (pid 1 du nouveau namespace PID) — le tuer, lui, laisse cet enfant
        orphelin et TOUJOURS EN COURS D'EXÉCUTION (bug réel rencontré et
        corrigé pendant le développement : un timeout de 2s laissait le
        travail continuer jusqu'à sa fin naturelle 30s plus tard). On tue
        tout le GROUPE de processus (`start_new_session=True` place `unshare`
        et sa descendance dans le même groupe, le pid namespace ne change pas
        ce fait) — c'est un concept du noyau hôte, jamais namespacé."""
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass

    def _process_group_alive(self, proc: subprocess.Popen) -> bool:
        """Constat réel, jamais supposé — utilisé par `CancellationToken`
        (étape 8) pour prouver qu'un groupe de processus est bien mort avant
        de le déclarer terminé (`wait_until_terminated`). Un signal envoyé
        ne suffit jamais comme preuve, seul un constat direct compte — même
        principe que le reste de ce fichier (`memory.failcnt`, `pids.events`)."""
        try:
            os.killpg(os.getpgid(proc.pid), 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True  # existe, signal refusé — jamais interprété comme mort

    def _creation_failure_result(
        self, spec: SandboxSpec, report: SandboxCapabilityReport, error: str,
    ) -> SandboxResult:
        return SandboxResult(
            mission_id=spec.mission_id, clone_id=spec.clone_id,
            status=ExecutionStatus.PERMISSION_DENIED, isolation_level=report.level,
            exit_code=Measurement.unknown(), signal=Measurement.unknown(),
            elapsed_s=Measurement.real(0.0), cpu_time_s=Measurement.unknown(),
            memory_peak_mb=Measurement.unknown(), pids_peak=Measurement.unknown(),
            stdout="", stderr="", stdout_truncated=False, stderr_truncated=False,
            error_detail=f"création de la sandbox impossible : {error}",
        )

    def _containment_failure_result(
        self, spec: SandboxSpec, report: SandboxCapabilityReport, error: str, *,
        cgroup_name: str, cleanup_errors: list[str],
    ) -> SandboxResult:
        """Refus AVANT lancement : aucune charge utile n'a été exécutée."""
        facts: dict[str, Any] = {
            "cgroup_name": cgroup_name, "isolation_detail": report.detail,
            "containment_confirmed": False, "containment_error": error, "payload_started": False,
        }
        if cleanup_errors:
            facts["containment_cleanup_errors"] = list(cleanup_errors)
        return SandboxResult(
            mission_id=spec.mission_id, clone_id=spec.clone_id,
            status=ExecutionStatus.FAILED, isolation_level=report.level,
            exit_code=Measurement.unknown(), signal=Measurement.unknown(),
            elapsed_s=Measurement.real(0.0), cpu_time_s=Measurement.unknown(),
            memory_peak_mb=Measurement.unknown(), pids_peak=Measurement.unknown(),
            stdout="", stderr="", stdout_truncated=False, stderr_truncated=False,
            error_detail=error, facts=facts,
        )

    # -- construction de la commande isolée ------------------------------

    def _build_argv(
        self, spec: SandboxSpec, cgroup_paths: dict[str, str], *, patterns: list[str], marker: str,
    ) -> list[str]:
        cpu_seconds = max(1, math.ceil(spec.limits.timeout_s) + 2)
        # RLIMIT_AS volontairement plus généreux (x1.5) que le cgroup mémoire :
        # le cgroup (limite réelle, noyau, mesurable via memory.failcnt) doit
        # rester le mécanisme PRINCIPAL. Sans cette marge, RLIMIT_AS — vérifié
        # synchrone à chaque malloc() — gagne toujours la course et masque la
        # vraie limite derrière un simple MemoryError Python.
        address_space_kb = int(spec.limits.memory_mb * 1.5 * 1024)
        file_size_kb = spec.limits.disk_mb * 1024
        command = " ".join(shlex.quote(part) for part in spec.command)
        # Auto-assignation aux cgroups en TOUTE PREMIÈRE ligne, à l'intérieur
        # du processus lui-même : écrire le pid depuis le PARENT Python
        # (après Popen) arrive trop tard — `unshare --fork` a déjà pu créer
        # et faire hériter sa descendance AVANT que ce pid ne soit déplacé
        # dans le cgroup, laissant le vrai travail namespacé hors de toute
        # limite réelle. Un processus qui s'auto-assigne avant de forker quoi
        # que ce soit élimine cette course — vérifié par test d'intégration.
        # Placement OBLIGATOIRE : un échec d'écriture ou un placement non
        # constaté dans /proc/self/cgroup arrête le script AVANT la charge
        # utile (code _PLACEMENT_FAILED_EXIT, aucun marqueur émis).
        fail = f"exit {_PLACEMENT_FAILED_EXIT}"
        cgroup_self_assign = "\n".join(
            [
                f"echo $$ > {shlex.quote(path)}/cgroup.procs || {fail}"
                for path in cgroup_paths.values()
            ]
            + [f"grep -Eq {shlex.quote(pattern)} /proc/self/cgroup || {fail}" for pattern in patterns]
        )
        script = (
            f"{cgroup_self_assign}\n"
            "set -e\n"
            "mount --make-rprivate /\n"
            f"mount -t tmpfs -o size={spec.limits.disk_mb}m tmpfs /tmp\n"
            "mkdir -p /tmp/work\n"
            "chmod 1777 /tmp/work\n"
            "mount -o remount,ro,bind /\n"
            "cd /tmp/work\n"
            f"ulimit -t {cpu_seconds} -v {address_space_kb} -u {spec.limits.pids_limit} -f {file_size_kb}\n"
            f"echo {shlex.quote(marker)} >&2\n"
            f"exec setpriv --reuid=65534 --regid=65534 --clear-groups --no-new-privs {command}\n"
        )
        return [
            "unshare", "--mount", "--pid", "--net", "--ipc", "--uts", "--fork",
            "bash", "-c", script,
        ]

    def _child_env(self, spec: SandboxSpec) -> dict[str, str]:
        """Environnement volontairement minimal — jamais un `os.environ`
        hérité : aucun secret, aucune variable POSTGRES_*/APEX_DB_*_PASSWORD
        ne peut atteindre le processus sandboxé, quel que soit ce que le
        processus APEX parent connaît par ailleurs."""
        return {"PATH": "/usr/bin:/bin", "HOME": "/tmp/work", "LANG": "C.UTF-8", **spec.env}

    # -- cgroups ---------------------------------------------------------

    def _write_limit(self, path: str, filename: str, value: str) -> None:
        """Écriture OBLIGATOIRE d'une limite — lève ContainmentSetupError."""
        try:
            with open(os.path.join(path, filename), "w") as fh:
                fh.write(value)
        except OSError as exc:
            raise ContainmentSetupError(f"écriture de {filename}={value} refusée dans {path} ({exc})") from exc

    def _expected_limits(self, spec: SandboxSpec, layout: str) -> dict[str, list[tuple[str, str]]]:
        """Limites obligatoires, par clé de `cgroup_paths`, telles qu'elles
        doivent être RELUES après écriture."""
        limits = spec.limits
        quota = max(1000, int(limits.cpu_cores * 100_000))
        memory = str(limits.memory_mb * 1024 * 1024)
        if layout == "v2":
            return {"unified": [
                ("cpu.max", f"{quota} 100000"), ("memory.max", memory), ("pids.max", str(limits.pids_limit)),
            ]}
        return {
            "cpu": [("cpu.cfs_period_us", "100000"), ("cpu.cfs_quota_us", str(quota))],
            "memory": [("memory.limit_in_bytes", memory)],
            "pids": [("pids.max", str(limits.pids_limit))],
        }

    def _swap_bound(self, paths: dict[str, str], spec: SandboxSpec) -> list[tuple[str, str, str]]:
        """Borne de swap obligatoire QUAND un swap est actif : sans elle, la
        limite mémoire ne borne que la RAM et un processus peut déborder en
        swap au lieu d'être tué. (clé, fichier, valeur) à écrire puis relire ;
        lève ContainmentSetupError si aucune borne n'est possible."""
        memory = str(spec.limits.memory_mb * 1024 * 1024)
        if "unified" in paths:
            target = ("unified", "memory.swap.max", "0")
        else:
            target = ("memory", "memory.memsw.limit_in_bytes", memory)
        key, filename, _ = target
        if os.path.exists(os.path.join(paths[key], filename)):
            return [target]
        if _swap_active():
            raise ContainmentSetupError(
                f"swap actif mais {filename} absent : la limite mémoire ne serait pas bornée"
            )
        return []

    def _create_cgroups(
        self, name: str, spec: SandboxSpec, paths: dict[str, str] | None = None,
    ) -> dict[str, str]:
        """Remplit `paths` AU FUR ET À MESURE de la création : en cas d'échec
        partiel, l'appelant nettoie exactement ce qui a été créé."""
        if paths is None:
            paths = {}
        if self._cgroup_version() == "v2":
            path = os.path.join(ensure_v2_parent(), name)
            os.makedirs(path, exist_ok=False)
            paths["unified"] = path
        else:
            for controller in _V1_CONTROLLERS:
                path = _cgroup_base(controller, name)
                os.makedirs(path, exist_ok=False)
                paths[controller] = path
        layout = "v2" if "unified" in paths else "v1"
        for key, writes in self._expected_limits(spec, layout).items():
            for filename, value in writes:
                self._write_limit(paths[key], filename, value)
        for key, filename, value in self._swap_bound(paths, spec):
            self._write_limit(paths[key], filename, value)
        if layout == "v1":
            # Complément best-effort (n'est pas une borne) : préférer la
            # récupération de cache au swap.
            with contextlib.suppress(ContainmentSetupError):
                self._write_limit(paths["memory"], "memory.swappiness", "0")
        return paths

    def _verify_limits(self, paths: dict[str, str], spec: SandboxSpec) -> None:
        """Relit CHAQUE limite obligatoire — une écriture acceptée mais
        ajustée par le noyau (ou un fichier factice) est un refus."""
        layout = "v2" if "unified" in paths else "v1"
        expected = [
            (key, filename, value)
            for key, writes in self._expected_limits(spec, layout).items() for filename, value in writes
        ]
        expected += self._swap_bound(paths, spec)
        for key, filename, value in expected:
            try:
                with open(os.path.join(paths[key], filename)) as fh:
                    actual = fh.read().strip()
            except OSError as exc:
                raise ContainmentSetupError(f"relecture de {filename} impossible ({exc})") from exc
            if actual != value:
                raise ContainmentSetupError(f"{filename} relu {actual!r}, attendu {value!r}")

    def _assign_cgroups(self, pid: int, paths: dict[str, str]) -> None:
        for path in paths.values():
            try:
                with open(os.path.join(path, "cgroup.procs"), "w") as fh:
                    fh.write(str(pid))
            except OSError:
                pass

    def _read_memory_stats(self, path: str | None) -> tuple[int | None, bool]:
        if path is None:
            return None, False
        if os.path.exists(os.path.join(path, "memory.max_usage_in_bytes")):
            peak = self._read_int(os.path.join(path, "memory.max_usage_in_bytes"))
            failcnt = self._read_int(os.path.join(path, "memory.failcnt"))
            # Avec la borne de swap (`memory.memsw.limit_in_bytes` = limite
            # mémoire), c'est la limite mémoire+swap qui est atteinte la
            # première : son propre compteur porte alors le dépassement.
            # `memory.oom_control` (clé `oom_kill`) est le constat direct
            # d'un processus tué par l'OOM killer du cgroup — observé seul
            # non nul quand la borne de swap est posée.
            memsw_failcnt = self._read_int(os.path.join(path, "memory.memsw.failcnt"))
            oom_kills = self._read_keyed(os.path.join(path, "memory.oom_control")).get("oom_kill", 0)
            return peak, bool(failcnt or memsw_failcnt or oom_kills)
        # v2 : `memory.peak` (noyau ≥ 5.19) ; même sens que `failcnt` v1 = la
        # limite a été atteinte (`max`) ou un processus tué (`oom_kill`).
        peak = self._read_int(os.path.join(path, "memory.peak"))
        events = self._read_keyed(os.path.join(path, "memory.events"))
        return peak, bool(events.get("max", 0) or events.get("oom_kill", 0))

    def _read_pids_stats(self, path: str | None) -> tuple[int | None, bool]:
        if path is None:
            return None, False
        peak = self._read_int(os.path.join(path, "pids.peak"))
        events_path = os.path.join(path, "pids.events")
        hit = False
        try:
            with open(events_path) as fh:
                for line in fh:
                    key, _, value = line.strip().partition(" ")
                    if key == "max" and value.strip().isdigit():
                        hit = int(value.strip()) > 0
        except OSError:
            pass
        return peak, hit

    def _read_keyed(self, path: str) -> dict[str, int]:
        """Fichier « clé valeur » par ligne (memory.events, pids.events)."""
        values: dict[str, int] = {}
        try:
            with open(path) as fh:
                for line in fh:
                    key, _, value = line.strip().partition(" ")
                    if value.strip().isdigit():
                        values[key] = int(value.strip())
        except OSError:
            pass
        return values

    def _read_int(self, path: str) -> int | None:
        try:
            with open(path) as fh:
                return int(fh.read().strip())
        except (OSError, ValueError):
            return None

    def _cleanup_cgroups(self, paths: dict[str, str]) -> list[str]:
        """Nettoyage garanti — appelé depuis un `finally`. Avant `rmdir`
        (qui échoue tant qu'un processus reste membre), on tue explicitement
        tout pid encore listé dans `cgroup.procs` — filet de sécurité
        indépendant du kill par groupe de processus (`_kill_process_group`),
        au cas où un futur workload changerait son propre pgid. Retourne les
        échecs (jamais ignorés en silence) : l'appelant les remonte et
        empêche un résultat SUCCESS."""
        for path in paths.values():
            self._kill_stragglers(path)
        errors: list[str] = []
        for path in paths.values():
            removed = False
            last: OSError | None = None
            for _ in range(20):  # le noyau peut retarder la sortie d'un processus tout juste tué
                try:
                    os.rmdir(path)
                    removed = True
                    break
                except FileNotFoundError:
                    removed = True
                    break
                except OSError as exc:
                    last = exc
                    time.sleep(0.05)
            if not removed:
                errors.append(f"{path} non supprimé ({last})")
        return errors

    def _kill_stragglers(self, cgroup_path: str) -> None:
        try:
            with open(os.path.join(cgroup_path, "cgroup.procs")) as fh:
                pids = [int(line) for line in fh if line.strip().isdigit()]
        except OSError:
            return
        for pid in pids:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

    # -- classification ---------------------------------------------------

    def _classify(
        self, *, exit_code: int | None, signal_num: int | None, timed_out: bool,
        oom: bool, pid_limit_hit: bool, stderr: str, cancelled: bool = False,
    ) -> ExecutionStatus:
        # Vérifié avant timeout/signal : une annulation explicite (Scheduler,
        # étape 8) est un drapeau constaté, pas deviné depuis un signal 9 —
        # qui coïncide autrement avec RESOURCE_LIMIT_EXCEEDED ci-dessous.
        if cancelled:
            return ExecutionStatus.CANCELLED
        if timed_out:
            return ExecutionStatus.TIMEOUT
        if pid_limit_hit:
            return ExecutionStatus.PROCESS_LIMIT_EXCEEDED
        if oom:
            return ExecutionStatus.OOM_KILLED
        if signal_num == 24:  # SIGXCPU
            return ExecutionStatus.RESOURCE_LIMIT_EXCEEDED
        if signal_num == 9:
            return ExecutionStatus.RESOURCE_LIMIT_EXCEEDED
        if "No space left on device" in stderr:
            return ExecutionStatus.DISK_LIMIT_EXCEEDED
        if "Network is unreachable" in stderr or "Name or service not known" in stderr:
            return ExecutionStatus.NETWORK_DENIED
        if exit_code == 0:
            return ExecutionStatus.SUCCESS
        return ExecutionStatus.FAILED

    def _error_summary(self, status: ExecutionStatus, stderr: str) -> str:
        tail = stderr.strip().splitlines()[-1] if stderr.strip() else ""
        return f"{status.value}" + (f" — {tail}" if tail else "")
