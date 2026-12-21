"""SQLite lookup for precomputed geocentric planetary positions."""

from __future__ import annotations

import os
import sqlite3
from datetime import date
from pathlib import Path

DEFAULT_SKY_DB = Path.home() / ".cache" / "orbpondering" / "sky.db"
SKY_DB_ENV = "ORBPONDERING_SKY_DB"


def sky_db_path() -> Path:
    """Return the configured sky database path."""
    configured = os.environ.get(SKY_DB_ENV)
    if configured:
        return Path(configured).expanduser()
    return DEFAULT_SKY_DB


def lookup_positions(d: date) -> dict[str, float] | None:
    """Return precomputed geocentric longitudes for a date, if available."""
    path = sky_db_path()
    if not path.exists():
        return None
    try:
        with sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True) as conn:
            rows = conn.execute(
                "SELECT body, longitude FROM positions WHERE date = ?",
                (d.isoformat(),),
            ).fetchall()
    except sqlite3.Error:
        return None
    if not rows:
        return None
    return {str(body): float(longitude) for body, longitude in rows}
