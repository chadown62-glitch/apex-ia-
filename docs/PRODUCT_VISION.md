# Vision produit APEX — plateforme open-weight

**Direction du 18 décembre 2026.**

## Définition

APEX est la plateforme logicielle qui s'interpose entre l'utilisateur, les
modèles d'IA à poids ouverts compatibles et les ressources autorisées afin
d'en améliorer les résultats, de les spécialiser, de les optimiser et de leur
apporter de nouvelles capacités. Le modèle reste remplaçable.

```mermaid
flowchart TD
  U[Utilisateur et objectifs] --> A[APEX - couche logicielle]
  A --> Q[Contrats, juges et contrôle qualité]
  A --> M[Mémoire sémantique et contexte]
  A --> S[Spécialisation et évaluation comparative]
  A --> R[Routage et optimisation des ressources]
  A --> T[Adaptateurs de capacités autorisées]
  Q --> B[Modèles open-weight compatibles]
  M --> B
  S --> B
  R --> B
  T --> B
```

Schéma cible, non représentation de toutes les fonctions livrées.

## Les couches de valeur

| Couche | Rôle | Preuve attendue |
|---|---|---|
| Modèle externe | Inférence et capacités natives ; identité versionnée | Compatibilité, licence, référence reproductible |
| Optimisation | Choix de modèle, contexte, mémoire, ressources et latence | Comparaison à qualité égale, coût et temps mesurés |
| Spécialisation | Contexte métier, connaissances et adaptations versionnées | Gains par domaine et non-régression mesurée |
| Mémoire | Rappel contrôlé, provenance, isolation et persistance | Tests indépendants, contradictions, restauration et permissions |
| Objectifs et qualité | Critères, juges, preuves, révision contrôlée | Mesures calibrées, erreurs et limites documentées |
| Extension de capacités | Adaptateurs et outils autorisés | Tests fonctionnels adaptés, périmètre et validation |

## Feuille de route

1. **Moteur transversal de qualité (P0)** — programme [#35](https://github.com/chadown62-glitch/apex-ia-/issues/35), prototype E095 dans [PR #34](https://github.com/chadown62-glitch/apex-ia-/pull/34). Les juges réels et intégrations restent à qualifier.
2. **Mémoire sémantique et transfert/specialisation** — recherches et correctifs E001–E094 dans [PR #33](https://github.com/chadown62-glitch/apex-ia-/pull/33). Transfert universel non démontré et validation complète en production non établie.
3. **Runtime local et interopérabilité** — distinguer modèle logique, point de service et ressources; réutiliser les interfaces existantes. Qualifier les modèles un à un et annoncer uniquement les capacités mesurées.
4. **Extensions par spécialité** — développer les capacités en modules distincts, vérifier leurs résultats et les permissions, préserver la possibilité de les désactiver.

## Qualification : APEX doit apporter une valeur mesurable

Comparer, pour chaque modèle et configuration, un témoin sans APEX à une
version avec une couche activée, sur des jeux de test gelés et distincts des
données d'apprentissage et de réglage. Mesurer qualité par domaine, taux
d'échecs, temps, consommation mémoire, coût et régressions. Publier les
contre-exemples ; ne pas agréger arbitrairement des scores hétérogènes.
Une optimisation n'est pas nécessairement un gain neuronal : les bénéfices de
mémoire, contexte, outillage et adaptation de poids doivent être séparés.

## Hors périmètre de la redéfinition

Aucun changement des poids de production, du runtime, des droits ou des
mécanismes de validation n'est réalisé par cette décision documentaire.
APEX ne prétend pas transformer arbitrairement tout modèle, ni lui attribuer
des compétences non démontrées. Le cadre existant de permissions, isolation,
validation et gouvernance reste applicable.
