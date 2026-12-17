"""Offline qualification of source signal on new seeds, including a negative control."""
from __future__ import annotations

import json
from pathlib import Path

from transfer_stress import run

SERIES = {
    "initial": (701, 709, 719, 727, 733, 739),
    "confirmation": (743, 751, 757, 761, 769, 773),
}

if __name__ == "__main__":
    result = {
        "protocol": "new source-validation partition, fixed quality threshold over chance, independent target confirmation",
        "positive": run(source_check=True, series_seeds=SERIES),
        "permuted_source": run(source_check=True, permute_source=True, series_seeds=SERIES),
    }
    output = Path(__file__).with_name("transfer_source_check_results.json")
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v["aggregate"] for k, v in result.items() if isinstance(v, dict)}, indent=2))
