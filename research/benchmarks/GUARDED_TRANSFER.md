# Regression-controlled transfer — offline Iris / Wine experiment

Seed series were fixed before this run. The two datasets are the same as
the preceding exploratory comparison, but 16 new seeds and disjoint
source/train/validation/test partitions were used. Splits reuse the same
underlying datasets and tasks; they are not independent population samples.

The candidate is the same frozen-source-posterior augmentation as before.
The rule is fixed before scoring the holdout: require at least five
validation improvements, no validation-example loss, one-sided exact paired
sign-test p <= 0.05, and validation gain >= 10 percentage points. Otherwise,
retain baseline predictions for the evaluated case. This is a conservative
offline comparison, not a production model acceptance system.

| Series | Method | Cases | Improved | Regressed | Unchanged | Mean delta (pp) |
|---|---|---:|---:|---:|---:|---:|
| Initial | Direct | 96 | 71 | 6 | 19 | +8.22 |
| Initial | Guarded | 96 | 21 | 0 | 75 | +3.30 |
| Confirmation | Direct | 96 | 62 | 5 | 29 | +6.67 |
| Confirmation | Guarded | 96 | 11 | 0 | 85 | +2.70 |
| Combined | Direct | 192 | 133 | 11 | 48 | +7.44 |
| Combined | Guarded | 192 | 32 | 0 | 160 | +3.00 |

32/192 cases accepted; all 32 improved on the held-out score. 160 cases
retained baseline. Worst observed direct regression: -26.67 pp; guarded:
0 pp. Regressions are measured per case on aggregate classification accuracy,
not per prediction. Zero observed is not a guarantee of no regressions on
future data. No cross-architecture LLM claim, production deployment, or
automatic acceptance of model changes.

Two identical executions: result SHA-256
`d90a40f9aa1e0422525d27a845d2bb4fcbe26a5a10e9d9a764bb898ef278416c`.
Six unit tests of the validation rule passed. Python 3.12.16; NumPy 2.3.5;
scikit-learn 1.8.0. Run in isolated research environment from repo root:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=. python research/benchmarks/guarded_transfer.py
PYTHONPATH=. python -m unittest discover -s research/benchmarks -p test_guarded_transfer.py
```
