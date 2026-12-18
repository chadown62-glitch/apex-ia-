# E099–E100 — qualification comparative et intégrité des corpus

18 décembre 2026. Candidats APEX-RD-009, 015, 029, 033 et 035 (non qualifiés en production).

## E099 — comparaison locale de modèles

La recette synthétique fixe identifie le jeu de tests par SHA-256 et mémorise les budgets. Le comparateur vérifie les identifiants, les types, les résultats et les budgets identiques, puis utilise la comparaison appariée existante. Les erreurs et les cas non exécutés restent inconnus et empêchent un verdict de non-régression. Des performances également mauvaises ne constituent pas une qualification. Les rapports antérieurs sans nouvelles métadonnées doivent être régénérés.

Depuis la racine du dépôt (modèle effectivement installé, serveur LM Studio local démarré) :

```powershell
python -m scripts.qualify_local_model --backend lmstudio --model MODELE_REFERENCE --port 1234 | Out-File -Encoding utf8 reference.json
python -m scripts.qualify_local_model --backend lmstudio --model MODELE_CANDIDAT --port 1234 | Out-File -Encoding utf8 candidat.json
python -m scripts.compare_acceptance reference.json candidat.json
```

Sous Windows PowerShell 5, vérifier que les fichiers sont encodés en UTF-8 (le lecteur JSON accepte le BOM). Aucun modèle n'est chargé/déchargé automatiquement. Les rapports déclaratifs ne constituent pas une preuve cryptographique du modèle ou du matériel. Retour 0 pour absence de régression observée sur les quatre cas, 1 pour régression/inconnu, 2 pour rapport invalide. Vérifier séparément candidate_all_cases_pass. Une comparaison inter-backends ne prouve pas une équivalence de configuration matérielle.

## E100 — préflight du corpus LoRA/QLoRA

Le préflight compare les empreintes des trois partitions à celles du plan, refuse les doublons normalisés, les groupes partagés, les partitions vides et mutables. Ne vérifie ni les droits de licence ni les paraphrases ni la vérité des réponses. Il ne lance pas et n'autorise pas de fine-tuning.

## Tests

19 tests supplémentaires réussis (11 E099, 8 E100). Suite locale combinée : **143 exécutés, 142 réussis, 1 ignoré** (Ollama réel indisponible). Le test HTTP sur double simule un modèle, y compris via deux processus CLI. La suite historique remonte un BrokenPipe attendu dans un test de timeout du serveur Ollama de test, sans échec. Pas de Qwen/GPT-OSS, modèle réel, GPU ni recette complète du dépôt exécutés ici. La branche main reste inchangée.
