# APEX Learning Lab — E001 à E094

Historique expérimental et reproductible, séparé du moteur de production. Les archives contiennent les scripts, protocoles et résultats originaux de laboratoire. E001 est limité à son volet expérimental (stratégie commerciale non publiée). Les archives E001–E084, E067/E068 R6 et E085–E094 sont conservées sans prétendre que leurs gains se cumulent.

## Dernière série E085–E094

- Transfert à budget réduit : 576 configurations appariées, 2 880 entraînements de classifieurs cibles, 24 petits réseaux sources; chiffres de sklearn, quatre tâches et quatre transformations. Les probabilités sources ajoutées aux caractéristiques brutes améliorent en moyenne de 4,69 points mais régressent dans 63 configurations.
- Double validation conservatrice : 20 améliorations, 556 situations inchangées, aucune régression observée; gain moyen de 0,271 point. Le premier jeu choisit un candidat et le second décide de l'accepter, sinon la référence reste inchangée. Pas de garantie universelle ni de validation sur un grand LLM.
- Rappel sémantique bilingue : 22 032 vérifications générées (216 contextes), dont 5 184 définitions, 8 640 lectures de valeurs et 8 208 refus attendus. Toutes correctes selon les oracles synthétiques. Le rappel contrôle le périmètre, l'alias exact, la révision, le conflit, la suppression et la provenance. Les paraphrases ouvertes ne sont pas couvertes.
- Deux outils d'audit non activés automatiquement : `apex/memory/integrity.py` et `apex/research/transfer_audit.py`. Voir [documentation](../docs/MEMORY_TRANSFER_AUDIT.md). 68 tests ciblés réussis, dont 8 tests du SQL de migration sur SQLite; 100 scénarios de concurrence rejoués avec persistance contrôlée. La suite ORM, Alembic et PostgreSQL réelle reste à exécuter.

## Reproduire

Extraire l'archive `archives/APEX_Sprint_E085-E094.zip` dans un dossier de laboratoire isolé; suivre son README et installer ses dépendances épinglées dans un environnement virtuel. Les expériences ne modifient pas les poids du modèle de production. Les contrôles de construction du modèle de données mémoire, intégrés séparément, rejettent les entrées mal formées. Les expériences précédentes ont chacune leur protocole propre.

Les fichiers sont indexés avec SHA-256 et empreinte Git dans [manifest.json](manifest.json). Les ZIP sont conservés comme artefacts, plutôt que d'introduire leurs scripts expérimentaux dans les dépendances du moteur.

## Benchmark complémentaire : Iris / Wine

Un essai hors production sur deux jeux différents de Digits complète
E085–E094 : 96 configurations, +7,34 points en moyenne, 10 régressions.
[Protocole, code et résultats](benchmarks/README.md).

### Réduction des régressions

192 nouvelles configurations Iris/Wine (16 seeds nouveaux) :
11 régressions du transfert direct contre 0 pour la comparaison prudente,
32 améliorations, gain moyen +3,00 points. Six tests de la règle et deux
exécutions identiques. [Protocole et limites](benchmarks/GUARDED_TRANSFER.md).

### Stress-test et contrôle négatif

576 configurations complémentaires, dont un contrôle négatif révélant
une régression de la comparaison à double validation, puis une nouvelle
série de qualification de la source. Cette dernière série obtient 38
améliorations sur 144 cas positifs sans régression observée et conserve
la référence dans les 144 cas de contrôle. Aucun gain synthétique démontré.
[Rapport, scripts et résultats exhaustifs](benchmarks/TRANSFER_STRESS.md).

### Audit des régressions fines

576 configurations supplémentaires : l'exactitude globale ne suffit pas
pour établir l'absence de régression par classe ou par exemple. Une
comparaison sélective réduit les pertes individuelles (129 à 1) et
supprime la baisse de rappel observée sur la nouvelle série, avec un gain
beaucoup plus faible. [Rapport et résultats](benchmarks/CLASS_RECALL_AUDIT.md).

### Fiabilité transactionnelle de la mémoire

Les quatre mutations via MemoryService partagent désormais une transaction
avec l'événement et l'audit. 94 tests ciblés locaux réussis ; 200 essais
d'injection de panne via adaptateur SQLite transactionnel réussis.
Les tests ORM et PostgreSQL réels sont préparés mais non exécutés ici.
[Documentation de validation](../docs/MEMORY_TRANSFER_AUDIT.md).

## Suivi consolidé

- [Registre R&D et plan de validation](TRACKING.md)
- [Suivi structuré des travaux et preuves](tracking.json)
