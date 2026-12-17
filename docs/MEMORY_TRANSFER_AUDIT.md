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
effectué pour ce rapport. Les données brutes de sklearn et les poids de ces nouveaux modèles ne sont pas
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
