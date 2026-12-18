# E096 — premier lot de qualification, 18 décembre 2026

35 tests locaux réussis dans le lot readiness (8 précédents + 27 nouveaux), compilation Python réussie. Tests HTTP sur serveur de démonstration local et données synthétiques ; pas de vrai Qwen/GPT-OSS, pas d'entraînement et pas de qualification globale APEX.

| Proposition | Avancement | Limite |
|---|---|---|
| APEX-RD-009 | Admission de corpus : groupes, empreintes, doublons normalisés, provenance déclarée | Pas de vérification des droits, ni de fuite sémantique ou corpus réel qualifié |
| APEX-RD-015 / 033 | Comparaison appariée sur identifiants attendus, inconnues et reculs par cas et domaine | Scores fournis, pas de juge réel intégré ; pas de garantie générale |
| APEX-RD-035 | Diagnostic local Ollama et LM Studio, test d'identité du modèle et quatre tâches synthétiques | LM Studio testé sur double HTTP, pas de raccordement ModelProvider central |
| APEX-RD-040 | Temps par cas mesuré, export JSON | VRAM/RAM et qualité réelle à mesurer |

## Recette utilisateur

Sur la machine cible, lancer LM Studio avec le serveur local démarré et un modèle sélectionné. Depuis la racine du dépôt contenant ces changements :

```bash
PYTHONPATH=. python scripts/qualify_local_model.py --backend lmstudio --model IDENTIFIANT_EXACT --port 1234
```

Le port doit être celui configuré localement. Entrer l'identifiant réellement présenté par LM Studio ; si une authentification locale est activée, utiliser la variable d'environnement APEX_LOCAL_MODEL_TOKEN sans publier sa valeur. Le diagnostic reste sur 127.0.0.1, refuse les redirections et n'exécute aucun texte ni outil proposé par le modèle. Source du protocole : [documentation LM Studio](https://lmstudio.ai/docs/developer/openai-compat).

Trois nouveaux modules et 27 tests nouveaux. La cible de 25 fonctions qualifiées intégralement reste non atteinte ; les quatre familles de propositions progressent, sans être comptabilisées comme livrées en production.

## E096-R2 — registre et préflight de spécialisation

52 tests locaux cumulés dans readiness (35 précédents + 17 supplémentaires). Correction du comptage des alias de groupes du corpus. Ajout de deux modules purs :
- APEX-RD-046/048 : registre de recette, 50 identifiants et 25 cibles. Seuls les résultats réels, déclarés revus, de la même configuration sont comptés. Les déclarations restent à authentifier par un relecteur ; pas de persistance ni d'interface intégrées.
- APEX-RD-001/002/003/008 : manifeste de projet LoRA/QLoRA, référence base, empreintes des trois partitions, hyperparamètres et artefact candidat séparé. Il valide les métadonnées, pas la compatibilité effective ni la disponibilité matérielle ; aucun entraînement exécuté. Les empreintes distinctes ne prouvent pas à elles seules la disjonction des corpus.

La compilation et les 52 tests ciblés réussissent. Une exécution avec backend local indisponible renvoie un rapport ERR et un code d'échec, jamais une réussite fictive. Aucune nouvelle fonction n'est déclarée entièrement validée en production. La suite intégrale du dépôt, Ollama et LM Studio réels restant à qualifier.
