"""Audit explicitly supplied labelled cases and judge reports; no model calls."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from apex.judge_panel_audit import audit_panel
from apex.judge_qualification import JudgeLabel, JudgeRequirement
from scripts.compare_acceptance import _read


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path)
    args = parser.parse_args()
    try:
        data = _read(args.reports)
        if (not isinstance(data, dict)
                or set(data) != {"schema", "labels", "requirements", "predictions"}
                or data["schema"] != "apex.judge-panel-input.v1"
                or not isinstance(data["labels"], list)
                or not isinstance(data["requirements"], list)):
            raise ValueError("invalid panel input")
        if not 1 <= len(data["labels"]) <= 10000:
            raise ValueError("invalid case count")
        labels = tuple(JudgeLabel(**row) for row in data["labels"])
        requirements = tuple(JudgeRequirement(**row) for row in data["requirements"])
        result = audit_panel(labels, requirements, data["predictions"])
    except (OSError, ValueError, TypeError, RecursionError, OverflowError):
        print(json.dumps({"error": "invalid panel observations"}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["all_declared_requirements_met"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
