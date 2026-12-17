# APEX — suivi R&D consolidé

**Date du relevé : 17 décembre 2026 (Europe/Paris).**  
**Périmètre :** travaux scientifiques E001–E094, révision E067/E068 R6,
experiences complémentaires et modifications de la mémoire dans la PR
[#33](https://github.com/chadown62-glitch/apex-ia-/pull/33).
Ce fichier est un registre de suivi, non une déclaration de capacité production.
Référence de code fonctionnel au moment du relevé :
[`7379257`](https://github.com/chadown62-glitch/apex-ia-/commit/73792570e8935abe9a881f39cb8b79eac6886fe6).
La PR #32 est incluse dans l'historique de #33. La branche principale ne
contient pas encore ces changements au moment du relevé.

## 1. Synthèse de l'état réel

| Élément | Résultat vérifié | État |
|---|---|---|
| Archives E001–E094 + R6 | 17 ZIP, empreintes et objets Git concordants au regroupement | Archivé |
| Benchmarks E085–E094 et extensions | 2 016 configurations appariées consignées, sans compter les répétitions d'exécution ou les sprints plus anciens | Expérimental |
| Mémoire : diagnostic, validations, révisions et journal | Code du moteur modifié sur branche R&D | Candidat intégration |
| Tests locaux ciblés | 94 réussis au dernier relevé (77 mémoire/transfert + 17 R&D) | Validé localement |
| Concurrence SQLite (SQL de migration) | 100 courses × 8 écrivains, 100 commits, 700 refus, persistance vérifiée | Validé laboratoire |
| Atomicité mutation/événement/audit | 200 injections de panne réussies sur cinq scénarios via adaptateur SQLite | Validé laboratoire |
| Rappel structuré bilingue | 22 032 vérifications synthétiques correctes ; grammaire et corpus bornés | Expérimental |
| Transfert neuronal universel | Aucune preuve ; résultats hétérogènes, pertes individuelles résiduelles | Non démontré |
| SQLAlchemy/Alembic/PostgreSQL réels | Tests préparés, non exécutés dans cet environnement | À valider |
| Modèle de production / fusion main | Aucun poids de production modifié ; PR non fusionnée | En attente |

Les configurations sont des comparaisons par cas, souvent corrélées (graines,
tâches et jeux réutilisés), **pas** des jeux de données indépendants. Les essais
de concurrence et les tests unitaires ne sont pas inclus dans le total 2 016.
Ce total ne résume pas le volume des expériences antérieures E001–E084.

## 2. Inventaire des archives scientifiques

Les archives sont conservées intactes dans [archives/](archives/), avec
leurs protocoles, limites et résultats originaux. Leur intégrité est indexée
dans [manifest.json](manifest.json). Les résultats de chaque sprint sont
propres à son protocole ; les gains ne s'additionnent pas.

| Série | Objet des recherches | Archive |
|---|---|---|
| E001 | Arbitrage adaptatif avec vérification simulée | [E001](archives/APEX_E001_lab_public.zip) |
| E002 | Laboratoire d'apprentissage, sélection des exemples, prototype classifieurs | [E002](archives/APEX_Learning_Lab_E002.zip) |
| E003 | Rejeu et stabilité sur données séquentielles | [E003](archives/APEX_Learning_Lab_E003.zip) |
| E004 | Mémoire bornée, dérive et qualité des données | [E004](archives/APEX_Learning_Lab_E004.zip) |
| E005 | Robustesse à des vérificateurs simulés faillibles | [E005](archives/APEX_Learning_Lab_E005.zip) |
| E006 | Allocation du budget d'apprentissage | [E006](archives/APEX_Learning_Lab_E006.zip) |
| E007 | Essai factoriel de plusieurs méthodes | [E007](archives/APEX_Learning_Lab_E007.zip) |
| E008–E013 | Transfert initial, gradients, rejeu, validation et Digits | [E008–E013](archives/APEX_Sprint_E008-E013.zip) |
| E014–E022 | Modèles miniatures, généralisation structurée, export des poids de labo | [E014–E022](archives/APEX_Sprint_E014-E022.zip) |
| E023–E034 | Transformer arithmétique, décomposition et réutilisation bornées | [E023–E034](archives/APEX_Sprint_E023-E034.zip) |
| E035–E044 | Cache KV, compression, mémoire lexicale et isolation de modèles miniatures | [E035–E044](archives/APEX_Sprint_E035-E044.zip) |
| E045–E054 | Cache exact, contexte partagé, versionnement, persistance et rappel contrôlé | [E045–E054](archives/APEX_Sprint_E045-E054.zip) |
| E055–E064 | Recherche sémantique bilingue, contexte et évaluations de raisonnement | [E055–E064](archives/APEX_Sprint_E055-E064.zip) |
| E065–E074 | Recherche hybride, mémoire versionnée et contrôles de rappel | [E065–E074](archives/APEX_Sprint_E065-E074.zip) |
| E067/E068 R6 | Reprise du classement et du rappel fondé sur la disponibilité de preuve | [R6](archives/APEX_E067-E068_R6.zip) |
| E075–E084 | Comparaisons de transfert de représentations et méthodes bornées | [E075–E084](archives/APEX_Sprint_E075-E084.zip) |
| E085–E094 | Transfert neuronal conservateur et rappel structuré | [E085–E094](archives/APEX_Sprint_E085-E094.zip) |

E001 ne publie que son volet scientifique ; la stratégie commerciale est
exclue. E067/E068 R6 est une révision du candidat de labo, pas un double
comptage de deux nouvelles expériences numérotées.

## 3. Bilan du transfert : résultats et échecs

| Série | Configurations | Résultats pertinents | Preuve |
|---|---:|---|---|
| E085–E094 Digits | 576 | Prudent : 20 améliorées, 556 inchangées, 0 régression agrégée, +0,271 pp ; transfert direct avec probabilités : 63 régressions | [Archive](archives/APEX_Sprint_E085-E094.zip) |
| Iris/Wine direct | 96 | 66 améliorations, 20 égalités, 10 régressions, +7,34 pp | [Rapport](benchmarks/README.md) |
| Iris/Wine, validation | 192 | Prudent : 32 gains, 160 retours référence, 0 régression agrégée, +3,00 pp ; direct : 11 régressions | [Rapport](benchmarks/GUARDED_TRANSFER.md) |
| Digits/synthétique, stress A | 144 | Double validation : 38 gains, 0 régression agrégée ; méthode stricte : aucun transfert | [Rapport](benchmarks/TRANSFER_STRESS.md) |
| Contrôle négatif B | 144 | Une régression malgré double validation : échec conservé | [Rapport](benchmarks/TRANSFER_STRESS.md) |
| Qualification nouvelle série C | 288 | 144 positifs : 38 gains, 0 régression agrégée ; 144 contrôles : tous référence ; 24/24 sources permutées rejetées à qualification | [Rapport](benchmarks/TRANSFER_STRESS.md) |
| Audit fin A | 288 | 144 positifs : 39 gains, 0 régression agrégée, mais 2 pertes de rappel et 158 prédictions dégradées | [Rapport](benchmarks/CLASS_RECALL_AUDIT.md) |
| Audit sélectif B | 288 | 144 positifs : 4 gains, 0 régression globale/de rappel, 1 perte individuelle, +0,0675 pp ; référence source : 39 gains, 129 pertes, +2,09 pp | [Rapport](benchmarks/CLASS_RECALL_AUDIT.md) |
| **Total consigné** | **2 016** | Ne pas cumuler les gains ; les comparaisons et variantes partagent les mêmes cas. | Rapports et données |

Les pertes individuelles sont des événements de prédiction, non des exemples
uniques. Les résultats négatifs sont conservés. Le zéro régression universelle,
les gains sur données synthétiques difficiles et le transfert inter-LLM
restent non démontrés. Aucun résultat n'autorise une modification automatique
des poids du modèle de production.

## 4. Historique Git de la consolidation

| Commit | Travail |
|---|---|
| [4bfadc0](https://github.com/chadown62-glitch/apex-ia-/commit/4bfadc0355e0a2ad6a872b7a62a316b65d505d59) | Diagnostic de l'intégrité mémoire et audit apparié du transfert (21 tests) |
| [6258902](https://github.com/chadown62-glitch/apex-ia-/commit/6258902d70c83a4b25d5bc3debff9b0e3f0b3863) | Publication des 17 archives E001–E094/R6 |
| [ee8e4f7](https://github.com/chadown62-glitch/apex-ia-/commit/ee8e4f7201ce208b34b06729df0c172a9224697a) | Validation d'entrées mémoire et couverture déterministe des audits (60 tests) |
| [9b7a08b](https://github.com/chadown62-glitch/apex-ia-/commit/9b7a08b83a4ec0cd729ae9c74d418ea7a989bd46) | Regroupement des branches #32 et #33 |
| [0bce37f](https://github.com/chadown62-glitch/apex-ia-/commit/0bce37f856dc73d125c19dd538795f098e9f6f38) | Contrainte unique des révisions concurrentes (68 tests locaux ciblés) |
| [db2f944](https://github.com/chadown62-glitch/apex-ia-/commit/db2f94474f538fac61d3f691d4f449fce84dfe09) | Benchmark Iris/Wine |
| [9ac8adc](https://github.com/chadown62-glitch/apex-ia-/commit/9ac8adc345863ed8d7e0243ebe10610ac82dfcc8) | Comparaison prudente, zéro régression agrégée observée sur 192 cas |
| [0502d9a](https://github.com/chadown62-glitch/apex-ia-/commit/0502d9a4194e12e609ff19b57887b61316d57748) | Stress et contrôles négatifs, qualification de source |
| [94960ec](https://github.com/chadown62-glitch/apex-ia-/commit/94960ecd3c889d525b084f3f479a4b11916b31b0) | Audit des pertes de rappel et prédictions individuelles |
| [7379257](https://github.com/chadown62-glitch/apex-ia-/commit/73792570e8935abe9a881f39cb8b79eac6886fe6) | Atomicité service mémoire / événement / audit (94 tests ciblés, 200 essais de panne) |

## 5. Matrice de suivi technique

Les identifiants ci-dessous servent à conserver une traçabilité stable.
Les états sont des preuves locales, pas des pourcentages arbitraires de
maturité du produit. Le fichier [tracking.json](tracking.json) reprend
les statuts sous forme exploitable par des outils.

| ID | Travail | Statut | Critère de clôture / preuve |
|---|---|---|---|
| RD-001 | Historique des archives et intégrité | Terminé pour le périmètre | 17 archives, objets Git et SHA-256 |
| MEM-001 | Diagnostic de révisions et provenance | Validé localement | Tests unitaires modèle et intégrité |
| MEM-002 | Validation stricte des entrées modèle | Validé localement | 31 tests du modèle, dont 19 historiques |
| MEM-003 | Unicité d'un successeur | Candidat | SQL SQLite, 100 courses ; migration ORM/PostgreSQL à exécuter |
| MEM-004 | Atomicité écriture/audit | Candidat | 200 injections de panne ; ORM/PostgreSQL à exécuter |
| MEM-005 | Persistance, réouverture et restauration complète | Partiel | Réouverture SQLite validée ; sauvegarde/restauration PostgreSQL absente |
| MEM-006 | Vérification du rappel structuré | Expérimental | Corpus réel, indépendant, contradictions et paraphrases ouvertes à qualifier |
| TR-001 | Transfert compatible hors production | Expérimental | Benchmarks et contre-exemples publiés |
| TR-002 | Zéro recul agrégé et par classe | Partiel | Plusieurs séries sans recul, mais échecs sur d'autres critères |
| TR-003 | Zéro perte individuelle avec gain positif | Non atteint | 1 perte résiduelle en dernière série et gain modeste |
| TR-004 | Généralisation sur domaines et architectures inédites | Non démontré | Données indépendantes autorisées et modèles compatibles évalués sous supervision |
| VAL-001 | Suite ORM SQLite réelle | À faire | Tests réels, aucun échec non expliqué |
| VAL-002 | Migration et transactions PostgreSQL réelles | À faire | Upgrade/downgrade, courses, rollback, restauration de sauvegarde |
| VAL-003 | Suite complète APEX / validation d'intégration | À faire | CI intégrale et tests locaux utilisateurs |
| REL-001 | Fusion et qualification sur machine utilisateur | Bloqué validation | Revue des résultats, feu vert explicite, PR #33 |
| DOC-001 | Mise à jour du suivi | En cours | Chaque commit important, nouveau résultat et régression doit actualiser ce registre |

## 6. Priorités restantes

- **P0 — validation de la fiabilité :** VAL-001, VAL-002, MEM-005. Vérifier
  les migrations sur une copie de test, la persistance, les rollback,
  la concurrence et les permissions existantes. Aucun conflit ne doit être
  effacé sans décision humaine.
- **P1 — qualification de recherche :** MEM-006, TR-002, TR-003, TR-004.
  Maintenir les contre-exemples, distinguer résultats agrégés et individuels,
  jeux synthétiques et indépendants, candidats expérimentaux et production.
- **P2 — intégration contrôlée :** VAL-003, REL-001. La suite intégrale et
  la revue humaine prévalent sur une annonce de réussite.

### Documents de référence

- [Rapport mémoire/transfert](../docs/MEMORY_TRANSFER_AUDIT.md)
- [Index des archives R&D](README.md)
- [Manifeste des archives](manifest.json)
- [Benchmarks complémentaires](benchmarks/README.md)
- [PR #33](https://github.com/chadown62-glitch/apex-ia-/pull/33) — source de
  référence pour l'état de la branche et les commits les plus récents.

Un résultat non exécuté est signalé comme tel. Aucun échec n'est effacé
pour atteindre un indicateur. Ce registre est une photo à date et doit être
actualisé après de nouveaux travaux.
