"""Offline transfer stress comparison on independent synthetic datasets and digits.

Three fixed comparison arms; no production activation or weight changes.
The test partition is scored only after all choices are frozen.
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict
from pathlib import Path

import numpy as np
from sklearn.datasets import load_digits, make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from apex.research.transfer_audit import PairedScore, summarize_transfer
from guarded_transfer import validation_decision

SERIES = {
    "initial": (601, 607, 613, 617, 619, 631),
    "confirmation": (641, 643, 647, 653, 659, 661),
}
BUDGETS = (10, 20)


def dataset(name, seed):
    if name == "digits":
        d = load_digits()
        return d.data / 16.0, d.target
    return make_classification(
        n_samples=900, n_features=24, n_informative=10, n_redundant=4,
        n_classes=3, n_clusters_per_class=2, class_sep=0.9,
        flip_y=0.08, random_state=seed,
    )


def targets(name, y):
    if name == "digits":
        return {"parity": y % 2, "high": (y >= 5).astype(int),
                "prime": np.isin(y, [2, 3, 5, 7]).astype(int)}
    return {f"class_{i}": (y == i).astype(int) for i in np.unique(y)}


def paired_stats(base, candidate, labels):
    b = base == labels
    c = candidate == labels
    wins = int(np.sum(~b & c))
    losses = int(np.sum(b & ~c))
    n = wins + losses
    p = sum(math.comb(n, k) for k in range(wins, n + 1)) / 2**n
    return wins, losses, p, (wins - losses) / len(labels)


def split_check(*parts):
    distinct = set.union(*(set(p) for p in parts))
    if len(distinct) != sum(map(len, parts)):
        raise ValueError("split overlap")


def run(*, permute_source=False, source_check=False, series_seeds=None):
    series_seeds = SERIES if series_seeds is None else series_seeds
    rows = []
    for series, seeds in series_seeds.items():
        for name in ("digits", "synthetic"):
            for seed in seeds:
                x, y = dataset(name, seed)
                source, rem = train_test_split(np.arange(len(y)), train_size=.4,
                                               stratify=y, random_state=seed)
                pool, test = train_test_split(rem, test_size=1/3, stratify=y[rem],
                                              random_state=seed + 1)
                split_check(source, pool, test)
                neural = make_pipeline(StandardScaler(), MLPClassifier(
                    hidden_layer_sizes=(32,), solver="adam", max_iter=160,
                    random_state=seed, early_stopping=True,
                ))
                source_labels = y[source]
                if permute_source:
                    source_labels = np.random.default_rng(seed + 10000).permutation(source_labels)
                quality = None
                if source_check:
                    source_fit, source_val = train_test_split(
                        np.arange(len(source)), test_size=.25,
                        stratify=source_labels, random_state=seed + 2,
                    )
                    neural.fit(x[source[source_fit]], source_labels[source_fit])
                    quality = float(balanced_accuracy_score(
                        source_labels[source_val], neural.predict(x[source[source_val]])
                    ))
                else:
                    neural.fit(x[source], source_labels)
                features = np.column_stack((x, neural.predict_proba(x)))
                for task_num, (task, y01) in enumerate(targets(name, y).items()):
                    for budget in BUDGETS:
                        rng = np.random.default_rng(seed * 1000 + task_num * 50 + budget)
                        train = np.concatenate([
                            rng.choice(pool[y01[pool] == label], budget, replace=False)
                            for label in (0, 1)
                        ])
                        validation = np.setdiff1d(pool, train)
                        va, vb = train_test_split(validation, test_size=.5, stratify=y01[validation],
                                                  random_state=seed + task_num)
                        split_check(source, train, va, vb, test)
                        raw = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500))
                        aug = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500))
                        raw.fit(x[train], y01[train])
                        aug.fit(features[train], y01[train])
                        def predict(indices):
                            a = raw.predict_proba(x[indices])[:, 1]
                            b = aug.predict_proba(features[indices])[:, 1]
                            return {"base": (a >= .5).astype(int), "direct": (b >= .5).astype(int),
                                    "blend": ((a + b) / 2 >= .5).astype(int)}
                        v = predict(validation)
                        strict_direct = validation_decision(v["base"] == y01[validation],
                                                            v["direct"] == y01[validation])[0]
                        strict_blend = validation_decision(v["base"] == y01[validation],
                                                           v["blend"] == y01[validation])[0]
                        a = predict(va)
                        # Candidate selection exclusively on first validation half.
                        choice = max(("direct", "blend"),
                                     key=lambda k: np.mean(a[k] == y01[va]))
                        b = predict(vb)
                        wins, losses, p, delta = paired_stats(b["base"], b[choice], y01[vb])
                        # Predeclared offline comparator, independent confirmatory half.
                        confirmed = wins >= 5 and p <= .01 and delta >= .04 and 5 * losses <= wins
                        # All decisions fixed before inspecting test scores.
                        z = predict(test)
                        scores = {k: float(np.mean(vv == y01[test])) for k, vv in z.items()}
                        row = dict(
                            series=series, dataset=name, seed=seed, task=task, budget=budget,
                            validation_n=len(validation), test_n=len(test),
                            baseline=scores["base"], direct=scores["direct"], blend=scores["blend"],
                            strict_direct=scores["direct"] if strict_direct else scores["base"],
                            strict_blend=scores["blend"] if strict_blend else scores["base"],
                            split_confirm=scores[choice] if confirmed else scores["base"],
                            selected_direct=bool(strict_direct), selected_blend=bool(strict_blend),
                            split_choice=choice, split_accepted=bool(confirmed),
                            confirm_wins=wins, confirm_losses=losses, confirm_p=p, confirm_delta=delta,
                        )
                        if source_check:
                            passed = quality >= 1 / len(np.unique(y)) + .15
                            row.update(source_balanced_accuracy=quality, source_quality_passed=bool(passed),
                                       source_checked=scores[choice] if confirmed and passed else scores["base"],
                                       source_checked_accepted=bool(confirmed and passed))
                        rows.append(row)
    methods = ("direct", "blend", "strict_direct", "strict_blend", "split_confirm")
    if source_check:
        methods += ("source_checked",)
    def report(items):
        result = {}
        for m in methods:
            result[m] = asdict(summarize_transfer([PairedScore(
                f"{r['series']}:{r['dataset']}:{r['seed']}:{r['task']}:{r['budget']}",
                r["baseline"], r[m]) for r in items]))
        result["accepted"] = {
            "strict_direct": sum(r["selected_direct"] for r in items),
            "strict_blend": sum(r["selected_blend"] for r in items),
            "split_confirm": sum(r["split_accepted"] for r in items),
        }
        if source_check:
            result["accepted"]["source_checked"] = sum(r["source_checked_accepted"] for r in items)
        return result
    return {"series_seeds": series_seeds, "budgets": BUDGETS,
            "aggregate": report(rows),
            "by_series": {s: report([r for r in rows if r["series"] == s]) for s in series_seeds},
            "by_dataset": {d: report([r for r in rows if r["dataset"] == d])
                           for d in ("digits", "synthetic")},
            "rows": rows}


if __name__ == "__main__":
    result = run()
    path = Path(__file__).with_name("transfer_stress_results.json")
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=2))
