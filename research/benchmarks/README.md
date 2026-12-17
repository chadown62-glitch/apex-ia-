# Independent offline transfer comparison — Iris / Wine

A frozen, small MLP source is trained on the original multiclass labels for
each dataset. The target model learns binary one-vs-rest labels on a separate
small target subset, either from raw features alone or from raw features plus
frozen source posteriors. Both target arms have the same labeled budget and
logistic regression architecture. Source, target pool, and final holdout
are disjoint within each seed. There is no candidate selection on the holdout,
no deployment, and no weight modification outside the small source training.

Both datasets are new relative to the preceding digits experiments, but the
target labels are derived from the source labels, making this deliberately
a compatible-task study with a strong source signal. Repeated splits and
derived tasks are correlated; 96 configurations are not 96 independent
datasets. Do not interpret the results as universal transfer, knowledge
portability between unrelated architectures, or LLM evidence.

| Dataset | Cases | Improved | Regressed | Unchanged | Mean delta (pp) | Worst delta (pp) |
|---|---:|---:|---:|---:|---:|---:|
| Iris | 48 | 28 | 6 | 14 | +11.02 | -20.00 |
| Wine | 48 | 38 | 4 | 6 | +3.67 | -18.52 |
| Total | 96 | 66 | 10 | 20 | +7.34 | -20.00 |

Reproduced twice with identical output SHA-256:
`1ee090b186075fb6eea2fa8923fdcdcbd49bce544cbabae475ef802b6ce07103`.

Environment: Python 3.12.16; NumPy 2.3.5; scikit-learn 1.8.0.
From the repository root, using an isolated experimental environment:

```sh
python -m pip install -r research/benchmarks/requirements.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=. python research/benchmarks/independent_transfer.py
```

The raw per-case metrics are saved in `independent_transfer_results.json`.
Packages and numerical libraries may produce different results on other
platforms. The benchmark has no production integration or auto-acceptance
mechanism.
