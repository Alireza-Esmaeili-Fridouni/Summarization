"""Generate the data splits, or verify that the committed ones regenerate exactly.

    python scripts/make_splits.py            # write splits/, refusing to change existing files
    python scripts/make_splits.py --verify   # regenerate in memory and compare

Exit status: 0 done or identical, 1 the files differ, 2 the splits could not be built.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from scisum.data.records import DataError
from scisum.data.splits import MANIFEST, differing_files, generate

ROOT = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--verify", action="store_true", help="compare only, write nothing")
    parser.add_argument("--overwrite", action="store_true", help="replace splits that differ")
    parser.add_argument("--dataset-dir", type=Path, default=ROOT.parent / "dataset")
    parser.add_argument("--splits-dir", type=Path, default=ROOT / "splits")
    args = parser.parse_args(argv)

    try:
        files = generate(args.dataset_dir)
    except (DataError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    counts = json.loads(files[MANIFEST])["counts"]
    print("\n".join(f"{name}: {count}" for name, count in counts.items()))
    differing = differing_files(files, args.splits_dir)
    if not differing:
        print(f"Identical to {args.splits_dir}")
        return 0
    existing = [name for name in differing if (args.splits_dir / name).exists()]
    if args.verify or (existing and not args.overwrite):
        print(f"Missing or different: {', '.join(differing)}", file=sys.stderr)
        return 1
    args.splits_dir.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():  # the manifest is last
        (args.splits_dir / name).write_bytes(data)
    print(f"Wrote {len(files)} files to {args.splits_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
