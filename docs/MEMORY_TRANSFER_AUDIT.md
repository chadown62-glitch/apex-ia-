# Mémoire sémantique et transfert neuronal — audit R&D

## Périmètre

La mémoire existante dans `apex/memory` conserve les enregistrements,
la provenance et les révisions. Le nouveau diagnostic `audit_snapshot`
inspecte un instantané complet et déjà autorisé, sans le modifier.
Il signale notamment les cycles, branches de révision, prédécesseurs absents,
changements incohérents de domaine, données expirées, confiance invalide,
preuves contradictoires et affirmations vérifiées sans preuve enregistrée.
Un signal ne prouve pas qu'une affirmation est fausse. Aucun contenu n'est
inclus dans les résultats, uniquement les identifiants concernés.
Le diagnostic ne remplace ni le contrôle d'accès ni une revue humaine.

## Évaluation du transfert

`summarize_transfer` recalcule les métriques par cas apparié, rejette
les scores non finis, les doublons et, si la liste attendue est fournie,
les cas manquants ou inattendus. Il ne modifie aucun modèle.

Recalcul effectué à partir des résultats locaux E085–E089
(`robust_transfer.json` et `robust_confirmation.json`), issus de
`sklearn.datasets.load_digits` : quatre tâches, quatre transformations,
trois tailles d'échantillon et 12 graines distinctes. Les résultats
proviennent de prédictions enregistrées ; aucun nouvel entraînement n'a été
effectué pour ce rapport. Les données brutes et poids locaux ne sont pas
publiés dans cette PR.

| Série | Variante | Cas | Delta moyen (points %) | Régressions | Pire delta (points %) |
|---|---|---:|---:|---:|---:|
| Initiale | posterior_plus | 384 | +4,757 | 41 | -14,765 |
| Initiale | naive_gate | 384 | +4,757 | 25 | -5,145 |
| Initiale | guarded | 384 | +0,197 | 0 | 0 |
| Confirmation | posterior_plus | 192 | +4,544 | 22 | -8,949 |
| Confirmation | naive_gate | 192 | +4,224 | 15 | -3,356 |
| Confirmation | guarded | 192 | +0,419 | 0 | 0 |

Le résultat conservateur n'est pas une garantie universelle : il conserve
la référence dans 556 cas sur 576 et améliore 20 cas. Les essais partagent
un même jeu de données et ne sont pas statistiquement indépendants.
Aucune intégration d'un transfert automatique ou d'une modification des
poids de production n'est effectuée.

## Vérification

21 tests unitaires locaux, avec Python 3.12 et le modèle de domaine récupéré
depuis main, sans dépendance optionnelle. Compilation Python réussie.
La suite globale, PostgreSQL et l'intégration en production restent à valider.

```sh
python -m unittest discover -s tests -p test_memory_integrity.py
python -m unittest discover -s tests -p test_transfer_audit.py
```

## Renforcement suivant

- Le constructeur de mémoire utilisé avant persistance rejette désormais les
  auteurs absents, probabilités non valides (y compris booléens), références
  vides, types incohérents, provenance externe sans source, dates d'expiration
  sans fuseau, et dépassements des tailles des champs SQL concernés.
- Le diagnostic signale un prédécesseur dupliqué comme ambigu, sans choisir
  arbitrairement un enregistrement selon son ordre dans l'instantané.
  Une référence vide ne compte plus comme une preuve d'une affirmation vérifiée.
- L'évaluation du transfert rejette aussi les identifiants attendus dupliqués,
  les identifiants non textuels et les scores non numériques ou booléens.
  Toutes les métriques enregistrées des six méthodes ont été recalculées sur
  chacune des deux séries (576 cas de référence au total).

Validation locale : 60 tests (19 préexistants, 41 nouveaux), tous réussis,
et compilation Python réussie. Aucun test SQLAlchemy/PostgreSQL n'a été exécuté
ici ; les dépendances DB ne sont pas installées. Les contrôles de construction
sont des changements de comportement : les entrées mal formées auparavant
tolérées sont désormais refusées. Aucune migration ni modification des permissions.
Un verrou transactionnel ou une contrainte unique persiste comme travail à
évaluer pour les révisions concurrentes (le contrôle applicatif seul ne
suffit pas).

## Révisions concurrentes et persistance — correctif SQL

La vérification applicative `has_successor` n'est pas atomique avec l'insertion.
La migration `8e2c6af921de` ajoute un index unique sur `supersedes_id`
(`uq_memory_records_single_successor`), compatible avec plusieurs racines NULL.
Le modèle ORM déclare le même index. La migration échoue si une ancienne base
contient déjà des branches : aucune suppression, aucune sélection automatique,
aucune modification des droits. Le contrôle préalable reste en place, mais la
base décide au moment de l'écriture. La violation spécifique est traduite par
`MemoryRevisionConflict` (sous-classe de ValueError) ; les autres erreurs
d'intégrité ne sont pas masquées.

Validation locale :
- 68 tests ciblés au total réussis (les 60 précédents et 8 nouveaux tests SQL).
- Exécution du SQL exact de la migration sur SQLite via un adaptateur local
  minimal : racines indépendantes, refus des branches anciennes, aller-retour,
  rollback, conflit de clé primaire distinct, redémarrage.
- 100 répétitions de l'essai de concurrence à huit écrivains (800 tentatives) :
  100 écritures validées, 700 refus attendus, 100 réouvertures contrôlées.
- Compilation Python réussie.
- Tests ORM SQLite et migration PostgreSQL préparés dans la suite existante,
  mais **non exécutés localement** : SQLAlchemy/Alembic/PostgreSQL absents.
  L'adaptateur local ne constitue pas un test de l'intégration Alembic.
- L'écriture du journal d'audit demeure une transaction distincte ;
  aucune garantie nouvelle d'atomicité entre donnée et journal.

## Extension expérimentale indépendante (Iris / Wine)

Deux nouveaux jeux publics intégrés à scikit-learn, un petit MLP source gelé,
des tâches cibles compatibles (labels binaires dérivés des classes sources),
et des ensembles source/cible/test disjoints. 96 configurations : gain moyen
+7,34 points, 66 améliorations, 20 égalités, 10 régressions ; perte maximale
-20 points. Le résultat ne permet donc pas d'accepter systématiquement un
transfert. Rejoué deux fois avec empreinte du JSON identique.
Voir [protocole et résultats](../research/benchmarks/README.md).

## Réduction explicite des régressions (nouveaux seeds Iris / Wine)

Une règle stricte de validation uniquement hors production a été évaluée
sur deux séries de graines inédites (192 configurations en tout). Le transfert
direct affiche 11 régressions ; la comparaison conservatrice en affiche 0,
avec 32 améliorations, 160 retours à la référence et +3,00 points moyens.
La confirmation comprend à elle seule 96 cas, 11 améliorations et 0
régression observée. Deux exécutions identiques ; six nouveaux tests unitaires
de la règle réussis. Les deux jeux éducatifs sont réutilisés sous des
partitions distinctes, pas de nouveaux jeux indépendants. La mesure porte sur
l'exactitude agrégée par cas, pas chaque prédiction. Aucune promotion de modèle
de production. [Protocole et résultats](../research/benchmarks/GUARDED_TRANSFER.md).

## Stress-test étendu et contrôle négatif

576 configurations supplémentaires (144 positives, 144 contrôles négatifs
sur les mêmes partitions, puis 144 positives et 144 contrôles sur des
graines inédites). La comparaison à double validation améliore 38 cas sans
régression observée dans la première série positive ; le contrôle de labels
permutés révèle néanmoins **une régression**. La nouvelle série, avec
qualification de la source sur validation dédiée, obtient 38 améliorations,
106 égalités, zéro régression observée sur les sources positives et
144 retours à la référence sur le contrôle négatif. La qualification rejette
24/24 sources permutées. Les gains sont limités à Digits : aucun gain dans
les cas synthétiques sélectionnés. Les deux validations seules rejettent
aussi tout le nouveau contrôle, donc l'effet marginal spécifique de la
qualification source n'est pas isolé. Trois fichiers de résultats rejoués
avec empreinte identique ; 12 tests R&D réussis. Aucun transfert automatique
en production. [Rapport complet](../research/benchmarks/TRANSFER_STRESS.md).

## Audit fin des régressions de rappel et des prédictions

576 configurations supplémentaires sur nouvelles graines (288 positives,
288 contrôles à étiquettes source permutées). En A, zéro régression
agrégée pour la qualification source mais deux régressions de rappel de
classe et 158 prédictions individuelles dégradées. En B, la comparaison
sélective réduit les pertes individuelles de 129 à 1 et les régressions
de rappel de 1 à 0, au prix d'une chute des gains (4 cas améliorés sur 144,
+0,0675 point moyen, contre 39 et +2,09 points). Elle ne remplit donc pas
le critère de zéro perte individuelle. Aucun contrôle négatif n'est
accepté par les comparaisons prudentes. Les deux études sont reproduites
à l'identique, 17 tests R&D réussis. Aucune intégration en production.
[Rapport complet](../research/benchmarks/CLASS_RECALL_AUDIT.md).

## Atomicité des mutations mémoire et du journal

Cette étape corrige la limite signalée dans la section précédente : le
service écrivait la donnée, l'événement et le journal d'audit dans trois
transactions distinctes. Les quatre opérations de mutation du service
(write, revise, relate, promote_to_shared) transmettent désormais une
description d'audit au dépôt de domaine. Le dépôt utilise la même session
et transaction pour la mutation, l'événement et l'audit. Le droit
`WRITE_AUDIT_LOG` du sujet CORE est vérifié avant toute mutation, sans
modification du moteur de permissions. Si une promotion ne modifie aucune
ligne, aucune trace de réussite n'est ajoutée.

Les méthodes de persistance bas niveau conservent leur API historique
(journal optionnel) ; la garantie couvre les quatre opérations du
MemoryService qui fournissent systématiquement le journal. Ce correctif
ne prétend pas ajouter une contrainte SQL d'audit à tous les écritures
directes. Aucune migration supplémentaire ni suppression de données.

Validation locale :
- 77 tests mémoire/transfert ciblés (68 précédents + 9 nouveaux tests).
- 17 tests R&D : 94 tests ciblés au total, tous réussis.
- 200 répétitions d'injection de panne sur cinq scénarios :
  échec de l'événement, échec de l'audit après événement, échec d'une
  révision, d'une relation et d'une promotion. Toutes réussies ; la base
  SQLite ne conserve aucune mutation partielle.
- L'adaptateur local exécute le service et le dépôt de domaine réels et
  remplace la couche SQLAlchemy par des opérations SQLite transactionnelles
  et des triggers d'échec. Il ne valide ni le mapping ORM ni PostgreSQL.
- Quatre tests de la suite ORM réelle ont été ajoutés (trois SQLite,
  un PostgreSQL), **non exécutés localement** : dépendances absentes.
- Compilation Python réussie. Suite complète et qualification PostgreSQL
  restent à exécuter avant fusion.
