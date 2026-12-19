# APEX feature traceability matrix

Generated from `apex/feature_matrix.py` (issue #78); do not edit by hand. Regenerate with `python -m apex.feature_matrix > docs/FEATURE_MATRIX.md`.

Status: **in_menu** usable from the panel; **read_only** visible in the panel but the action is not available from APEX; **offline** library/CLI candidate with automated tests, not in the panel (not a finished user feature); **planned** nothing usable yet. **No item is owner-validated.**

Totals: 1 in_menu, 5 read_only, 25 offline, 19 planned (of 50).

| ID | Priority | 1st batch | Title | Domain | Status | Menu | Evidence | Missing |
|---|---|---|---|---|---|---|---|---|
| APEX-RD-001 | P0 |  | Fine-tuning SFT supervisé par domaine | Spécialisation et entraînement | offline | — | [E120](READINESS_E120.md) | Préparation hors ligne seulement : aucun entraînement réel, aucune commande dans le panneau. |
| APEX-RD-002 | P0 |  | LoRA | Spécialisation et entraînement | offline | — | [E121](READINESS_E121.md), [E122](READINESS_E122.md) | Contrôle d'intégrité et de compatibilité des adaptateurs ; aucun entraînement LoRA réel. |
| APEX-RD-003 | P0 |  | QLoRA | Spécialisation et entraînement | offline | — | [E109_E110](READINESS_E109_E110.md), [E120](READINESS_E120.md) | Préflight mémoire déclaré seulement ; aucun entraînement quantifié réel ni mesure de pic. |
| APEX-RD-004 | P2 |  | Apprentissage par préférences (DPO) | Spécialisation et entraînement | planned | — | — | Rien de livré. |
| APEX-RD-005 | P2 |  | Distillation supervisée de résultats validés | Spécialisation et entraînement | planned | — | — | Rien de livré. |
| APEX-RD-006 | P1 |  | Curriculum | Spécialisation et entraînement | offline | — | — | Module historique de stratégie, sans recette ni accès depuis le panneau. |
| APEX-RD-007 | P0 |  | Rejeu d'exemples historiques et tests de rétention | Spécialisation et entraînement | offline | — | [E124](READINESS_E124.md) | Audit de rétention sur cas fixes ; pas de mesure réelle d'oubli après entraînement. |
| APEX-RD-008 | P0 | yes | Registre d'adaptateurs versionnés | Spécialisation et entraînement | offline | — | [E121](READINESS_E121.md), [E122](READINESS_E122.md) | Manifeste et empreintes ; ni activation ni restauration, rien dans le panneau. |
| APEX-RD-009 | P0 | yes | Usine de corpus | Spécialisation et entraînement | offline | — | [E096](READINESS_E096.md), [E109_E110](READINESS_E109_E110.md), [E129](READINESS_E129.md), [E130](READINESS_E130.md) | Séparation, déduplication et profils en CLI ; pas d'écran d'import de corpus. |
| APEX-RD-010 | P1 |  | Données synthétiques vérifiées | Spécialisation et entraînement | planned | — | — | Rien de livré. |
| APEX-RD-011 | P1 |  | Apprentissage actif | Spécialisation et entraînement | planned | — | — | Rien de livré. |
| APEX-RD-012 | P1 | yes | Carte de compétences | Amélioration et évaluations | offline | — | [E102_E104](READINESS_E102_E104.md) | Profils sur données synthétiques ; pas de carte par domaine dans le panneau. |
| APEX-RD-013 | P2 |  | Transfert de représentations | Spécialisation et entraînement | planned | — | — | Rien de livré. |
| APEX-RD-014 | P2 |  | Réutilisation de méthodes et exemples certifiés entre domaines | Spécialisation et entraînement | planned | — | — | Rien de livré. |
| APEX-RD-015 | P1 | yes | Expériences appariées, ablations et suivi des gains par coût | Amélioration et évaluations | offline | — | [E096](READINESS_E096.md), [E123](READINESS_E123.md), [E133](READINESS_E133.md) | Comparaisons sur doubles ; aucune comparaison réelle avec et sans APEX sur un modèle local. |
| APEX-RD-016 | P0 | yes | Mémoire sémantique à trois périmètres | Mémoire et contexte | offline | — | [E097](READINESS_E097.md), [E116](READINESS_E116.md), [E138](READINESS_E138.md) | Service et règles d'accès testés ; non branché à la discussion, pas d'écran mémoire. |
| APEX-RD-017 | P1 | yes | Recherche hybride lexicale et vectorielle | Mémoire et contexte | offline | — | [E135](READINESS_E135.md), [E136](READINESS_E136.md), [E141](READINESS_E141.md), [E145](READINESS_E145.md) | Classement et évaluation hors ligne ; vrais embeddings (BGE-M3) à qualifier sur le PC cible. |
| APEX-RD-018 | P1 |  | Reranking par pertinence et preuve | Mémoire et contexte | offline | — | [E141](READINESS_E141.md) | Reclassement hybride borné par un seuil cosinus ; pas de reranker dédié mesuré. |
| APEX-RD-019 | P2 |  | Graphe de connaissances versionné | Mémoire et contexte | planned | /memory-knowledge-graph | [E119](READINESS_E119.md) | Seule la propagation linéaire des révisions existe ; la page du menu est un emplacement prévu. |
| APEX-RD-020 | P0 | yes | Provenance, expiration, révisions et suppression contrôlée | Mémoire et contexte | offline | — | [E097](READINESS_E097.md), [E119](READINESS_E119.md) | Testé sur fixtures et SQLite ; pas d'écran, PostgreSQL réel non qualifié. |
| APEX-RD-021 | P0 | yes | Rappel calibré avec abstention | Mémoire et contexte | offline | — | [E097](READINESS_E097.md), [E102_E104](READINESS_E102_E104.md), [E145](READINESS_E145.md), [E150](READINESS_E150.md) | Rappel et abstention évalués sur jeux étiquetés ; non branché à la discussion. |
| APEX-RD-022 | P0 | yes | Contrats d'objectifs et critères d'acceptation figés | Objectifs et livrables | offline | — | [E106_E108](READINESS_E106_E108.md) | Contrats déterministes en CLI ; pas de création de contrat dans le panneau. |
| APEX-RD-023 | P2 |  | Décomposition de livrables en étapes autorisées | Objectifs et livrables | planned | /mission-center | — | Le Mission Center gère des missions et dépendances saisies à la main ; pas de décomposition. |
| APEX-RD-024 | P0 | yes | Cycles bornés de réflexion et de révision | Objectifs et livrables | offline | — | [E106_E108](READINESS_E106_E108.md) | Revue mécanique de texte en CLI ; aucun cycle avec un modèle local depuis le panneau. |
| APEX-RD-025 | P0 | yes | Comparaison de plusieurs propositions de solution | Objectifs et livrables | offline | — | [E106_E108](READINESS_E106_E108.md) | Comparaison de candidats fournis, hors panneau. |
| APEX-RD-026 | P0 | yes | Conservation de la meilleure version mesurée | Objectifs et livrables | offline | — | [E106_E108](READINESS_E106_E108.md) | Hors panneau ; pas d'historique de versions de livrable. |
| APEX-RD-027 | P0 | yes | Arrêt sur stagnation, budget ou annulation | Objectifs et livrables | read_only | /chat | [E106_E108](READINESS_E106_E108.md), [E151](READINESS_E151.md), [E152](READINESS_E152.md) | Dans la discussion : bouton Arrêter, budget de temps. Stagnation et bilan des écarts hors panneau. |
| APEX-RD-028 | P2 |  | Reprise contrôlée à partir d'un jalon | Objectifs et livrables | planned | — | — | Rien de livré. |
| APEX-RD-029 | P0 | yes | Juges objectifs (tests, règles, oracles) | Amélioration et évaluations | offline | — | [E105](READINESS_E105.md), [E132](READINESS_E132.md), [E142](READINESS_E142.md) | Juges et banc technique sur doubles ; pas de lancement d'évaluation depuis le panneau. |
| APEX-RD-030 | P0 | yes | Vérificateurs indépendants | Amélioration et évaluations | offline | — | [E125](READINESS_E125.md) | Audit hors ligne d'accord et d'erreurs partagées sur étiquettes gelées. |
| APEX-RD-031 | P1 |  | Critiques spécialisés consultatifs | Amélioration et évaluations | planned | — | — | Rien de livré. |
| APEX-RD-032 | P0 | yes | Calibration des juges | Amélioration et évaluations | offline | — | [E097](READINESS_E097.md), [E105](READINESS_E105.md) | Calibration sur références synthétiques ; pas de calibration sur modèle réel. |
| APEX-RD-033 | P0 | yes | Garde de non-régression par critère | Amélioration et évaluations | offline | — | [E123](READINESS_E123.md), [E124](READINESS_E124.md), [E128](READINESS_E128.md), [E144](READINESS_E144.md), [E146](READINESS_E146.md) | Comparaisons strictes hors ligne ; pas d'écran de comparaison de builds. |
| APEX-RD-034 | P1 |  | Évaluation finale aveugle | Amélioration et évaluations | planned | — | — | Rien de livré. |
| APEX-RD-035 | P0 | yes | Registre de modèles et comparaison de variantes quantifiées | Modèles | in_menu | /models | [E151](READINESS_E151.md), [E152](READINESS_E152.md), [E133](READINESS_E133.md) | La liste LM Studio (quantification, taille, contexte) est dans le menu ; comparaison de variantes hors panneau. |
| APEX-RD-036 | P0 | yes | Chargement à la demande et déchargement des modèles | Modèles | read_only | /models | [E151](READINESS_E151.md), [E152](READINESS_E152.md) | APEX affiche l'état chargé/non chargé ; le chargement reste fait par LM Studio (JIT). |
| APEX-RD-037 | P1 | yes | Budget de contexte et compression vérifiée | Mémoire et contexte | read_only | /chat | [E152](READINESS_E152.md) | Jauge de contexte mesurée par LM Studio dans la discussion ; compaction à faire (#77). |
| APEX-RD-038 | P1 |  | Cache KV et préfixes exacts | Modèles | planned | — | — | Rien de livré. |
| APEX-RD-039 | P1 |  | Routage par spécialité et coût, avec repli | Modèles | planned | — | — | Rien de livré ; le modèle est choisi à la main dans la discussion. |
| APEX-RD-040 | P0 | yes | Profilage de VRAM, RAM, temps et qualité | Diagnostics et réglages | read_only | /chat | [E101](READINESS_E101.md), [E102_E104](READINESS_E102_E104.md), [E152](READINESS_E152.md) | Temps par réponse mesurés dans la discussion ; VRAM et RAM non mesurées dans le panneau. |
| APEX-RD-041 | P1 |  | Adaptateurs documents et analyse de fichiers | Outils et modules | planned | — | — | Rien de livré ; la discussion est texte seulement. |
| APEX-RD-042 | P1 |  | Modules scientifiques | Outils et modules | planned | — | — | Rien de livré. |
| APEX-RD-043 | P1 |  | Module programmation | Outils et modules | planned | /code-intelligence | — | Page du menu prévue (maquette), aucune fonction. |
| APEX-RD-044 | P2 |  | Module 3D | Outils et modules | planned | /design-studio | — | Page du menu prévue (maquette), aucune fonction. |
| APEX-RD-045 | P2 |  | Module multimodal | Outils et modules | planned | — | — | Rien de livré ; la capacité vision déclarée par LM Studio est affichée, non utilisée. |
| APEX-RD-046 | P0 | yes | Tableau de bord des modèles, qualité et progression | Modèles | read_only | /models | [E127](READINESS_E127.md), [E152](READINESS_E152.md) | Liste des modèles dans le menu ; qualité et progression par domaine seulement en rapport HTML hors ligne. |
| APEX-RD-047 | P0 | yes | Profils de qualité personnalisables | Objectifs et livrables | offline | — | [E106_E108](READINESS_E106_E108.md) | Profils en données ; pas d'éditeur dans le panneau. |
| APEX-RD-048 | P0 | yes | Historique des évaluations et preuves, avec export | Diagnostics et réglages | offline | /features | [E109_E110](READINESS_E109_E110.md), [E126](READINESS_E126.md), [E153](READINESS_E153.md) | Reçus et rapports en CLI ; cette matrice est consultable dans le menu, l'historique non. |
| APEX-RD-049 | P2 |  | Catalogue d'extensions et activation explicite | Outils et modules | planned | — | — | Rien de livré. |
| APEX-RD-050 | P0 | yes | Gestion des versions, validation de publication et restauration | Diagnostics et réglages | offline | — | [E126](READINESS_E126.md), [E128](READINESS_E128.md), [E146](READINESS_E146.md) | Comparaison de déclarations entre builds hors ligne ; ni publication ni restauration. |
