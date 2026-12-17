"""MemoryService — écriture/lecture de connaissances avec provenance.

Tranche minimale et réelle de l'étape 9 (MemoryProvider, registre :
PLANNED -> STUB). Réutilise entièrement le PolicyEngine existant — AUCUNE
règle de permission en dur ici, et **aucune modification de
`apex.policy`** : les trois actions nécessaires (`WRITE_OWN_MEMORY`,
`READ_SHARED_MEMORY`, `PROMOTE_MEMORY_TO_SHARED`) sont déjà déclarées, déjà
allouées par sujet dans `DEFAULT_ALLOWLIST`, déjà testées (notamment
`test_promote_memory_to_shared_is_granted_to_no_one_by_default`, qui garantit
que `promote_to_shared` échoue pour tout sujet tant que l'allow-list par
défaut n'est pas explicitement étendue).

**Immuabilité** : `write()` insère toujours une ligne neuve. `revise()`
insère une NOUVELLE ligne (`supersedes_id`) et refuse de réviser un
enregistrement déjà révisé (chaîne de révisions strictement linéaire — pas
de branchement dans cette tranche minimale). `promote_to_shared()` est la
SEULE mutation en place, et porte uniquement sur la visibilité — jamais sur
le contenu, la provenance ou la confiance de la connaissance elle-même.
Chaque mutation du service et ses deux traces partagent une transaction.

**Aucune dépendance vers `apex.scheduler`, `apex.sandbox`, `apex.agents`,
`apex.missions`** — ce service est appelable directement, comme
`MissionService` l'était avant l'étape 7. Le raccordement « une mission
alimente automatiquement la mémoire » reste une extension future, hors
périmètre de cette étape.
"""

from __future__ import annotations

from typing import Any

from apex.memory.model import (
    MemoryKind,
    MemoryRecord,
    MemoryRelation,
    MemoryVisibility,
    RelationType,
    VerificationStatus,
)
from apex.memory.repository import MemoryJournal, MemoryRepository
from apex.memory.revision import MemoryRevisionConflict
from apex.policy.engine import PolicyEngine
from apex.policy.model import Action, Subject


class MemoryService:
    def __init__(self, session_factory: Any, *, policy: PolicyEngine | None = None) -> None:
        self.policy = policy or PolicyEngine()
        self._repo = MemoryRepository(session_factory)

    # -- écriture ------------------------------------------------------------

    def write(
        self,
        *,
        kind: MemoryKind,
        content: str,
        source: str,
        created_by: Subject,
        domain: str | None = None,
        confidence: float = 0.5,
        verification_status: VerificationStatus = VerificationStatus.UNCERTAIN,
        evidence_for: tuple[str, ...] = (),
        evidence_against: tuple[str, ...] = (),
        external_provenance: bool = False,
        external_source: str | None = None,
    ) -> MemoryRecord:
        self.policy.authorize(created_by, Action.WRITE_OWN_MEMORY)
        record = MemoryRecord.new(
            kind=kind, content=content, source=source, created_by=created_by.value, domain=domain,
            confidence=confidence, verification_status=verification_status,
            evidence_for=evidence_for, evidence_against=evidence_against,
            external_provenance=external_provenance, external_source=external_source,
        )
        journal = self._journal(
            actor=created_by, action="memory.written",
            event_details={"record_kind": record.kind.value}, audit_details={},
        )
        self._repo.create_record(record, journal=journal)
        return record

    def revise(
        self,
        record_id: str,
        *,
        requested_by: Subject,
        content: str,
        source: str,
        confidence: float = 0.5,
        verification_status: VerificationStatus = VerificationStatus.UNCERTAIN,
        evidence_for: tuple[str, ...] = (),
        evidence_against: tuple[str, ...] = (),
        external_provenance: bool = False,
        external_source: str | None = None,
    ) -> MemoryRecord:
        """Crée une NOUVELLE ligne qui supersède `record_id` — jamais une
        mutation de la ligne existante. Refuse si `record_id` a déjà un
        successeur : la chaîne de révisions reste strictement linéaire dans
        cette tranche minimale (pas de branchement). La contrainte unique SQL
        protège également la course entre la vérification et l'INSERT."""
        self.policy.authorize(requested_by, Action.WRITE_OWN_MEMORY)
        original = self._repo.get_record(record_id)
        if original is None:
            raise LookupError(f"MemoryRecord « {record_id} » introuvable")
        if self._repo.has_successor(record_id):
            raise MemoryRevisionConflict(
                f"MemoryRecord « {record_id} » a déjà été révisé — chaîne de révisions linéaire, "
                "pas de branchement"
            )
        revised = MemoryRecord.new(
            kind=original.kind, content=content, source=source, created_by=requested_by.value,
            domain=original.domain, confidence=confidence, verification_status=verification_status,
            evidence_for=evidence_for, evidence_against=evidence_against,
            external_provenance=external_provenance, external_source=external_source,
            supersedes_id=record_id,
        )
        details = {"supersedes_id": record_id}
        journal = self._journal(actor=requested_by, action="memory.revised",
                                event_details=details, audit_details=details)
        self._repo.create_record(revised, journal=journal)
        return revised

    def promote_to_shared(self, record_id: str, *, requested_by: Subject) -> MemoryRecord:
        """Acte explicite et audité — jamais un droit par défaut (§2.5).
        `Action.PROMOTE_MEMORY_TO_SHARED` n'est accordée à personne dans
        `DEFAULT_ALLOWLIST` : cet appel échoue pour tout sujet tant qu'une
        allow-list personnalisée ne l'accorde pas explicitement."""
        self.policy.authorize(requested_by, Action.PROMOTE_MEMORY_TO_SHARED)
        record = self._repo.get_record(record_id)
        if record is None:
            raise LookupError(f"MemoryRecord « {record_id} » introuvable")
        journal = self._journal(actor=requested_by, action="memory.promoted_to_shared",
                                event_details={}, audit_details={})
        promoted = self._repo.promote_to_shared(record_id, journal=journal)
        if not promoted:
            raise ValueError(
                f"MemoryRecord « {record_id} » n'est plus OWN (déjà promu, ou état inattendu) "
                "— promotion refusée"
            )
        updated = self._repo.get_record(record_id)
        assert updated is not None
        return updated

    # -- lecture -------------------------------------------------------------

    def get(self, record_id: str) -> MemoryRecord | None:
        return self._repo.get_record(record_id)

    def read_shared(self, *, requested_by: Subject, limit: int = 200) -> list[MemoryRecord]:
        self.policy.authorize(requested_by, Action.READ_SHARED_MEMORY)
        return self._repo.list_records(visibility=MemoryVisibility.SHARED.value, limit=limit)

    # -- relations SUPPORTS/CONTRADICTS --------------------------------------

    def relate(
        self,
        *,
        source_id: str,
        target_id: str,
        relation: RelationType,
        provenance: str,
        requested_by: Subject,
        confidence: float | None = None,
    ) -> MemoryRelation:
        """Relie deux `MemoryRecord` EXISTANTS — jamais une référence
        pendante. Réutilise `Action.WRITE_OWN_MEMORY` (créer un lien est un
        acte d'écriture mémoire comme un autre, pas une catégorie séparée —
        aucune nouvelle action PolicyEngine introduite par cette étape)."""
        self.policy.authorize(requested_by, Action.WRITE_OWN_MEMORY)
        if self._repo.get_record(source_id) is None:
            raise LookupError(f"MemoryRecord source « {source_id} » introuvable")
        if self._repo.get_record(target_id) is None:
            raise LookupError(f"MemoryRecord cible « {target_id} » introuvable")
        rel = MemoryRelation.new(
            source_id=source_id, target_id=target_id, relation=relation, provenance=provenance,
            created_by=requested_by.value, confidence=confidence,
        )
        details = {"source_id": source_id, "target_id": target_id, "relation": relation.value}
        journal = self._journal(actor=requested_by, action="memory.related",
                                event_details=details, audit_details=details)
        self._repo.create_relation(rel, journal=journal)
        return rel

    def list_relations_for(self, record_id: str, limit: int = 200) -> list[MemoryRelation]:
        return self._repo.list_relations_for(record_id, limit=limit)

    # -- internes -----------------------------------------------------------

    def _journal(
        self, *, actor: Subject, action: str,
        event_details: dict[str, Any], audit_details: dict[str, Any],
    ) -> MemoryJournal:
        # Keep the existing audit permission, but require it before mutation.
        # The repository persists the mutation, event and audit in one session.
        self.policy.authorize(Subject.CORE, Action.WRITE_AUDIT_LOG)
        return MemoryJournal(
            actor=actor.value, action=action,
            event_details=event_details, audit_details=audit_details,
        )
