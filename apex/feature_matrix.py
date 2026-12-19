"""Traceability matrix of the 50 approved proposals (E153, issue #78).

One row per APEX-RD item. Each row records the domain it belongs to in the
menu, where it appears in the panel (if anywhere), the backend modules that
implement it, the evidence documents (docs/READINESS_<ref>.md), what is still
missing, and its integration status.

Status vocabulary, deliberately conservative:

- ``in_menu``: usable from the APEX panel end to end, through a real API route.
- ``read_only``: visible in the panel as information or a diagnostic, but the
  action itself is not available from APEX.
- ``offline``: a library or CLI candidate exists with automated tests, but it
  is not reachable from the panel. Per #78, this is not a finished user feature.
- ``planned``: approved, nothing usable yet.

No row is owner-validated: ``owner_validated`` is ``False`` everywhere until
Sandro records a target run. Statuses are declarations reviewed in code, not
measurements; the evidence documents carry the measurements and their limits.
The titles are the short French titles of docs/ROADMAP_50_PROPOSALS.md.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from apex.qualification_register import FIRST_BATCH, PROPOSALS

SCHEMA = "apex.feature-matrix.v1"
STATUSES = ("in_menu", "read_only", "offline", "planned")
DOMAINS = (
    "Discussions",
    "Modèles",
    "Mémoire et contexte",
    "Amélioration et évaluations",
    "Spécialisation et entraînement",
    "Objectifs et livrables",
    "Outils et modules",
    "Diagnostics et réglages",
)


@dataclass(frozen=True)
class Feature:
    id: str
    title: str
    priority: str
    domain: str
    status: str
    menu_route: str | None
    backend: tuple[str, ...]
    evidence: tuple[str, ...]
    missing: str
    owner_validated: bool = False

    @property
    def first_batch(self) -> bool:
        return self.id in FIRST_BATCH

    def to_dict(self) -> dict[str, object]:
        out = asdict(self)
        out["backend"] = list(self.backend)
        out["evidence"] = list(self.evidence)
        out["first_batch"] = self.first_batch
        return out


def _f(
    num: int,
    priority: str,
    title: str,
    domain: str,
    status: str,
    route: str | None,
    backend: tuple[str, ...],
    evidence: tuple[str, ...],
    missing: str,
) -> Feature:
    return Feature(f"APEX-RD-{num:03d}", title, priority, domain, status, route, backend, evidence, missing)


_TRAIN = "Spécialisation et entraînement"
_EVAL = "Amélioration et évaluations"
_MEM = "Mémoire et contexte"
_GOAL = "Objectifs et livrables"
_TOOLS = "Outils et modules"
_MODELS = "Modèles"
_DIAG = "Diagnostics et réglages"

FEATURES: tuple[Feature, ...] = (
    _f(
        1,
        "P0",
        "Fine-tuning SFT supervisé par domaine",
        _TRAIN,
        "offline",
        None,
        ("apex.adapter_preflight", "apex.corpus_preflight"),
        ("E120",),
        "Préparation hors ligne seulement : aucun entraînement réel, aucune commande dans le panneau.",
    ),
    _f(
        2,
        "P0",
        "LoRA",
        _TRAIN,
        "offline",
        None,
        ("apex.adapter_manifest", "apex.adapter_integrity", "apex.adapter_compatibility"),
        ("E121", "E122"),
        "Contrôle d'intégrité et de compatibilité des adaptateurs ; aucun entraînement LoRA réel.",
    ),
    _f(
        3,
        "P0",
        "QLoRA",
        _TRAIN,
        "offline",
        None,
        ("apex.adapter_preflight",),
        ("E109_E110", "E120"),
        "Préflight mémoire déclaré seulement ; aucun entraînement quantifié réel ni mesure de pic.",
    ),
    _f(4, "P2", "Apprentissage par préférences (DPO)", _TRAIN, "planned", None, (), (), "Rien de livré."),
    _f(
        5,
        "P2",
        "Distillation supervisée de résultats validés",
        _TRAIN,
        "planned",
        None,
        (),
        (),
        "Rien de livré.",
    ),
    _f(
        6,
        "P1",
        "Curriculum",
        _TRAIN,
        "offline",
        None,
        ("apex.curriculum",),
        (),
        "Module historique de stratégie, sans recette ni accès depuis le panneau.",
    ),
    _f(
        7,
        "P0",
        "Rejeu d'exemples historiques et tests de rétention",
        _TRAIN,
        "offline",
        None,
        ("apex.repeated_acceptance",),
        ("E124",),
        "Audit de rétention sur cas fixes ; pas de mesure réelle d'oubli après entraînement.",
    ),
    _f(
        8,
        "P0",
        "Registre d'adaptateurs versionnés",
        _TRAIN,
        "offline",
        None,
        ("apex.adapter_manifest",),
        ("E121", "E122"),
        "Manifeste et empreintes ; ni activation ni restauration, rien dans le panneau.",
    ),
    _f(
        9,
        "P0",
        "Usine de corpus",
        _TRAIN,
        "offline",
        None,
        ("apex.corpus_quality", "apex.corpus_preflight", "apex.corpus_profile", "apex.tokenizer_profile"),
        ("E096", "E109_E110", "E129", "E130"),
        "Séparation, déduplication et profils en CLI ; pas d'écran d'import de corpus.",
    ),
    _f(10, "P1", "Données synthétiques vérifiées", _TRAIN, "planned", None, (), (), "Rien de livré."),
    _f(11, "P1", "Apprentissage actif", _TRAIN, "planned", None, (), (), "Rien de livré."),
    _f(
        12,
        "P1",
        "Carte de compétences",
        _EVAL,
        "offline",
        None,
        ("apex.competency_profile",),
        ("E102_E104",),
        "Profils sur données synthétiques ; pas de carte par domaine dans le panneau.",
    ),
    _f(13, "P2", "Transfert de représentations", _TRAIN, "planned", None, (), (), "Rien de livré."),
    _f(
        14,
        "P2",
        "Réutilisation de méthodes et exemples certifiés entre domaines",
        _TRAIN,
        "planned",
        None,
        (),
        (),
        "Rien de livré.",
    ),
    _f(
        15,
        "P1",
        "Expériences appariées, ablations et suivi des gains par coût",
        _EVAL,
        "offline",
        None,
        ("apex.paired_quality", "apex.repeated_acceptance", "apex.technical_comparison"),
        ("E096", "E123", "E133"),
        "Comparaisons sur doubles ; aucune comparaison réelle avec et sans APEX sur un modèle local.",
    ),
    _f(
        16,
        "P0",
        "Mémoire sémantique à trois périmètres",
        _MEM,
        "offline",
        None,
        ("apex.memory", "apex.memory_context"),
        ("E097", "E116", "E138"),
        "Service et règles d'accès testés ; non branché à la discussion, pas d'écran mémoire.",
    ),
    _f(
        17,
        "P1",
        "Recherche hybride lexicale et vectorielle",
        _MEM,
        "offline",
        None,
        ("apex.memory_vector_context", "apex.memory_mode_eval"),
        ("E135", "E136", "E141", "E145"),
        "Classement et évaluation hors ligne ; vrais embeddings (BGE-M3) à qualifier sur le PC cible.",
    ),
    _f(
        18,
        "P1",
        "Reranking par pertinence et preuve",
        _MEM,
        "offline",
        None,
        ("apex.memory_vector_context",),
        ("E141",),
        "Reclassement hybride borné par un seuil cosinus ; pas de reranker dédié mesuré.",
    ),
    _f(
        19,
        "P2",
        "Graphe de connaissances versionné",
        _MEM,
        "planned",
        "/memory-knowledge-graph",
        (),
        ("E119",),
        "Seule la propagation linéaire des révisions existe ; la page du menu est un emplacement prévu.",
    ),
    _f(
        20,
        "P0",
        "Provenance, expiration, révisions et suppression contrôlée",
        _MEM,
        "offline",
        None,
        ("apex.memory",),
        ("E097", "E119"),
        "Testé sur fixtures et SQLite ; pas d'écran, PostgreSQL réel non qualifié.",
    ),
    _f(
        21,
        "P0",
        "Rappel calibré avec abstention",
        _MEM,
        "offline",
        None,
        ("apex.memory_context", "apex.memory_recall_eval"),
        ("E097", "E102_E104", "E145", "E150"),
        "Rappel et abstention évalués sur jeux étiquetés ; non branché à la discussion.",
    ),
    _f(
        22,
        "P0",
        "Contrats d'objectifs et critères d'acceptation figés",
        _GOAL,
        "offline",
        None,
        ("apex.goal_quality", "apex.goal_evidence"),
        ("E106_E108",),
        "Contrats déterministes en CLI ; pas de création de contrat dans le panneau.",
    ),
    _f(
        23,
        "P2",
        "Décomposition de livrables en étapes autorisées",
        _GOAL,
        "planned",
        "/mission-center",
        ("apex.missions",),
        (),
        "Le Mission Center gère des missions et dépendances saisies à la main ; pas de décomposition.",
    ),
    _f(
        24,
        "P0",
        "Cycles bornés de réflexion et de révision",
        _GOAL,
        "offline",
        None,
        ("apex.text_review", "apex.goal_quality"),
        ("E106_E108",),
        "Revue mécanique de texte en CLI ; aucun cycle avec un modèle local depuis le panneau.",
    ),
    _f(
        25,
        "P0",
        "Comparaison de plusieurs propositions de solution",
        _GOAL,
        "offline",
        None,
        ("apex.goal_quality",),
        ("E106_E108",),
        "Comparaison de candidats fournis, hors panneau.",
    ),
    _f(
        26,
        "P0",
        "Conservation de la meilleure version mesurée",
        _GOAL,
        "offline",
        None,
        ("apex.goal_quality",),
        ("E106_E108",),
        "Hors panneau ; pas d'historique de versions de livrable.",
    ),
    _f(
        27,
        "P0",
        "Arrêt sur stagnation, budget ou annulation",
        _GOAL,
        "read_only",
        "/chat",
        ("apex.goal_quality", "apex.local_chat"),
        ("E106_E108", "E151", "E152"),
        "Dans la discussion : bouton Arrêter, budget de temps."
        " Stagnation et bilan des écarts hors panneau.",
    ),
    _f(28, "P2", "Reprise contrôlée à partir d'un jalon", _GOAL, "planned", None, (), (), "Rien de livré."),
    _f(
        29,
        "P0",
        "Juges objectifs (tests, règles, oracles)",
        _EVAL,
        "offline",
        None,
        ("apex.judge", "apex.oracles", "apex.judge_qualification", "apex.technical_acceptance"),
        ("E105", "E132", "E142"),
        "Juges et banc technique sur doubles ; pas de lancement d'évaluation depuis le panneau.",
    ),
    _f(
        30,
        "P0",
        "Vérificateurs indépendants",
        _EVAL,
        "offline",
        None,
        ("apex.judge_panel_audit",),
        ("E125",),
        "Audit hors ligne d'accord et d'erreurs partagées sur étiquettes gelées.",
    ),
    _f(31, "P1", "Critiques spécialisés consultatifs", _EVAL, "planned", None, (), (), "Rien de livré."),
    _f(
        32,
        "P0",
        "Calibration des juges",
        _EVAL,
        "offline",
        None,
        ("apex.judge_calibration", "apex.judge_qualification"),
        ("E097", "E105"),
        "Calibration sur références synthétiques ; pas de calibration sur modèle réel.",
    ),
    _f(
        33,
        "P0",
        "Garde de non-régression par critère",
        _EVAL,
        "offline",
        None,
        ("apex.acceptance_comparison", "apex.repeated_acceptance", "apex.qualification_register_diff"),
        ("E123", "E124", "E128", "E144", "E146"),
        "Comparaisons strictes hors ligne ; pas d'écran de comparaison de builds.",
    ),
    _f(34, "P1", "Évaluation finale aveugle", _EVAL, "planned", None, (), (), "Rien de livré."),
    _f(
        35,
        "P0",
        "Registre de modèles et comparaison de variantes quantifiées",
        _MODELS,
        "in_menu",
        "/models",
        ("apex.local_chat", "apex.technical_comparison"),
        ("E151", "E152", "E133"),
        "La liste LM Studio (quantification, taille, contexte) est"
        " dans le menu ; comparaison de variantes hors panneau.",
    ),
    _f(
        36,
        "P0",
        "Chargement à la demande et déchargement des modèles",
        _MODELS,
        "read_only",
        "/models",
        ("apex.local_chat",),
        ("E151", "E152"),
        "APEX affiche l'état chargé/non chargé ; le chargement reste fait par LM Studio (JIT).",
    ),
    _f(
        37,
        "P1",
        "Budget de contexte et compression vérifiée",
        _MEM,
        "read_only",
        "/chat",
        ("apex.local_chat",),
        ("E152",),
        "Jauge de contexte mesurée par LM Studio dans la discussion ; compaction à faire (#77).",
    ),
    _f(38, "P1", "Cache KV et préfixes exacts", _MODELS, "planned", None, (), (), "Rien de livré."),
    _f(
        39,
        "P1",
        "Routage par spécialité et coût, avec repli",
        _MODELS,
        "planned",
        None,
        (),
        (),
        "Rien de livré ; le modèle est choisi à la main dans la discussion.",
    ),
    _f(
        40,
        "P0",
        "Profilage de VRAM, RAM, temps et qualité",
        _DIAG,
        "read_only",
        "/chat",
        ("apex.local_chat", "apex.inference_metrics", "apex.hardware_snapshot"),
        ("E101", "E102_E104", "E152"),
        "Temps par réponse mesurés dans la discussion ; VRAM et RAM non mesurées dans le panneau.",
    ),
    _f(
        41,
        "P1",
        "Adaptateurs documents et analyse de fichiers",
        _TOOLS,
        "planned",
        None,
        (),
        (),
        "Rien de livré ; la discussion est texte seulement.",
    ),
    _f(42, "P1", "Modules scientifiques", _TOOLS, "planned", None, (), (), "Rien de livré."),
    _f(
        43,
        "P1",
        "Module programmation",
        _TOOLS,
        "planned",
        "/code-intelligence",
        (),
        (),
        "Page du menu prévue (maquette), aucune fonction.",
    ),
    _f(
        44,
        "P2",
        "Module 3D",
        _TOOLS,
        "planned",
        "/design-studio",
        (),
        (),
        "Page du menu prévue (maquette), aucune fonction.",
    ),
    _f(
        45,
        "P2",
        "Module multimodal",
        _TOOLS,
        "planned",
        None,
        (),
        (),
        "Rien de livré ; la capacité vision déclarée par LM Studio est affichée, non utilisée.",
    ),
    _f(
        46,
        "P0",
        "Tableau de bord des modèles, qualité et progression",
        _MODELS,
        "read_only",
        "/models",
        ("apex.local_chat", "apex.qualification_dashboard"),
        ("E127", "E152"),
        "Liste des modèles dans le menu ; qualité et progression"
        " par domaine seulement en rapport HTML hors ligne.",
    ),
    _f(
        47,
        "P0",
        "Profils de qualité personnalisables",
        _GOAL,
        "offline",
        None,
        ("apex.goal_quality",),
        ("E106_E108",),
        "Profils en données ; pas d'éditeur dans le panneau.",
    ),
    _f(
        48,
        "P0",
        "Historique des évaluations et preuves, avec export",
        _DIAG,
        "offline",
        "/features",
        ("apex.qualification_receipt", "apex.qualification_register_report", "apex.feature_matrix"),
        ("E109_E110", "E126", "E153"),
        "Reçus et rapports en CLI ; cette matrice est consultable dans le menu, l'historique non.",
    ),
    _f(
        49,
        "P2",
        "Catalogue d'extensions et activation explicite",
        _TOOLS,
        "planned",
        None,
        (),
        (),
        "Rien de livré.",
    ),
    _f(
        50,
        "P0",
        "Gestion des versions, validation de publication et restauration",
        _DIAG,
        "offline",
        None,
        ("apex.qualification_register", "apex.qualification_register_diff"),
        ("E126", "E128", "E146"),
        "Comparaison de déclarations entre builds hors ligne ; ni publication ni restauration.",
    ),
)


def validate(features: tuple[Feature, ...] = FEATURES) -> None:
    """Raise ``ValueError`` unless the matrix covers exactly the 50 proposals
    with known statuses, domains and consistent routes."""
    ids = [f.id for f in features]
    if len(ids) != len(set(ids)) or set(ids) != PROPOSALS:
        raise ValueError("the matrix must list each of the 50 proposals exactly once")
    for f in features:
        if f.status not in STATUSES or f.domain not in DOMAINS or f.priority not in ("P0", "P1", "P2"):
            raise ValueError(f"{f.id}: unknown status, domain or priority")
        if f.status in ("in_menu", "read_only") and (f.menu_route is None or not f.evidence):
            raise ValueError(f"{f.id}: a feature shown in the menu needs a route and evidence")
        if f.status == "offline" and not f.backend:
            raise ValueError(f"{f.id}: an offline candidate needs its backend module")
        if f.owner_validated:
            raise ValueError(f"{f.id}: no owner validation has been recorded")
        if not f.title.strip() or not f.missing.strip():
            raise ValueError(f"{f.id}: title and missing work are required")


def summary(features: tuple[Feature, ...] = FEATURES) -> dict[str, object]:
    validate(features)
    counts = {status: sum(1 for f in features if f.status == status) for status in STATUSES}
    return {
        "schema": SCHEMA,
        "total": len(features),
        "first_batch_total": len(FIRST_BATCH),
        "by_status": counts,
        "owner_validated": sum(1 for f in features if f.owner_validated),
        "features": [f.to_dict() for f in sorted(features, key=lambda f: f.id)],
    }


def render_markdown(features: tuple[Feature, ...] = FEATURES) -> str:
    """The committed docs/FEATURE_MATRIX.md, regenerated by
    ``python -m apex.feature_matrix > docs/FEATURE_MATRIX.md``."""
    data = summary(features)
    counts = data["by_status"]
    assert isinstance(counts, dict)
    lines = [
        "# APEX feature traceability matrix",
        "",
        "Generated from `apex/feature_matrix.py` (issue #78); do not edit by hand. "
        "Regenerate with `python -m apex.feature_matrix > docs/FEATURE_MATRIX.md`.",
        "",
        "Status: **in_menu** usable from the panel; **read_only** visible in the panel but the action "
        "is not available from APEX; **offline** library/CLI candidate with automated tests, not in the "
        "panel (not a finished user feature); **planned** nothing usable yet. "
        "**No item is owner-validated.**",
        "",
        f"Totals: {counts['in_menu']} in_menu, {counts['read_only']} read_only, "
        f"{counts['offline']} offline, {counts['planned']} planned (of {data['total']}).",
        "",
        "| ID | Priority | 1st batch | Title | Domain | Status | Menu | Evidence | Missing |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for f in sorted(features, key=lambda f: f.id):
        evidence = ", ".join(f"[{ref}](READINESS_{ref}.md)" for ref in f.evidence) or "—"
        lines.append(
            f"| {f.id} | {f.priority} | {'yes' if f.first_batch else ''} | {f.title} | {f.domain} | "
            f"{f.status} | {f.menu_route or '—'} | {evidence} | {f.missing} |"
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    print(render_markdown(), end="")
