"""House cusp calculations.

Whole-sign and equal-house cusps are standard definitions. Porphyry divides
each ecliptic quadrant into three equal parts. Placidus is not implemented;
selecting it raises NotImplementedError rather than silently returning a
different system.
"""

from __future__ import annotations

from datetime import date

from orbpondering.astronomy import ascendant, midheaven
from orbpondering.constants import HouseSystem
from orbpondering.utils import _normalize


def whole_sign_cusps(asc_deg: float) -> list[float]:
    """Calculate whole sign house cusps from the ascendant's sign."""
    sign_index = int(asc_deg // 30)
    first_cusp = sign_index * 30.0
    return [_normalize(first_cusp + i * 30.0) for i in range(12)]


def equal_cusps(asc_deg: float) -> list[float]:
    """Calculate equal house cusps at 30-degree intervals from the ascendant."""
    return [_normalize(asc_deg + i * 30.0) for i in range(12)]


def porphyry_cusps(asc_deg: float, mc_deg: float) -> list[float]:
    """Calculate Porphyry house cusps.

    Each ecliptic quadrant between the angles is divided into three equal
    parts. This is the standard Porphyry construction.
    """
    ic_deg = (mc_deg + 180.0) % 360.0
    desc_deg = (asc_deg + 180.0) % 360.0

    def _quadrant(start: float, end: float) -> list[float]:
        diff = (end - start) % 360.0
        return [
            _normalize(start),
            _normalize(start + diff / 3.0),
            _normalize(start + 2.0 * diff / 3.0),
        ]

    q1 = _quadrant(asc_deg, ic_deg)
    q2 = _quadrant(ic_deg, desc_deg)
    q3 = _quadrant(desc_deg, mc_deg)
    q4 = _quadrant(mc_deg, asc_deg)

    return q1 + q2 + q3 + q4


def _placidus_cusps(asc_deg: float, mc_deg: float) -> list[float]:
    """Placidus house cusps are not implemented."""
    raise NotImplementedError(
        "Placidus house cusps are not implemented; use whole_sign, equal, or "
        "porphyry."
    )


def house_cusps(
    d: date, lat: float, lon: float, house_system: HouseSystem | str
) -> list[float]:
    """Calculate house cusps for a given date, location, and house system."""
    asc = ascendant(d, lat, lon)
    mc = midheaven(d, lat, lon)

    if isinstance(house_system, HouseSystem):
        house_system = house_system.value

    handlers = {
        HouseSystem.WHOLE_SIGN.value: lambda a, m: whole_sign_cusps(a),
        HouseSystem.EQUAL.value: lambda a, m: equal_cusps(a),
        HouseSystem.PORPHYRY.value: porphyry_cusps,
        HouseSystem.PLACIDUS.value: _placidus_cusps,
    }

    return handlers[str(house_system)](asc, mc)
