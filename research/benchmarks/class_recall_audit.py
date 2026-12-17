"""Offline check for class-level losses hidden by aggregate transfer scores.

Models are small bundled-data experiments only. Candidate decisions use
validation labels and remain frozen before the holdout. No production action.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from transfer_stress import dataset, paired_stats, split_check, targets

SEEDS = {
    "initial": (787, 797, 809, 811, 821, 823),
    "confirmation": (827, 829, 839, 853, 857, 859),
}
BUDGETS = (10, 20)


def class_deltas(base, candidate, labels):
    b = np.asarray(base)
    c = np.asarray(candidate)
    y = np.asarray(labels)
    if b.ndim != 1 or b.shape != c.shape or b.shape != y.shape or b.size == 0:
        raise ValueError("nonempty aligned prediction and label vectors required")
    if set(np.unique(y)) != {0, 1}:
        raise ValueError("both binary classes must be represented")
    return [
        float(np.mean(c[y == label] == label) - np.mean(b[y == label] == label))
        for label in (0, 1)
    ]


def metrics(base, candidate, labels):
    deltas = class_deltas(base, candidate, labels)
    b = base == labels
    c = candidate == labels
    return {
        "accuracy_delta": float(c.mean() - b.mean()),
        "balanced_accuracy_delta": float(np.mean(deltas)),
        "class0_recall_delta": deltas[0],
        "class1_recall_delta": deltas[1],
        "examples_improved": int(np.sum(~b & c)),
        "examples_regressed": int(np.sum(b & ~c)),
        "n": int(len(labels)),
    }


def summarize(rows, arm):
    entries = [r[arm] for r in rows]
    return dict(
        cases=len(rows),
        accepted=sum(r[f"{arm}_selected"] for r in rows),
        aggregate_regressions=sum(x["accuracy_delta"] < -1e-12 for x in entries),
        aggregate_improved=sum(x["accuracy_delta"] > 1e-12 for x in entries),
        balanced_regressions=sum(x["balanced_accuracy_delta"] < -1e-12 for x in entries),
        class_recall_regressions=sum(min(x["class0_recall_delta"], x["class1_recall_delta"]) < -1e-12
                                   for x in entries),
        individual_examples_regressed=sum(x["examples_regressed"] for x in entries),
        individual_examples_improved=sum(x["examples_improved"] for x in entries),
        mean_accuracy_delta=float(np.mean([x["accuracy_delta"] for x in entries])),
        worst_class_delta=min(min(x["class0_recall_delta"], x["class1_recall_delta"]) for x in entries),
        worst_accuracy_delta=min(x["accuracy_delta"] for x in entries),
    )


def run(*, seeds_by_series=None, selective=False):
    seeds_by_series = SEEDS if seeds_by_series is None else seeds_by_series
    rows = []
    for condition in ("compatible", "permuted"):
        for series, seeds in seeds_by_series.items():
            for name in ("digits", "synthetic"):
                for seed in seeds:
                    x, labels = dataset(name, seed)
                    source, remainder = train_test_split(np.arange(len(labels)), train_size=.4,
                                                          stratify=labels, random_state=seed)
                    pool, test = train_test_split(remainder, test_size=1/3,
                                                  stratify=labels[remainder], random_state=seed + 1)
                    split_check(source, pool, test)
                    source_y = labels[source]
                    if condition == "permuted":
                        source_y = np.random.default_rng(seed + 10000).permutation(source_y)
                    sf, sv = train_test_split(np.arange(len(source)), test_size=.25,
                                              stratify=source_y, random_state=seed + 2)
                    split_check(source[sf], source[sv], pool, test)
                    neural = make_pipeline(StandardScaler(), MLPClassifier(
                        hidden_layer_sizes=(32,), solver="adam", max_iter=160,
                        random_state=seed, early_stopping=True,
                    ))
                    neural.fit(x[source[sf]], source_y[sf])
                    source_score = float(balanced_accuracy_score(
                        source_y[sv], neural.predict(x[source[sv]])))
                    source_ok = source_score >= 1 / len(np.unique(labels)) + .15
                    augmented = np.column_stack((x, neural.predict_proba(x)))
                    for task_num, (task, y) in enumerate(targets(name, labels).items()):
                        for budget in BUDGETS:
                            rng = np.random.default_rng(seed * 1000 + task_num * 50 + budget)
                            train = np.concatenate([
                                rng.choice(pool[y[pool] == label], budget, replace=False)
                                for label in (0, 1)
                            ])
                            valid = np.setdiff1d(pool, train)
                            va, vb = train_test_split(valid, test_size=.5, stratify=y[valid],
                                                      random_state=seed + task_num)
                            split_check(source[sf], source[sv], train, va, vb, test)
                            raw = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500))
                            aug = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500))
                            raw.fit(x[train], y[train])
                            aug.fit(augmented[train], y[train])

                            def predict(indices):
                                a = raw.predict_proba(x[indices])[:, 1]
                                b = aug.predict_proba(augmented[indices])[:, 1]
                                out = {"base": (a >= .5).astype(int), "direct": (b >= .5).astype(int),
                                       "blend": ((a + b) / 2 >= .5).astype(int)}
                                if selective:
                                    # Fixed experimental comparator: preserve confident baseline predictions.
                                    mask = (np.maximum(a, 1-a) <= .65) & (np.maximum(b, 1-b) >= .8)
                                    out["selective"] = np.where(mask, out["direct"], out["base"])
                                return out

                            a = predict(va)
                            choice = max(("direct", "blend"), key=lambda k: np.mean(a[k] == y[va]))
                            b = predict(vb)
                            wins, losses, p, delta = paired_stats(b["base"], b[choice], y[vb])
                            class_valid = class_deltas(b["base"], b[choice], y[vb])
                            qualified = source_ok and wins >= 5 and p <= .01 and delta >= .04 and 5 * losses <= wins
                            class_ok = qualified and min(class_valid) >= -1e-12
                            if selective:
                                sw, sl, sp, sd = paired_stats(b["base"], b["selective"], y[vb])
                                sc = class_deltas(b["base"], b["selective"], y[vb])
                                selective_ok = source_ok and sl == 0 and sw >= 7 and sp <= .01 and sd >= .02 and min(sc) >= -1e-12
                            # Results for all arms share the same untouched final test.
                            z = predict(test)
                            row = dict(condition=condition, series=series, dataset=name, seed=seed,
                                       task=task, budget=budget, source_score=source_score,
                                       source_ok=bool(source_ok), choice=choice,
                                       validation_class_deltas=class_valid,
                                       validation_wins=wins, validation_losses=losses,
                                       validation_p=p, validation_delta=delta,
                                       direct_selected=True, source_selected=bool(qualified),
                                       class_selected=bool(class_ok))
                            for arm, pred in (
                                ("direct", z["direct"]),
                                ("source", z[choice] if qualified else z["base"]),
                                ("class", z[choice] if class_ok else z["base"]),
                            ):
                                row[arm] = metrics(z["base"], pred, y[test])
                            if selective:
                                row.update(selective_selected=bool(selective_ok),
                                           selective_validation_wins=sw, selective_validation_losses=sl,
                                           selective_validation_p=sp, selective_validation_delta=sd)
                                row["selective"] = metrics(z["base"], z["selective"] if selective_ok else z["base"], y[test])
                            rows.append(row)
    report = {}
    methods = ("direct", "source", "class", "selective") if selective else ("direct", "source", "class")
    for condition in ("compatible", "permuted"):
        subset = [r for r in rows if r["condition"] == condition]
        report[condition] = {m: summarize(subset, m) for m in methods}
        report[condition]["by_series"] = {
            s: {m: summarize([r for r in subset if r["series"] == s], m)
                for m in methods} for s in seeds_by_series
        }
    return {"protocol": "offline per-class recall audit; class criterion on independent validation",
            "seeds": seeds_by_series, "report": report, "rows": rows}


if __name__ == "__main__":
    result = run()
    output = Path(__file__).with_name("class_recall_audit_results.json")
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({c: {k: v for k, v in r.items() if k != "by_series"}
                      for c, r in result["report"].items()}, indent=2))
