# Plan d'exécution APEX — 50 propositions approuvées

**Décision : 18/12/2026.** Les 50 propositions du [catalogue](ROADMAP_50_PROPOSALS.md) sont approuvées pour développement. Objectif utilisateur : 25 fonctions qualifiées ce soir et branche testable avec Qwen ou GPT-OSS. Cible ambitieuse, non garantie ; les prototypes, le code présent et les tests simulés ne comptent pas comme fonctions intégrées et fonctionnelles.

## Étapes et portes qualité

| Période indicative (heure France) | Livrable | Porte |
|---|---|---|
| Matin | Inventaire du dépôt, cartographie et banc de recette du modèle | Pas de fonction déclarée validée sans preuve |
| Milieu de journée | Contrats, preuves, mémoire et évaluations hors modèle | Tests ciblés, contre-exemples et CI |
| Après-midi | Adaptateurs locaux, mesures, interface et historique | Vérifier les fonctions présentes en conditions réelles |
| Ce soir (cible 20 h) | Recette sur modèle local Qwen ou GPT-OSS | Modèle identifié, tests d'inférence, puis recette des fonctions disponibles |
| Après recette | Fine-tuning réel, spécialisation et autres lots | Ressources et données autorisées, références gelées, tests de rétention |

Les dates sont une proposition de travail, pas une promesse d'exécution en arrière-plan. Priorité à la qualité. Si une étape échoue, elle reste non validée. Les modèles et variantes sont qualifiés séparément.

## Statuts et comptage

- Candidat : code existant ou prototype repéré, non qualifié intégralement.
- Simulé : test sur double ou données synthétiques ; ne compte pas comme recette réelle.
- Qualifié : présent, test d'acceptation réellement exécuté sur la configuration cible et preuve jointe.
- Non disponible / non testé : ne compte pas.
- À la rédaction : 25 fonctions **ciblées**, 0 nouvellement qualifiée intégralement pour cette livraison.
- Candidats E001–E094 (PR #33), E095 (PR #34) et programme #35 ne sont pas déclarés intégrés à main.

## Matrice de construction

Les dépendances sont des identifiants de proposition, non des permissions. Les dépendances mutuelles de socle se développent ensemble ; aucune exécution de tâches externes n'est déclenchée par la notation. Les fonctions de la colonne lot sont les 25 cibles de première recette ; si une dépendance n'est pas satisfaite, le résultat reste incomplet.

| ID | Lot | Prérequis | Critère de recette |
|---|---|---|---|
| APEX-RD-001 | Suite | 009,007 | SFT sur corpus autorisé : perte/évaluation tenue à part, référence inchangée. |
| APEX-RD-002 | Suite | 001,008 | Adaptateur LoRA réversible, témoin et évaluation documentés. |
| APEX-RD-003 | Suite | 002,035,040 | Entraînement quantifié réel, pics mémoire mesurés, sortie restaurable. |
| APEX-RD-004 | Suite | 009,032 | Préférences validées, comparaison témoin et rétention. |
| APEX-RD-005 | Suite | 009,015 | Corpus autorisé, provenance et gain mesuré hors apprentissage. |
| APEX-RD-006 | Suite | 012,009 | Ordre de difficulté défini et comparaison à budget égal. |
| APEX-RD-007 | Suite | 009,033 | Tests de rétention avant/après apprentissage. |
| APEX-RD-008 | Soir (cible) | 035,050 | Identifiants versions et activation/restauration contrôlées testées. |
| APEX-RD-009 | Soir (cible) | 020 | Déduplication, séparation par groupe, provenance et rapport vérifiés. |
| APEX-RD-010 | Suite | 009,029 | Exemples synthétiques vérifiés par oracle indépendant. |
| APEX-RD-011 | Suite | 009,012 | Sélection comparée à témoin aléatoire sur corpus indépendant. |
| APEX-RD-012 | Soir (cible) | 029,034 | Matrice par domaine avec couverture et incertitude. |
| APEX-RD-013 | Suite | 015,033 | Tâches compatibles, tests indépendants, échecs publiés. |
| APEX-RD-014 | Suite | 015,033 | Méthodes bornées certifiées et réutilisation comparée. |
| APEX-RD-015 | Soir (cible) | 029,033 | Comparaisons appariées, mêmes budgets, rapport reproductible. |
| APEX-RD-016 | Soir (cible) | 020 | Isolation et rappel par périmètre, données de test réelles. |
| APEX-RD-017 | Soir (cible) | 016,021 | Comparaison lexicale/vectorielle/hybride sur corpus gelé. |
| APEX-RD-018 | Suite | 017,034 | Reranking mesuré sur requêtes inédites. |
| APEX-RD-019 | Suite | 020 | Relations versionnées, contradictions et restauration. |
| APEX-RD-020 | Soir (cible) | 016 | Révisions et provenance ; transaction/ORM réel, expiration et suppression. |
| APEX-RD-021 | Soir (cible) | 016,029 | Rappel évalué et abstention correcte, corpus indépendant. |
| APEX-RD-022 | Soir (cible) | 047 | Contrat fixe, seuils et panel, test refus changement de règle. |
| APEX-RD-023 | Suite | 022 | Flux de tâches approuvées, aucune exécution hors périmètre. |
| APEX-RD-024 | Soir (cible) | 022,027,029 | Révision bornée de textes locaux, preuves et arrêt vérifiés. |
| APEX-RD-025 | Soir (cible) | 022,029 | Comparaison de candidats fournis, score et critères documentés. |
| APEX-RD-026 | Soir (cible) | 025,033 | Conservation du meilleur candidat ; refus de régression. |
| APEX-RD-027 | Soir (cible) | 022 | Budget, annulation et stagnation provoqués en test. |
| APEX-RD-028 | Suite | 027,048 | Reprise contrôlée de jalon durable sans double exécution. |
| APEX-RD-029 | Soir (cible) | 022 | Tests et oracles objectifs, inconnus/erreurs distingués. |
| APEX-RD-030 | Soir (cible) | 029 | Origines et protocoles vérifiés, cas de duplications refusés. |
| APEX-RD-031 | Suite | 030,032 | Critique consultative, jugement vérifié, désaccords visibles. |
| APEX-RD-032 | Soir (cible) | 029,030 | Jeu annoté, mesure faux positifs/négatifs et calibration. |
| APEX-RD-033 | Soir (cible) | 015,029 | Régression par critère, conservation des contre-exemples. |
| APEX-RD-034 | Suite | 029,032 | Jeu gelé indépendant et décision justifiée. |
| APEX-RD-035 | Soir (cible) | 040 | Identité et compatibilité réelles, variantes comparées. |
| APEX-RD-036 | Soir (cible) | 035,040 | Chargement/déchargement mesuré sur matériel réel. |
| APEX-RD-037 | Soir (cible) | 035,040 | Budget de contexte et comparaison avant/après sur test. |
| APEX-RD-038 | Suite | 037 | Cache compatible et isolé, identité des sorties et coût mesurés. |
| APEX-RD-039 | Suite | 035,040 | Routage testé sur tâches bénignes, indisponibilité gérée. |
| APEX-RD-040 | Soir (cible) | 035 | Temps et ressources mesurés ; inconnues affichées comme telles. |
| APEX-RD-041 | Suite | 022,029 | Lecture/production d'un document fourni et contrôle de qualité. |
| APEX-RD-042 | Suite | 029 | Calculs bornés et oracle indépendant, erreurs visibles. |
| APEX-RD-043 | Suite | 022,029 | Projet local autorisé et tests réels, validation humaine. |
| APEX-RD-044 | Suite | 022,029 | Scène de test originale, import et géométrie vérifiés. |
| APEX-RD-045 | Suite | 035,029 | Images de test autorisées, résultats mesurés par tâche. |
| APEX-RD-046 | Soir (cible) | 012,048 | Interface affiche résultats mesurés, pas de faux indicateur. |
| APEX-RD-047 | Soir (cible) | 022 | Profils réutilisables, seuils figés avant évaluation. |
| APEX-RD-048 | Soir (cible) | 020,022 | Historique durable et export, réouverture et contrôle d'accès. |
| APEX-RD-049 | Suite | 050 | Catalogue, activation explicite et permissions testées. |
| APEX-RD-050 | Soir (cible) | 033 | Version restaurable, revue et non-régression avant publication. |

## Première recette modèle (présente dans cette PR)

`apex/model_acceptance.py` et `scripts/qualify_local_model.py` évaluent quatre tâches synthétiques fixes via le fournisseur Ollama existant : calcul, JSON strict, extraction et abstention. L'identité renvoyée doit correspondre exactement au tag sélectionné. Aucun texte généré n'est exécuté ou conservé dans le rapport. Le script ne réalise ni entraînement, ni test de mémoire, ni mesure matérielle globale. 8 tests locaux initiaux sur doubles réussis, pas de modèle réel chargé ici.

Sur le PC cible, dans le dépôt contenant les fichiers de cette PR, utiliser le runtime Ollama local configuré, puis lancer :

```bash
ollama list
PYTHONPATH=. python scripts/qualify_local_model.py --model TAG_EXACT --timeout 120
```

Remplacer TAG_EXACT par un tag réellement disponible de Qwen ou GPT-OSS. Le script retourne 0 seulement si les quatre tâches passent. Il ne valide pas les 50 fonctions. Le diagnostic LM Studio a été ajouté dans le lot suivant (voir [rapport E096](READINESS_E096.md)). Il ne remplace pas le fournisseur central ModelProvider. Le test doit rester local et ne nécessite aucune clé externe.

**Fine-tuning :** préparer un corpus de démonstration autorisé et séparé des tests, choix de modèle compatible, préflight matériel, adaptation LoRA/QLoRA testée d'abord sur petite taille. Aucun entraînement de production n'est lancé ici. La cible matérielle connue est 8 Go VRAM / 16 Go RAM annoncés ; mesurer avant de choisir la taille.
