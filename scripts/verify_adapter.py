"""Check an explicitly supplied local adapter file against declared metadata.

This command does not download, deserialize, train, merge or activate weights.
"""
from __future__ import annotations

import argparse
import json
import os
import stat
from contextlib import contextmanager
from pathlib import Path

from apex.adapter_integrity import verify_adapter
from apex.adapter_manifest import AdapterCandidate, AdapterPlan, Method

JSON_LIMIT = 64 * 1024


@contextmanager
def _regular_file(path: Path):
    # Prevent ordinary accidental reads from devices and pipes. Check the
    # actual opened descriptor too; this is not an adversarial filesystem sandbox.
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("regular file required")
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("regular file required")
        yield stream, before
        after = os.fstat(stream.fileno())
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError("file changed while reading")


def _read_metadata(path: Path, fields: set[str]) -> dict:
    with _regular_file(path) as (stream, initial):
        raw = stream.read(JSON_LIMIT + 1)
        if len(raw) > JSON_LIMIT or len(raw) != initial.st_size:
            raise ValueError("invalid metadata size")

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate key")
            result[key] = value
        return result

    data = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(data, dict) or set(data) != fields:
        raise ValueError("invalid metadata fields")
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("artifact", type=Path)
    parser.add_argument("--max-bytes", type=int, required=True)
    args = parser.parse_args()
    try:
        if args.max_bytes <= 0:
            raise ValueError("positive byte budget required")
        data = _read_metadata(args.plan, set(AdapterPlan.__dataclass_fields__))
        plan = AdapterPlan(**{**data, "method": Method(data["method"])})
        candidate = AdapterCandidate(**_read_metadata(
            args.candidate, set(AdapterCandidate.__dataclass_fields__)))
        with _regular_file(args.artifact) as (stream, initial):
            if not 0 < initial.st_size <= args.max_bytes:
                raise ValueError("invalid artifact size")
            result = verify_adapter(stream, candidate, plan, max_bytes=args.max_bytes)
            if result["size_bytes"] != initial.st_size:
                raise ValueError("artifact size changed")
    except (OSError, ValueError, TypeError, RecursionError, OverflowError):
        print(json.dumps({"error": "invalid or mismatched local inputs"}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["digest_matches"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
