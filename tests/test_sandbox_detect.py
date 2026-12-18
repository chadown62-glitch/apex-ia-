"""Tests de détection empirique — apex.sandbox.detect.

Ces tests s'exécutent contre le VRAI noyau de la machine : ils ne mockent
aucun mécanisme, exactement comme le veut la consigne étape 7 ("privilégie
des tests d'intégration réels du noyau plutôt que des mocks"). Le niveau
attendu ici (NAMESPACED) est celui vérifié manuellement pour cette machine
au moment de l'audit — voir apex/sandbox/detect.py pour la garantie que ce
résultat n'est jamais extrapolé à une autre machine.
"""

from __future__ import annotations

import os
import socket
import unittest

from apex.sandbox.detect import (
    _check_cgroups_v1_writable,
    _check_cgroups_v2_writable,
    _check_cgroups_writable,
    cgroup_layout,
    _check_docker_daemon,
    _check_namespaces,
    _check_network_isolation,
    _check_privilege_drop,
    detect_capabilities,
)
from apex.sandbox.model import IsolationLevel


def _docker_daemon_answers_ping() -> bool:
    """Oracle INDÉPENDANT du code testé : `GET /_ping` directement sur le
    socket Unix du démon, sans passer par le CLI `docker` qu'utilise
    `_check_docker_daemon`. Le test compare les deux constats au lieu de
    figer l'état d'une machine particulière."""
    path = "/var/run/docker.sock"
    if not os.path.exists(path):
        return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(5)
            sock.connect(path)
            sock.sendall(b"GET /_ping HTTP/1.0\r\nHost: docker\r\n\r\n")
            reply = sock.recv(256)
    except OSError:
        return False
    status_line = reply.split(b"\r\n", 1)[0]
    return status_line.startswith(b"HTTP/1.") and status_line.split(b" ")[1:2] == [b"200"]


class TestIndividualChecks(unittest.TestCase):
    """Chaque vérification est testée isolément — si l'une d'elles change
    de comportement sur une machine différente, ce test le montre
    directement plutôt que de le masquer derrière le niveau agrégé."""

    def test_namespaces_check_is_real(self) -> None:
        ok, detail = _check_namespaces()
        self.assertTrue(ok, detail)
        self.assertIn("succès", detail)

    def test_cgroups_check_writes_and_removes_a_real_directory(self) -> None:
        """La vérification de la disposition RÉELLE de cette machine (v1 ou
        v2) crée, écrit et supprime un cgroup pour chaque contrôleur."""
        ok, detail, per_controller, layout = _check_cgroups_writable()
        self.assertEqual(layout, cgroup_layout())
        self.assertTrue(ok, detail)
        self.assertEqual(per_controller, {"cpu": True, "memory": True, "pids": True})
        self.assertIn(f"({layout})", detail)

    def test_the_other_layout_is_honestly_reported_unusable(self) -> None:
        """Sur une machine v1, la vérification v2 ne prétend rien (et
        inversement) : aucune disposition n'est supposée."""
        other = _check_cgroups_v2_writable if cgroup_layout() == "v1" else _check_cgroups_v1_writable
        ok, detail, _per_controller = other()
        self.assertFalse(ok)
        self.assertTrue(detail)

    def test_privilege_drop_actually_changes_uid(self) -> None:
        ok, detail = _check_privilege_drop()
        self.assertTrue(ok, detail)
        self.assertIn("65534", detail)

    def test_network_isolation_actually_blocks_a_connection(self) -> None:
        ok, detail = _check_network_isolation()
        self.assertTrue(ok, detail)

    def test_docker_daemon_is_honestly_reported(self) -> None:
        """Le constat doit correspondre à l'état RÉEL du démon, établi par un
        oracle indépendant (socket, pas le CLI) — joignable sur un runner
        GitHub, absent sur la machine de développement d'origine."""
        ok, detail = _check_docker_daemon()
        self.assertEqual(ok, _docker_daemon_answers_ping(), detail)
        self.assertTrue(detail)


class TestDetectCapabilities(unittest.TestCase):
    def test_this_machine_reaches_namespaced(self) -> None:
        report = detect_capabilities()
        self.assertIs(report.level, IsolationLevel.NAMESPACED)
        self.assertTrue(report.is_available)
        # Le detail doit explicitement DÉMENTIR ces deux qualificatifs, jamais
        # les affirmer sans négation — voir §1 de la consigne étape 7.
        detail = report.detail.lower()
        self.assertIn("pas container-grade", detail)
        self.assertNotIn("fully isolated", detail)

    def test_report_never_claims_seccomp_or_docker_on_this_machine(self) -> None:
        """Honnêteté : Docker n'est déclaré joignable que s'il l'est réellement
        (oracle indépendant), et aucun seccomp EXPLOITABLE par ce code n'existe
        — le rapport doit le dire, jamais optimiste par défaut. (libseccomp.so existe sur cette machine, mais sans binding
        Python il est inutilisable : « disponible » doit refléter ce qui est
        réellement exploitable, pas la présence d'un fichier sur le disque —
        bug trouvé et corrigé par ce test.)"""
        report = detect_capabilities()
        self.assertEqual(report.docker_daemon_reachable, _docker_daemon_answers_ping())
        self.assertFalse(report.seccomp_available)
        # Deux constats négatifs honnêtes selon la machine : bibliothèque
        # présente sans binding Python, ou rien du tout.
        self.assertRegex(report.facts["seccomp"], "non exploitable|ni module")

    def test_facts_are_populated_for_every_check(self) -> None:
        report = detect_capabilities()
        for key in (
            "namespaces", "cgroups", "cgroups_version", "privilege_drop",
            "network_isolation", "docker_daemon", "seccomp",
        ):
            with self.subTest(key=key):
                self.assertIn(key, report.facts)
                self.assertTrue(report.facts[key])


if __name__ == "__main__":
    unittest.main()
