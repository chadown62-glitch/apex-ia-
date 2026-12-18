"""Optional local hardware snapshot. NVIDIA query is opt-in."""
import argparse
import json

from apex.hardware_snapshot import snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nvidia", action="store_true", help="query local NVIDIA VRAM via nvidia-smi")
    args = parser.parse_args()
    print(json.dumps(snapshot(include_nvidia=args.nvidia), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
