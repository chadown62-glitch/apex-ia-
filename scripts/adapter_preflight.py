"""Check an explicitly supplied local adapter plan, corpus and memory snapshot.

No model download, training, activation, network request or corpus export.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from apex.adapter_manifest import AdapterPlan, Method
from apex.adapter_preflight import preflight
from apex.corpus_quality import CorpusSplit, Example
from scripts.compare_acceptance import _read

CORPUS_LIMIT = 8 * 1024 * 1024


def _read_corpus(path: Path) -> CorpusSplit:
    with path.open("rb") as stream:
        raw = stream.read(CORPUS_LIMIT + 1)
    if len(raw) > CORPUS_LIMIT:
        raise ValueError("corpus exceeds 8 MiB")

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate key")
            result[key] = value
        return result

    data = json.loads(raw, object_pairs_hook=unique)
    names = ("train", "validation", "test")
    if not isinstance(data, dict) or set(data) != set(names):
        raise ValueError("three explicit partitions required")
    if any(not isinstance(data[name], list) for name in names):
        raise ValueError("invalid partitions")
    if sum(len(data[name]) for name in names) > 100000:
        raise ValueError("too many examples")
    fields = {"prompt", "answer", "group", "source", "licence"}
    parts = []
    for name in names:
        rows = data[name]
        if any(not isinstance(row, dict) or set(row) != fields for row in rows):
            raise ValueError("invalid corpus row")
        parts.append(tuple(Example(**row) for row in rows))
    return CorpusSplit(*parts)


def _read_plan(path: Path) -> AdapterPlan:
    data = _read(path)
    fields = set(AdapterPlan.__dataclass_fields__)
    if not isinstance(data, dict) or set(data) != fields:
        raise ValueError("invalid plan fields")
    return AdapterPlan(**{**data, "method": Method(data["method"])})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("hardware", type=Path)
    for name in ("gpu-index", "ram-estimate-bytes", "vram-estimate-bytes",
                 "ram-margin-bytes", "vram-margin-bytes"):
        parser.add_argument("--" + name, required=True, type=int)
    args = parser.parse_args()
    try:
        result = preflight(_read_plan(args.plan), _read_corpus(args.corpus), _read(args.hardware),
                           gpu_index=args.gpu_index, ram_estimate_bytes=args.ram_estimate_bytes,
                           vram_estimate_bytes=args.vram_estimate_bytes,
                           ram_margin_bytes=args.ram_margin_bytes, vram_margin_bytes=args.vram_margin_bytes)
    except (OSError, ValueError, TypeError, RecursionError, UnicodeError):
        print(json.dumps({"error": "invalid or mismatched local inputs"}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["within_declared_snapshot_budgets"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
