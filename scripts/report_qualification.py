"""Summarize a local, manually supplied qualification register."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from apex.qualification_dashboard import render_html
from apex.qualification_register_report import load_report, render_text
from scripts.compare_acceptance import _read


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("register", type=Path)
    parser.add_argument("--format", choices=("json", "text", "html"), default="text")
    args = parser.parse_args()
    try:
        result = load_report(_read(args.register))
    except (OSError, ValueError, TypeError, RecursionError, OverflowError):
        print(json.dumps({"error": "invalid or mismatched register input"}))
        return 2
    # Keep redirected reports portable across Windows and Linux code pages.
    sys.stdout.reconfigure(encoding="utf-8")
    if args.format == "json":
        output = json.dumps(result, indent=2)
    elif args.format == "html":
        output = render_html(result)
    else:
        output = render_text(result)
    print(output)
    # Successful formatting is not a release gate or an acceptance verdict.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
