# Objectifs APEX — qualification des résultats (E095)

**Statut :** prototype de domaine, isolé du runtime. 18 décembre 2026.

## Vision

Transformer une demande en contrat de résultat fixe. Une mission peut être
décomposée en tâches bornées et produire des candidats. L'évaluation fournit
les écarts mesurés; un travail de révision peut ensuite être demandé. Ni la
réflexion ni le résultat d'un modèle ne valent preuve de réussite.

```mermaid
flowchart TD
  A[Objectif et critères approuvés] --> B[Candidat fourni]
  B --> C[Tests et observations indépendantes]
  C --> D{Gate expérimental}
  D -->|Objectifs atteints| E[REVIEW humaine existante]
  D -->|Écarts mesurés| F[Révision locale autorisée]
  F --> B
  D -->|Budget, stagnation ou preuve inconnue| G[Arrêt et bilan]
```

Le diagramme décrit la cible. E095 implémente uniquement D, avec une collection
d'observations déjà obtenues. Il ne lance pas lui-même B, C ou F.

## Contrat et paliers

| Palier | Minimum par critère | Nombre minimal de juges nommés par critère |
| --- | ---: | ---: |
| Standard | 70/100 | 1 |
| Avancé | 85/100 | 2 |
| Expert | 95/100 | 2 |

Seuils initiaux proposés, non calibrés sur une population réelle. Toute mission
peut définir des seuils plus stricts (jusqu'à 100) et des critères spécifiques.
Un score 100 n'implique pas que tous les défauts possibles aient été testés.
Les critères, le panel, le maximum d'itérations (1–50) et le seuil de
stagnation sont figés avant le premier essai. Aucun résultat ne peut baisser
les exigences. Le contrat porte sur un objectif autorisé, pas sur un droit à
agir sans limite.

## Jugement et décisions

- Chaque observation est associée à SHA-256 du candidat, critère, juge nommé,
  score entier et référence de preuve. Les observations manquantes, inconnues,
  étrangères ou dupliquées bloquent le gate. Une référence n'est pas une
  authentification; le futur adaptateur de confiance doit vérifier sa réalité.
- La note du critère est le minimum des notes de ses juges obligatoires, jamais
  une moyenne compensatoire. Un candidat est rejeté si un score individuel
  d'un juge baisse relativement au meilleur candidat conservé.
- Le premier candidat complètement évalué devient la référence provisoire;
  ce n'est pas une garantie de non-régression relative au produit existant.
  Conserver une référence produit indépendante pour la qualification réelle.
- L'historique en mémoire retient scores, motifs et preuves valides.
- REVIEW signifie qualité suffisante selon ce contrat, pas Mission.COMPLETED.
  La validation humaine continue de relever de MissionService.
- Un budget épuisé, une stagnation, une annulation ou une preuve inconnue
  clôturent l'évaluation sans déclarer la mission réussie. Pas de relance
  automatique, d'extension de budget ni de modification des droits.

## Intégration future

APEX possède déjà MissionService, AgentRuntime, PolicyEngine, SandboxProvider,
SchedulerService et JudgeTier. Tier 0 délègue à OracleProvider; Tier 1 et Tier 2
sont actuellement PLANNED. E095 ne les remplace pas et n'invente pas de jugement
LLM réel. Le Critic reste consultatif conformément à l'architecture existante.
L'indépendance effective requiert des sources et protocoles distincts, pas
simplement des identifiants distincts.

| ID | Travail | Statut |
| --- | --- | --- |
| GOAL-001 | Contrat figé et niveaux ajustables | Prototype testé |
| GOAL-002 | Évaluation multi-critères et refus des preuves incomplètes | Prototype testé |
| GOAL-003 | Protection contre la régression par juge | Prototype testé |
| GOAL-004 | Budget d'itérations, stagnation, annulation et historique | Prototype testé |
| GOAL-005 | Adaptation JudgeTier / évaluations indépendantes vérifiables | À faire |
| GOAL-006 | Mesure qualitative réelle, calibration des scores et évaluation aveugle | À faire |
| GOAL-007 | Interface utilisateur, persistance, reprise contrôlée et qualification | À faire |
| GOAL-008 | Intégration au flux MissionService / PolicyEngine existant | À faire |

Le prototype ne dispose ni d'accès aux outils, ni de shell/réseau, ni de boucle
d'exécution externe et ne modifie aucun poids, slot mémoire ou fichier APEX
existant. Les actions futures devront passer par les mécanismes déjà autorisés,
avec limites, arrêt contrôlé et approbations requises.

## Preuves

`python -m unittest discover -s tests -p test_goal_quality.py -v`

23 tests locaux du prototype, dont une campagne déterministe sur 100 graines
(au maximum 10 candidats fictifs par graine), et compilation Python réussie.
Ces tests utilisent exclusivement des observations synthétiques, sans LLM, sans
juges réels et sans exécution de tâches externes. La suite intégrale APEX et
les validations d'intégration restent à exécuter. Ne pas fusionner sur la seule
base de ces tests.

## Programme architectural permanent (E095-R2)

Le registre de direction [GOAL_ENGINE_PROGRAM.md](GOAL_ENGINE_PROGRAM.md)
établit le moteur d'objectifs comme pilier transversal P0. Le module
`apex/goal_evidence.py` apporte une validation de liaison des preuves et de
la référence initiale, sans authentification ni exécution. Le total local
est désormais de 37 tests réussis, avec 14 tests nouveaux de ce module.
