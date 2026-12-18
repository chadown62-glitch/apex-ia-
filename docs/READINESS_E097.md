# E097 — sélection de contexte et calibration

18 décembre 2026. Lot expérimental sans modification de MemoryService, PolicyEngine, ModelProvider ni des poids.

- APEX-RD-021 / 037 : sélection lexicale conservative à partir d'un instantané complet déjà autorisé de MemoryRecord et MemoryRelation existants. Écarte les versions expirées, non vérifiées, sans preuve ou contradictoires. Refuse graphes de révision ambigus, cycles, ancêtres manquants et références de relations absentes. Une révision ne résout pas silencieusement une contradiction. Budget de caractères et nombre de résultats ; pas de compteur de tokens. Une sélection reste consultative et ne prouve pas la disponibilité d'une réponse. Ne réalise aucune requête DB, aucun embedding, aucune autorisation; un domaine n'est pas une ACL.
- APEX-RD-032 : calibration pure sur observations binaires étiquetées. Confusion, couverture, exactitude sur tous les cas, faux acceptés et rappel, par domaine. Les inconnues restent visibles. Ne réalise pas de jugement neuronal et ne prouve pas la qualité des étiquettes.

## Validation

74 tests locaux cumulés du lot readiness (52 E096 + 22 nouveaux E097), tous réussis. En complément, 19 tests historiques de MemoryRecord provenant de main ont été exécutés et réussis : 93 tests ciblés au dernier relevé. Tests de mémoire sur dataclasses réelles importées avec les fichiers de main; pas de DB, pas de test ORM, pas de LLM réel, pas de test global du dépôt. Compilation réussie.

La préparation progresse ; aucune nouvelle proposition n'est déclarée entièrement qualifiée en production. La PR #33 et ses corrections mémoire transactionnelles restent distinctes et non fusionnées.
