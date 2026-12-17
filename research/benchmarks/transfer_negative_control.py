"""Offline negative control: randomize source labels without changing target splits."""
from __future__ import annotations

import json
from pathlib import Path

from transfer_stress import run

if __name__ == "__main__":
    result = run(permute_source=True)
    result["control"] = "Source labels permuted within source partition using fixed per-seed RNG."
    output = Path(__file__).with_name("transfer_negative_control_results.json")
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=2))
