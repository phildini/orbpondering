#!/usr/bin/env python3
"""Precompute daily planetary positions into SQLite.

Examples:
    uv run python scripts/precompute_sky.py
    uv run python scripts/precompute_sky.py --start 2020-01-01 --end 2035-12-31
    ORBPONDERING_SKY_DB=/tmp/sky.db uv run python scripts/precompute_sky.py --force
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from orbpondering.sky import DEFAULT_SKY_DB
from orbpondering.sky_precompute import precompute


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--start",
        type=date.fromisoformat,
        default=date(2020, 1, 1),
        help="First date (default: 2020-01-01).",
    )
    parser.add_argument(
        "--end",
        type=date.fromisoformat,
        default=date(2035, 12, 31),
        help="Last date (default: 2035-12-31).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_SKY_DB,
        help="SQLite output path (default: $ORBPONDERING_SKY_DB or ~/.cache).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing database.",
    )
    args = parser.parse_args()
    output = precompute(args.start, args.end, args.output, force=args.force)
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
