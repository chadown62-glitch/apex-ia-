"""Offline estimate of regression reduction on small compatible classification tasks.

The decision uses only a held-out portion of the target pool; final test labels
are never used to choose the evaluated prediction arm. Not a deployment gate.
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict
from pathlib import Path

import numpy as np
from sklearn.datasets import load_iris, load_wine
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from apex.research.transfer_audit import PairedScore, summarize_transfer

SERIES = {
    "initial": (457, 461, 463, 467, 479, 487, 491, 499),
    "confirmation": (503, 509, 521, 523, 541, 547, 557, 563),
}
BUDGETS = (4, 8)


def validation_decision(base_correct, candidate_correct):
    """Fixed, stringent offline rule: no observed validation loss, >=5 wins."""
    base = np.asarray(base_correct, dtype=bool)
    cand = np.asarray(candidate_correct, dtype=bool)
    if base.ndim != 1 or base.shape != cand.shape or base.size == 0:
        raise ValueError("nonempty aligned correctness vectors required")
    wins = int(np.sum(~base & cand))
    losses = int(np.sum(base & ~cand))
    total = wins + losses
    p_value = sum(math.comb(total, k) for k in range(wins, total + 1)) / 2**total
    delta = (wins - losses) / base.size
    accepted = losses == 0 and wins >= 5 and p_value <= 0.05 and delta >= 0.10
    return accepted, wins, losses, p_value, delta


def run():
    rows = []
    for series, seeds in SERIES.items():
        for dataset, loader in (("iris", load_iris), ("wine", load_wine)):
            data = loader()
            x, y = data.data, data.target
            for seed in seeds:
                source, remainder = train_test_split(
                    np.arange(len(y)), train_size=0.4, stratify=y, random_state=seed
                )
                pool, test = train_test_split(
                    remainder, test_size=0.5, stratify=y[remainder], random_state=seed + 1
                )
                neural = make_pipeline(StandardScaler(), MLPClassifier(
                    hidden_layer_sizes=(16,), solver="lbfgs", max_iter=500, random_state=seed
                ))
                neural.fit(x[source], y[source])
                features = np.column_stack((x, neural.predict_proba(x)))
                for cls in np.unique(y):
                    target = (y == cls).astype(int)
                    for budget in BUDGETS:
                        rng = np.random.default_rng(seed * 100 + int(cls) * 10 + budget)
                        train = np.concatenate([
                            rng.choice(pool[target[pool] == label], budget, replace=False)
                            for label in (0, 1)
                        ])
                        validation = np.setdiff1d(pool, train)
                        groups = [set(source), set(train), set(validation), set(test)]
                        assert sum(map(len, groups)) == len(set.union(*groups)) == len(y)
                        baseline = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500))
                        candidate = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500))
                        baseline.fit(x[train], target[train])
                        candidate.fit(features[train], target[train])
                        decision, wins, losses, p, delta = validation_decision(
                            baseline.predict(x[validation]) == target[validation],
                            candidate.predict(features[validation]) == target[validation],
                        )
                        # The decision is fixed before scoring the holdout.
                        b = float(baseline.score(x[test], target[test]))
                        c = float(candidate.score(features[test], target[test]))
                        rows.append(dict(
                            series=series, dataset=dataset, seed=seed, class_id=int(cls),
                            budget=budget, validation_n=len(validation), test_n=len(test),
                            validation_wins=wins, validation_losses=losses,
                            validation_p=p, validation_delta=delta, accepted=bool(decision),
                            baseline=b, direct=c, guarded=c if decision else b,
                        ))
    def summarize(items, method):
        scores = [PairedScore(
            f"{r['series']}:{r['dataset']}:{r['seed']}:{r['class_id']}:{r['budget']}",
            r["baseline"], r[method],
        ) for r in items]
        return asdict(summarize_transfer(scores))
    def report(items):
        return {
            "direct": summarize(items, "direct"),
            "guarded": summarize(items, "guarded"),
            "accepted": sum(r["accepted"] for r in items),
        }
    return {
        "protocol": "fixed validation rule before test, no holdout selection; same educational datasets as prior benchmark",
        "seeds": SERIES, "budgets_per_class": BUDGETS,
        "aggregate": report(rows),
        "by_series": {s: report([r for r in rows if r["series"] == s]) for s in SERIES},
        "by_dataset": {d: report([r for r in rows if r["dataset"] == d]) for d in ("iris", "wine")},
        "rows": rows,
    }


if __name__ == "__main__":
    result = run()
    output = Path(__file__).with_name("guarded_transfer_results.json")
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=2))
