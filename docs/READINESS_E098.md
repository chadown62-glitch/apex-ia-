# E098 — fournisseur LM Studio local

18 décembre 2026. APEX dispose désormais d'une implémentation **expérimentale** de ModelProvider pour runtime=lmstudio. Le choix du fournisseur central a été étendu explicitement, en conservant le chemin historique Ollama sinon. ModelProvider reste STUB dans le registre.

- APEX-RD-035 / 039 : sélection du backend demandé, disponibilité du modèle nommé, retour de texte avec identité vérifiée et compteurs de tokens fournis par le serveur (UNKNOWN s'ils manquent).
- Le transport HTTP partagé reste à destination de 127.0.0.1 uniquement, sans proxy, redirections, streaming ou appels d'outils. Requête bornée, annulation coopérative avant/après requête, erreurs sans texte de la requête/réponse. Une limite de socket n'est pas une garantie OS de délai total ; aucune exécution externe n'est déclenchée.
- Le diagnostic de recette utilise désormais le fournisseur central pour LM Studio comme pour Ollama. Aucun changement de modèle, d'activation, de poids ou de permission. Compatibilité WSL/Windows dépend de la disponibilité du serveur sur le loopback du processus APEX.

## Recette sur modèle réel

Démarrer un serveur LM Studio local avec un Qwen ou GPT-OSS compatible, ou le démarrer via Ollama. Identifier exactement le modèle chargé. Depuis le dépôt contenant les changements :

```bash
PYTHONPATH=. python scripts/qualify_local_model.py --backend lmstudio --model IDENTIFIANT_EXACT --port 1234
PYTHONPATH=. python scripts/qualify_local_model.py --backend ollama --model TAG_EXACT
```

Utiliser une seule commande correspondant au runtime choisi. Le test doit être réalisé depuis le même environnement que le serveur ; aucun autre hôte n'est sondé. La variable APEX_LOCAL_MODEL_TOKEN peut être utilisée si l'authentification locale LM Studio est activée. Ne jamais publier sa valeur.

## Validation

124 tests ciblés exécutés : 123 réussis, 1 sauté (intégration Ollama réelle indisponible). Composition : 84 tests du lot readiness, 19 historiques mémoire, 21 historiques modèle/Ollama dont 1 sauté. 10 tests nouveaux du fournisseur LM Studio sur double HTTP loopback. Compilation réussie. Tests historiques copiés du dépôt, pas publiés comme doublons. Suite intégrale et tests ModelProvider en mission réelle restent à faire ; LM Studio réel non testé. Les 25 fonctionnalités ciblées ne sont pas déclarées entièrement qualifiées.
