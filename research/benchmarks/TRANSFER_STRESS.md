# Transfer robustness stress studies (offline)

Three sequential experiments, no runtime integration or automatic promotion.
Targets are related to the multiclass source task; the synthetic data are
independently generated per seed, while Digits reuses the educational dataset
under different splits. Configurations sharing data are correlated. The
metric is accuracy per paired classification case, not individual predictions.

## A — Larger holdouts and candidate comparison

New seeds, 144 cases (72 Digits, 72 synthetic), target budgets 10/20 per
binary class. The frozen source neural representation is evaluated against
the same target-only reference. A fixed probability blend and strict
single-validation comparators are included. A separate experimental comparator
selects a candidate on one validation split and checks it on another;
the independent final test labels are not consulted until decisions are fixed.

| Arm | Cases | Improved | Regressed | Unchanged | Mean gain (pp) |
|---|---:|---:|---:|---:|---:|
| Direct | 144 | 102 | 37 | 5 | +2.91 |
| Blend | 144 | 100 | 29 | 15 | +1.81 |
| Strict direct | 144 | 0 | 0 | 144 | 0 |
| Strict blend | 144 | 0 | 0 | 144 | 0 |
| Split confirmation | 144 | 38 | 0 | 106 | +2.23 |

Split confirmation improves 18/72 initial and 20/72 confirmation cases,
all on Digits. No improvement on synthetic data. Zero regressions on this
particular positive study alone is not sufficient.

## B — Negative control of A

Same seeds and target splits as A; source training labels are permuted
within the source partition. Baseline scores remain identical.

| Arm | Improved | Regressed | Unchanged |
|---|---:|---:|---:|
| Direct | 59 | 75 | 10 |
| Blend | 62 | 59 | 23 |
| Split confirmation | 1 | **1** | 142 |

The negative control breaks the zero-regression result: two cases are
accepted and one regresses (-1.11 points). This failure is retained, not
removed or recomputed using holdout-driven threshold changes.

## C — New-seed source quality qualification

A new set of 12 seeds, 144 positive and 144 permuted-control cases.
A separate source-label validation subset is reserved before training;
source balanced accuracy is compared to chance + 15 points.
A fixed experimental comparison then evaluates the combination with
split confirmation from A. The target models receive the same labeled budget
and the final holdout is not used to select a candidate.

| Arm | Cases | Improved | Regressed | Unchanged | Mean delta (pp) |
|---|---:|---:|---:|---:|---:|
| Positive direct | 144 | 95 | 36 | 13 | +2.67 |
| Positive source checked | 144 | 38 | 0 | 106 | +2.02 |
| Permuted direct | 144 | 51 | 77 | 16 | -0.53 |
| Permuted source checked | 144 | 0 | 0 | 144 | 0 |

Source qualification passes 13/24 compatible sources and 0/24 permuted
sources. The positive improvements are all on Digits; synthetic cases
provide no improvement under the conservative comparison. The target-only
split confirmation also rejects every permuted case in C, so this study
does not isolate a causal reduction attributable specifically to the extra
source check. The failure in B remains evidence against a universal guarantee.

## Reproducibility

Each experiment was run twice, matching the raw JSON SHA-256 exactly.
The repository stores the complete results as deterministic gzip archives;
decompression recovers the raw JSON byte for byte.

| Raw JSON | SHA-256 |
|---|---|
| transfer_stress_results.json | 8b171478049ba1234a3db4c1e4ec9c1cd54a505f22b0ece046a24a861e1a812a |
| transfer_negative_control_results.json | b22a77805e4d532546c49dc1c9d988f1dd3a493ebef2cb34ad18b174f611d8fb |
| transfer_source_check_results.json | ae85fdeea2b6494ba5fba8109258b732fb6b9b1e8c23562585928d60f49b4d21 |

Python 3.12.16; NumPy 2.3.5; scikit-learn 1.8.0. In an isolated research
environment, from the repository root:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=. python research/benchmarks/transfer_stress.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=. python research/benchmarks/transfer_negative_control.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=. python research/benchmarks/transfer_source_check.py
PYTHONPATH=. python -m unittest discover -s research/benchmarks -p 'test_*.py'
```

12 research tests passed, including six preexisting. No LLM evidence,
no universal proof, no model deployment.
