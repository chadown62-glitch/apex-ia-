"""Fresh-seed offline comparison of a fixed selective prediction arm."""
from __future__ import annotations

import json
from pathlib import Path

from class_recall_audit import run

SERIES = {
    "initial": (863, 877, 881, 883, 887, 907),
    "confirmation": (911, 919, 929, 937, 941, 947),
}

if __name__ == "__main__":
    result = run(seeds_by_series=SERIES, selective=True)
    result["protocol"] = "fixed selective comparator, same untouched holdout and disjoint validation"
    output = Path(__file__).with_name("selective_recall_audit_results.json")
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({c: {k: v for k, v in r.items() if k != "by_series"}
                      for c, r in result["report"].items()}, indent=2))
