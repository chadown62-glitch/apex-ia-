# APEX — Catalogue de 50 propositions de développement

**18 décembre 2026.** Catalogue des 50 propositions approuvées par l'utilisateur, non liste de capacités livrées. Voir le [plan d'exécution et de recette](DELIVERY_PLAN_50.md). Référence : [vision produit](PRODUCT_VISION.md) et ADR-0014. Les travaux expérimentaux existants (PR #33 et #34, programme #35) doivent être qualifiés avant intégration. Les travaux sont soumis aux licences, permissions, isolation et validation existantes.

P0 : fondations et qualification prioritaire ; P1 : enrichissement ; P2 : recherche ou module plus dépendant des ressources. Les priorités sont proposées et non un engagement de livraison. Les boucles restent bornées et les actions externes ne sont pas déclenchées automatiquement par la notation.

## Entraînement et spécialisation

| ID | Priorité | Proposition |
|---|---|---|
| APEX-RD-001 | P0 | Fine-tuning SFT supervisé par domaine : apprentissage sur exemples validés et autorisés. |
| APEX-RD-002 | P0 | LoRA : adaptateurs spécialisés sans écraser les poids de référence. |
| APEX-RD-003 | P0 | QLoRA : expérimentation sur modèles compatibles quantifiés à ressources contraintes. |
| APEX-RD-004 | P2 | Apprentissage par préférences (DPO) sur comparaisons humaines et exemples de qualité. |
| APEX-RD-005 | P2 | Distillation supervisée de résultats validés, sous réserve de licence et de provenance. |
| APEX-RD-006 | P1 | Curriculum : progression contrôlée par difficulté et compétence. |
| APEX-RD-007 | P0 | Rejeu d'exemples historiques et tests de rétention pour limiter l'oubli. |
| APEX-RD-008 | P0 | Registre d'adaptateurs versionnés : comparaison, activation manuelle et restauration. |

## Données et transfert

| ID | Priorité | Proposition |
|---|---|---|
| APEX-RD-009 | P0 | Usine de corpus : normalisation, déduplication, validation et séparation train/test. |
| APEX-RD-010 | P1 | Données synthétiques vérifiées : génération et filtration par oracles ou relecteurs indépendants. |
| APEX-RD-011 | P1 | Apprentissage actif : sélectionner les exemples informatifs à vérifier. |
| APEX-RD-012 | P1 | Carte de compétences : mesure de lacunes par spécialité. |
| APEX-RD-013 | P2 | Transfert de représentations sur tâches compatibles, comparé à référence. |
| APEX-RD-014 | P2 | Réutilisation de méthodes et exemples certifiés entre domaines compatibles. |
| APEX-RD-015 | P1 | Expériences appariées, ablations et suivi des gains par coût. |

## Mémoire et connaissances

| ID | Priorité | Proposition |
|---|---|---|
| APEX-RD-016 | P0 | Mémoire sémantique à trois périmètres : utilisateur, projet, conversation. |
| APEX-RD-017 | P1 | Recherche hybride lexicale et vectorielle. |
| APEX-RD-018 | P1 | Reranking des résultats de recherche par pertinence et preuve. |
| APEX-RD-019 | P2 | Graphe de connaissances versionné, avec sources et contradiction. |
| APEX-RD-020 | P0 | Provenance, expiration, révisions et suppression contrôlée. |
| APEX-RD-021 | P0 | Rappel calibré avec abstention et vérification de disponibilité. |

## Moteur d'objectifs et travail contrôlé

| ID | Priorité | Proposition |
|---|---|---|
| APEX-RD-022 | P0 | Contrats d'objectifs et critères d'acceptation figés et personnalisables. |
| APEX-RD-023 | P2 | Décomposition de livrables en étapes explicitement autorisées. |
| APEX-RD-024 | P0 | Cycles bornés de réflexion et de révision sur livrables locaux. |
| APEX-RD-025 | P0 | Comparaison de plusieurs propositions de solution, sans exécution externe automatique. |
| APEX-RD-026 | P0 | Gestion des versions du livrable et conservation de la meilleure version mesurée. |
| APEX-RD-027 | P0 | Arrêt sur stagnation, budget ou annulation avec bilan des écarts. |
| APEX-RD-028 | P2 | Reprise contrôlée à partir d'un jalon validé et d'un budget approuvé. |

## Juges et qualification

| ID | Priorité | Proposition |
|---|---|---|
| APEX-RD-029 | P0 | Juges objectifs (tests, règles et oracles) adaptés au domaine. |
| APEX-RD-030 | P0 | Vérificateurs indépendants : provenance et protocoles distincts. |
| APEX-RD-031 | P1 | Critiques spécialisés consultatifs : exactitude, clarté, design et couverture. |
| APEX-RD-032 | P0 | Calibration des juges face à des références et revues humaines. |
| APEX-RD-033 | P0 | Garde de non-régression par critère, classe et exemple selon les métriques applicables. |
| APEX-RD-034 | P1 | Évaluation finale aveugle avec données indépendantes, revue humaine en cas d'incertitude. |

## Optimisation et matériel

| ID | Priorité | Proposition |
|---|---|---|
| APEX-RD-035 | P0 | Registre de modèles et comparaison de variantes quantifiées. |
| APEX-RD-036 | P0 | Chargement à la demande et déchargement séquentiel des modèles. |
| APEX-RD-037 | P1 | Allocation du budget de contexte et compression vérifiée. |
| APEX-RD-038 | P1 | Cache KV et préfixes exacts lorsque le runtime et l'isolation le permettent. |
| APEX-RD-039 | P1 | Routage par spécialité et coût, avec repli si modèle indisponible. |
| APEX-RD-040 | P0 | Profilage de VRAM, RAM, temps et qualité ; optimisation sous contrainte. |

## Capacités spécialisées

| ID | Priorité | Proposition |
|---|---|---|
| APEX-RD-041 | P1 | Adaptateurs documents et analyse de fichiers fournis par l'utilisateur. |
| APEX-RD-042 | P1 | Modules scientifiques : calcul local et contrôle de résultats par fonctions déterministes. |
| APEX-RD-043 | P1 | Module programmation : aide à la lecture, génération de projets locaux et tests autorisés. |
| APEX-RD-044 | P2 | Module 3D : propositions de scènes et vérifications des fichiers de projet. |
| APEX-RD-045 | P2 | Module multimodal : analyse d'images et génération via modèles compatibles et autorisés. |

## Pilotage et suivi

| ID | Priorité | Proposition |
|---|---|---|
| APEX-RD-046 | P0 | Tableau de bord des modèles, qualité et progression par domaine. |
| APEX-RD-047 | P0 | Profils de qualité personnalisables par objectif et livrable. |
| APEX-RD-048 | P0 | Historique des évaluations et preuves, avec export structuré. |
| APEX-RD-049 | P2 | Catalogue d'extensions et activation explicite de capacités selon les permissions existantes. |
| APEX-RD-050 | P0 | Gestion des versions, validation de publication et restauration contrôlée. |

## Qualification matérielle

Premier pilote local sur un petit modèle compatible et un corpus de démonstration ; adapter la taille, la quantification et le contexte aux ressources mesurées (RTX 4060 Ti 8 Go et 16 Go RAM annoncés). Les entraînements de grands modèles, la distillation et le transfert intermodèle nécessitent une qualification séparée. Ne pas annoncer des gains de qualité avant comparaison indépendante avec référence sans APEX. Préserver le modèle de base et garder les adaptations séparées.
