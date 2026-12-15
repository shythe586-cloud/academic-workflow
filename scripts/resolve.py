"""Resolve academic methods inside this user-level workflow only."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "references" / "modules"
MODULES = {d.name for d in LIB.iterdir() if d.is_dir()}


def resolve(project, key):
    # Keep the old argument for callers, even if the former project is gone.
    if key not in MODULES:
        raise ValueError(f"Unknown method: {key}")
    name = "reviewer-backends.md" if key == "shared-references" else "guide.md"
    guide = (LIB / key / name).resolve()
    if not guide.is_relative_to(ROOT) or not guide.is_file():
        raise FileNotFoundError(guide)
    return {"source": "bundled", "path": str(guide)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", help=argparse.SUPPRESS)
    parser.add_argument("modules", nargs="+", choices=sorted(MODULES))
    args = parser.parse_args()
    print(json.dumps({k: resolve(args.project, k) for k in args.modules}, ensure_ascii=False, indent=2))
