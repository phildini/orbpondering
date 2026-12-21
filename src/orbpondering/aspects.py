"""Aspect detection and analysis for orbpondering."""

from __future__ import annotations

from collections.abc import Mapping

from orbpondering.constants import AspectType
from orbpondering.models import Aspect, Chart, NatalChart


def _angular_separation(lon1: float, lon2: float) -> float:
    """Calculate the shortest angular distance between two longitudes."""
    diff = abs(lon1 - lon2) % 360
    return min(diff, 360 - diff)


def _longitude_map(positions: Mapping[str, object]) -> dict[str, float]:
    """Normalize a position mapping to plain longitudes."""
    result: dict[str, float] = {}
    for body, value in positions.items():
        if isinstance(value, (int, float)):
            result[body] = float(value)
        else:
            result[body] = float(getattr(value, "longitude"))
    return result


def find_aspects(natal: NatalChart, transit: Chart) -> tuple[Aspect, ...]:
    """Detect classical aspects between all natal and transit planets."""
    aspects = []
    natal_positions = _longitude_map(natal.planetary_positions)
    transit_positions = _longitude_map(transit.planetary_positions)
    for natal_body, natal_lon in natal_positions.items():
        for transit_body, transit_lon in transit_positions.items():
            sep = _angular_separation(natal_lon, transit_lon)
            aspect_type, orb = _classify_aspect(sep)
            if aspect_type:
                aspects.append(
                    Aspect(
                        natal_body=natal_body,
                        transit_body=transit_body,
                        separation=sep,
                        aspect_type=aspect_type,
                        orb=orb,
                    )
                )
    # Sort by orb (tightest first)
    return tuple(sorted(aspects, key=lambda a: a.orb))


def _classify_aspect(
    separation: float,
) -> tuple[AspectType, float] | tuple[None, float]:
    """Classify an angular separation into an aspect."""
    for aspect_type in AspectType:
        ideal, max_orb = aspect_type.value
        orb = abs(separation - ideal)
        if orb <= max_orb:
            return aspect_type, orb
    return None, 0.0
