# ADR-0014 — APEX est une plateforme autour des modèles à poids ouverts

**Statut :** Acceptée — décision de direction du 18 décembre 2026.

## Contexte

La valeur d'APEX doit résider dans le système logiciel qui améliore les modèles
compatibles, et non dans l'identité d'un modèle neuronal unique. Le modèle
de base et la plateforme sont deux composants distincts.

## Décision

APEX est un système local, modulaire et indépendant du fournisseur, destiné
à améliorer les résultats, spécialiser, optimiser et étendre les capacités de
modèles à poids ouverts en respectant leurs conditions de licence. Il n'est
pas lui-même un LLM, ni un jeu de poids. Le terme open-weight décrit l'accès
aux poids selon leur licence ; il n'implique pas que le modèle soit open-source
ni libre de toute restriction commerciale.

Le modèle de référence reste préservé par défaut. Mémoire, contexte, routage,
outils autorisés, évaluations et méthodes de spécialisation sont des couches
distinctes. Les adaptations de poids éventuellement nécessaires sont séparées,
versionnées et évaluées contre une référence, sous réserve de compatibilité,
de licence, de ressources et de validation explicite.

## Conséquences

- Les trois programmes R&D structurants sont le moteur transversal d'objectifs
  et de qualité, la mémoire sémantique et le transfert/specialisation.
- Les interfaces ModelRef/ModelEndpoint (ADR-0003) restent la frontière entre
  identité du modèle et runtime. Pas de nouvelle abstraction concurrente.
- Le bénéfice d'APEX est mesuré par rapport au même modèle sans la couche,
  sur des tâches définies, avec coût et régressions documentés.
- Les capacités et outils restent soumis aux mécanismes de gouvernance,
  permissions et isolation existants. Cette décision ne les modifie pas.
- La définition n'implique ni compatibilité universelle, ni performances
  garanties, ni nouvelles capacités implémentées. Les registres techniques et
  preuves demeurent les sources de vérité (ADR-0007).

Voir [vision produit](../PRODUCT_VISION.md). Les ADR antérieures restent valides.
