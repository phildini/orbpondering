"""Precompute daily geocentric planetary positions into SQLite.

The source is the JPL DE440/DE441 ephemeris through Astropy, matching the
runtime calculations. The database is an optimization, not a different model.
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
from astropy.coordinates import (
    SkyCoord,
    get_body,
    get_sun,
    solar_system_ephemeris,
)
from astropy.time import Time

from orbpondering.compose import PHASE_IDS
from orbpondering.sky import DEFAULT_SKY_DB
from orbpondering.utils import zodiac_sign_for_degree

BODIES = (
    "sun",
    "moon",
    "mercury",
    "venus",
    "mars",
    "jupiter",
    "saturn",
    "uranus",
    "neptune",
    "pluto",
)

SCHEMA = """
CREATE TABLE positions (
    date TEXT NOT NULL,
    body TEXT NOT NULL,
    longitude REAL NOT NULL,
    sign TEXT NOT NULL,
    retrograde INTEGER NOT NULL,
    PRIMARY KEY (date, body)
);
CREATE TABLE moon_phases (
    date TEXT PRIMARY KEY,
    phase TEXT NOT NULL,
    angle REAL NOT NULL
);
"""


def _longitudes(coord: SkyCoord) -> np.ndarray:
    ecliptic = coord.transform_to("geocentricmeanecliptic")
    return np.asarray(ecliptic.lon.deg, dtype=float)


def _retrograde(longitudes: np.ndarray, body: str) -> np.ndarray:
    retrograde = np.zeros(len(longitudes), dtype=bool)
    if body in ("sun", "moon") or len(longitudes) < 2:
        return retrograde
    delta = (np.diff(longitudes) + 180.0) % 360.0 - 180.0
    retrograde[1:] = delta < 0
    return retrograde


def precompute(
    start: date,
    end: date,
    output: Path | str = DEFAULT_SKY_DB,
    *,
    force: bool = False,
) -> Path:
    """Precompute positions for every date from start through end inclusive."""
    if start > end:
        raise ValueError("start must be on or before end")
    output_path = Path(output).expanduser()
    if output_path.exists() and not force:
        raise FileExistsError(f"{output_path} already exists; pass force=True")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = output_path.with_suffix(output_path.suffix + ".tmp")
    if temp_path.exists():
        temp_path.unlink()

    days = (end - start).days + 1
    dates = [start + timedelta(days=offset) for offset in range(days)]
    times = Time(
        [datetime(d.year, d.month, d.day, 12, 0, 0) for d in dates],
        scale="utc",
    )
    solar_system_ephemeris.set("jpl")

    sun = _longitudes(get_sun(times))
    moon = _longitudes(get_body("moon", times))

    with sqlite3.connect(temp_path) as conn:
        conn.executescript(SCHEMA)
        for body in BODIES:
            if body == "sun":
                longitudes = sun
            elif body == "moon":
                longitudes = moon
            else:
                longitudes = _longitudes(get_body(body, times))
            retrograde = _retrograde(longitudes, body)
            conn.executemany(
                "INSERT INTO positions "
                "(date, body, longitude, sign, retrograde) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (
                        d.isoformat(),
                        body,
                        float(longitude),
                        zodiac_sign_for_degree(float(longitude)).full_name,
                        int(is_retrograde),
                    )
                    for d, longitude, is_retrograde in zip(
                        dates, longitudes, retrograde
                    )
                ],
            )

        angles = (moon - sun) % 360.0
        conn.executemany(
            "INSERT INTO moon_phases (date, phase, angle) VALUES (?, ?, ?)",
            [
                (
                    d.isoformat(),
                    PHASE_IDS[int((angle + 22.5) // 45) % 8],
                    float(angle),
                )
                for d, angle in zip(dates, angles)
            ],
        )

    temp_path.replace(output_path)
    return output_path
