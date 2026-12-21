"""Dataclasses for the content graph."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class CardContent:
    """A human-authored tarot card entry."""

    id: str
    name: str
    arcana: str
    suit: str | None
    number: int
    keywords: tuple[str, ...]
    element: str | None = None
    planet: str | None = None
    sign: str | None = None
    decan: str | None = None
    upright: str = ""
    reversed: str = ""
    shadow: str = ""
    prompt: str = ""
    yes_no: str = ""
    timing: str = ""
    sources: tuple[str, ...] = ()


@dataclass(frozen=True)
class PlanetContent:
    """A human-authored planet entry."""

    id: str
    name: str
    symbol: str
    themes: tuple[str, ...]
    retrograde: str = ""
    body: str = ""
    sources: tuple[str, ...] = ()


@dataclass(frozen=True)
class SignContent:
    """A human-authored zodiac sign entry."""

    id: str
    name: str
    symbol: str
    element: str
    modality: str
    ruler: str
    keywords: tuple[str, ...]
    body: str = ""
    sources: tuple[str, ...] = ()


@dataclass(frozen=True)
class HouseContent:
    """A human-authored house entry."""

    number: int
    name: str
    natural_sign: str
    themes: tuple[str, ...]
    body: str = ""
    sources: tuple[str, ...] = ()


@dataclass(frozen=True)
class AspectContent:
    """A human-authored aspect entry."""

    id: str
    name: str
    angle: float
    orb: float
    nature: str
    keywords: tuple[str, ...]
    body: str = ""
    sources: tuple[str, ...] = ()


@dataclass(frozen=True)
class MoonPhaseContent:
    """A human-authored moon-phase entry."""

    id: str
    name: str
    angle: float
    keywords: tuple[str, ...]
    body: str = ""
    sources: tuple[str, ...] = ()


@dataclass(frozen=True)
class Source:
    """A cited source for content or calculations."""

    id: str
    name: str
    url: str
    license: str
    used_for: str


@dataclass(frozen=True)
class ContentPack:
    """A loaded content graph."""

    name: str
    description: str
    cards: dict[str, CardContent]
    planets: dict[str, PlanetContent]
    signs: dict[str, SignContent]
    houses: dict[int, HouseContent]
    aspects: dict[str, AspectContent]
    moon_phases: dict[str, MoonPhaseContent]
    planet_in_sign: dict[str, dict[str, str]]
    planet_in_house: dict[str, dict[int, str]]
    transit_themes: dict[str, dict[str, str]]
    spread_positions: dict[str, dict[str, str]]
    templates: dict[str, tuple[str, ...]]
    sources: dict[str, Source]
    spread_positions_source: str = ""
    manifest: dict[str, Any] = field(default_factory=dict)
