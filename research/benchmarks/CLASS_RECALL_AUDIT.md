# Class and individual prediction regression audit

Two offline studies on new seed series, 144 compatible and 144 permuted
control configurations each. Digits is reused with new partitions; each
synthetic dataset is separately generated. The evaluation conditions are
correlated within a dataset and seed, not statistically independent. All
decisions are fixed using validation subsets before final holdout labels
are used. No production model is modified.

## Why the metric matters

A positive mean accuracy or even zero **case-level** regressions can hide a
loss in one class or an individual example. An example regression means a
baseline-correct final-holdout prediction becomes incorrect. Repeated splits
mean these are prediction events, not counts of distinct people or examples.
A class regression means that either binary class has lower final-holdout
recall than the corresponding baseline, at a tolerance of 1e-12.

## A — audit of previous source qualification

| Arm (compatible) | Cases improved | Accuracy regressions | Balanced accuracy regressions | Class recall regressions | Individual losses | Mean accuracy gain (pp) |
|---|---:|---:|---:|---:|---:|---:|
| Direct | 97 | 34 | 38 | 67 | 901 | +2.61 |
| Source checked | 39 | 0 | 0 | 2 | 158 | +2.14 |
| Additional class validation | 39 | 0 | 0 | 2 | 158 | +2.14 |

The extra class validation criterion did not change decisions in A.
Worst class loss under source qualification: -1.66 pp.
All 144 permuted cases retain the baseline under source qualification
and extra class validation.

## B — fresh seed selective comparison

A fixed additional prediction comparator preserves confident base predictions;
the exploratory rule is evaluated offline on the same untouched final test,
with a strict validation comparison. This is not a production decision rule.

| Arm (compatible) | Cases improved | Accuracy regressions | Balanced accuracy regressions | Class recall regressions | Individual losses | Mean accuracy gain (pp) |
|---|---:|---:|---:|---:|---:|---:|
| Direct | 96 | 39 | 35 | 58 | 772 | +2.71 |
| Source checked | 39 | 0 | 0 | 1 | 129 | +2.09 |
| Additional class validation | 39 | 0 | 0 | 1 | 129 | +2.09 |
| Selective comparison | 4 | 0 | 0 | 0 | 1 | +0.0675 |

The selective comparator improves 36 individual prediction events and
regresses one. It reduces individual losses by 128/129 (99.22%) on this
study, but also reduces case-level gains sharply. It does **not** meet a
zero-individual-regression requirement, and the gain is small. All 144
permuted cases remain unchanged with the three guarded comparisons.

## Reproduction

Both studies were reproduced twice with identical raw JSON SHA-256
(archives decompress to the original files unchanged).

- class_recall_audit_results.json:
  fd7c4f92ecb4795431d207f26cfce2e51dfdb859741d4e2dfa097913ec83d708
- selective_recall_audit_results.json:
  ba2647a218423aa0c82d4ad6e108f9cbc0924c2a364e70fcbf045806f8adc838

17 research tests pass (12 preexisting, five new). Python 3.12.16,
NumPy 2.3.5, scikit-learn 1.8.0. From the repository root in an isolated
research environment:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=. python research/benchmarks/class_recall_audit.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=. python research/benchmarks/selective_recall_audit.py
PYTHONPATH=. python -m unittest discover -s research/benchmarks -p 'test_*.py'
```

Zero aggregate regressions does not establish zero individual regressions.
Neither experiment demonstrates a universal transfer guarantee.
