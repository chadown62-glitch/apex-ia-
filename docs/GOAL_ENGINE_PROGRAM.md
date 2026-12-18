# APEX — Programme transversal de réalisation et qualité

**Décision de direction : 18 décembre 2026. Priorité P0.**

Le moteur d'objectifs constitue un chantier architectural permanent, au même
rang de priorité que la mémoire sémantique et le transfert neuronal. Il ne
s'agit ni d'une mission isolée ni d'un remplacement du modèle principal.
Son rôle est de rendre les résultats mesurables, justifiables et révisables
sur l'ensemble des spécialités APEX.

## Interfaces et responsabilités

- Contrat d'objectif : livrable, métriques par domaine, seuils, référence,
  critères d'acceptation et limites approuvés avant l'évaluation.
- Planification : décomposition en travaux contrôlés par les composants
  existants; aucune modification de l'autorisation par le moteur de qualité.
- Réflexion : hypothèses, écarts et propositions de correction inscrits dans
  des résultats consultatifs. Une proposition n'est pas une preuve.
- Réalisation : demeure sous le contrôle de MissionService, PolicyEngine,
  AgentRuntime et SandboxProvider. Le prototype ne lance aucune action.
- Jugement : observations objectives et vérifiées, évaluateurs spécialisés,
  contrôles indépendants et critique consultative. Aucune moyenne ne doit
  compenser un défaut bloquant. Les permissions ne dépendent pas du score.
- Revue : seuils atteints signifie dossier éligible à la validation humaine,
  et non mission terminée ou promotion automatique d'une compétence.

Les exigences doivent être propres au livrable : par exemple, pour une
documentation technique, fidélité aux sources, couverture des exigences et
clarté ; pour un modèle 3D, conformité géométrique et critères visuels
qualifiés ; pour une expérimentation scientifique, protocole, reproductibilité,
comparaison avec référence et limites. Ces exemples ne sont pas des profils
déjà calibrés ou automatisés.

## Jalons vérifiables

| ID | Travail | Statut | Critère de sortie |
|---|---|---|---|
| GOAL-001–004 | Noyau de contrat et décision | Prototype testé (E095) | Contrat figé, limites, refus des preuves inconnues, non-régression mesurée |
| GOAL-009 | Liaison contrat, référence, run, sources et protocole | Prototype testé (E095-R2) | Échec fermé sur discordances, doublons de preuve par critère |
| GOAL-005 | Adaptation JudgeTier | À faire | Authentification des producteurs, preuves vérifiées, compatibilité avec OracleProvider |
| GOAL-006 | Étalonnage et qualification | À faire | Jeux de validation indépendants, faux positifs/négatifs et désaccords publiés |
| GOAL-007 | Interface et persistance | À faire | Historique durable, états visibles, annulation et contrôle des accès |
| GOAL-008 | Intégration APEX | À faire | Intégration contrôlée ne modifiant pas les règles existantes, CI intégrale |
| GOAL-010 | Suivi permanent du programme | En cours | Chaque évolution expose preuves, limites, changement de contrat et régressions |

## E095-R2 — état réellement démontré

Le nouveau module `apex/goal_evidence.py` est une frontière de validation
pure et expérimentale. Il impose une référence SHA-256 initiale et rattache
les observations à un identifiant d'évaluation, à l'empreinte canonique du
contrat et aux sources/protocoles préenregistrés. Des preuves identiques
entre juges d'un même critère sont refusées. Les rapports restent en mémoire.

Les identifiants déclarés et empreintes ne prouvent pas l'origine réelle
des observations. Le futur adaptateur de confiance doit vérifier la provenance
et l'indépendance effective. E095-R2 n'authentifie pas les juges, n'est pas un
moteur d'exécution ni un système de persistance et ne change aucun droit.

**Tests locaux : 37 réussis (23 E095 + 14 E095-R2).** Les tests sont des
simulations et la suite APEX complète n'a pas été exécutée.
La PR #34 reste en brouillon. Une annonce de qualité production ou de zéro
régression universelle serait prématurée.

Références : [conception E095](GOAL_QUALITY.md),
[PR 34](https://github.com/chadown62-glitch/apex-ia-/pull/34).
