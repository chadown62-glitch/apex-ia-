"""Small offline comparison: frozen neural source vs target-only baseline.

No weight transfer or production model changes. All splits are disjoint.
Uses only bundled public scikit-learn educational datasets.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from sklearn.datasets import load_iris, load_wine
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from apex.research.transfer_audit import PairedScore, summarize_transfer

SEEDS = (401, 409, 419, 421, 431, 433, 439, 443)
BUDGETS = (4, 8)


def run() -> dict:
    rows = []
    for dataset, loader in (("iris", load_iris), ("wine", load_wine)):
        bunch = loader()
        x, y = bunch.data, bunch.target
        classes = np.unique(y)
        for seed in SEEDS:
            source, remainder = train_test_split(
                np.arange(len(y)), train_size=0.4, stratify=y, random_state=seed
            )
            pool, test = train_test_split(
                remainder, test_size=0.5, stratify=y[remainder], random_state=seed + 1
            )
            assert len(set(source) | set(pool) | set(test)) == len(y)
            assert not (set(source) & set(pool) or set(source) & set(test) or set(pool) & set(test))
            neural = make_pipeline(
                StandardScaler(),
                MLPClassifier(hidden_layer_sizes=(16,), solver="lbfgs", max_iter=500,
                              random_state=seed),
            )
            neural.fit(x[source], y[source])
            # Frozen source. No fitting on target examples or holdout.
            features = np.column_stack((x, neural.predict_proba(x)))
            for cls in classes:
                target = (y == cls).astype(int)
                for budget in BUDGETS:
                    rng = np.random.default_rng(seed * 100 + int(cls) * 10 + budget)
                    idx = np.concatenate([
                        rng.choice(pool[target[pool] == label], budget, replace=False)
                        for label in (0, 1)
                    ])
                    baseline = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500))
                    candidate = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500))
                    baseline.fit(x[idx], target[idx])
                    candidate.fit(features[idx], target[idx])
                    rows.append({
                        "dataset": dataset, "seed": seed, "class": int(cls), "budget": budget,
                        "test_n": len(test),
                        "baseline": float(baseline.score(x[test], target[test])),
                        "candidate": float(candidate.score(features[test], target[test])),
                    })
    def report(items):
        from dataclasses import asdict
        scores = [
            PairedScore(f"{r['dataset']}:{r['seed']}:{r['class']}:{r['budget']}",
                        r["baseline"], r["candidate"])
            for r in items
        ]
        return asdict(summarize_transfer(scores))
    return {
        "protocol": "disjoint source, target pool and final test; fixed models; no model selection on test",
        "seeds": list(SEEDS), "budgets_per_class": list(BUDGETS),
        "aggregate": report(rows),
        "by_dataset": {d: report([r for r in rows if r["dataset"] == d]) for d in ("iris", "wine")},
        "rows": rows,
    }


if __name__ == "__main__":
    result = run()
    output = Path(__file__).with_name("independent_transfer_results.json")
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=2))
