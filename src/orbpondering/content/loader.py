"""Load the YAML content graph from disk."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from orbpondering.content.schema import (
    AspectContent,
    CardContent,
    ContentPack,
    HouseContent,
    MoonPhaseContent,
    PlanetContent,
    SignContent,
    Source,
)

DEFAULT_DATA_DIR = Path(__file__).resolve().parent / "data"


def _read_yaml(path: Path) -> dict[str, Any]:
    """Read a YAML mapping, returning an empty mapping when the file is absent."""
    if not path.exists():
        return {}
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError(f"{path} must contain a YAML mapping")
    return raw


def _tuple(value: Any) -> tuple[str, ...]:
    """Normalize a scalar or list into a tuple of strings."""
    if value is None:
        return ()
    if isinstance(value, str):
        return (value,)
    return tuple(str(item) for item in value)


def _load_cards(data_dir: Path) -> dict[str, CardContent]:
    raw = _read_yaml(data_dir / "cards.yaml")
    cards: dict[str, CardContent] = {}
    for item in raw.get("cards", []):
        card_id = str(item["id"])
        cards[card_id] = CardContent(
            id=card_id,
            name=str(item.get("name", card_id)),
            arcana=str(item.get("arcana", "major")),
            suit=str(item["suit"]) if item.get("suit") else None,
            number=int(item.get("number", 0)),
            keywords=_tuple(item.get("keywords")),
            element=item.get("element"),
            planet=item.get("planet"),
            sign=item.get("sign"),
            decan=item.get("decan"),
            upright=str(item.get("upright", "")),
            reversed=str(item.get("reversed", "")),
            shadow=str(item.get("shadow", "")),
            prompt=str(item.get("prompt", "")),
            yes_no=str(item.get("yes_no", "")),
            timing=str(item.get("timing", "")),
            sources=_tuple(item.get("sources")),
        )
    return cards


def _load_planets(data_dir: Path) -> dict[str, PlanetContent]:
    raw = _read_yaml(data_dir / "planets.yaml")
    planets: dict[str, PlanetContent] = {}
    for item in raw.get("planets", []):
        planet_id = str(item["id"])
        planets[planet_id] = PlanetContent(
            id=planet_id,
            name=str(item.get("name", planet_id)),
            symbol=str(item.get("symbol", "")),
            themes=_tuple(item.get("themes")),
            retrograde=str(item.get("retrograde", "")),
            body=str(item.get("body", "")),
            sources=_tuple(item.get("sources")),
        )
    return planets


def _load_signs(data_dir: Path) -> dict[str, SignContent]:
    raw = _read_yaml(data_dir / "signs.yaml")
    signs: dict[str, SignContent] = {}
    for item in raw.get("signs", []):
        sign_id = str(item["id"])
        signs[sign_id] = SignContent(
            id=sign_id,
            name=str(item.get("name", sign_id)),
            symbol=str(item.get("symbol", "")),
            element=str(item.get("element", "")),
            modality=str(item.get("modality", "")),
            ruler=str(item.get("ruler", "")),
            keywords=_tuple(item.get("keywords")),
            body=str(item.get("body", "")),
            sources=_tuple(item.get("sources")),
        )
    return signs


def _load_houses(data_dir: Path) -> dict[int, HouseContent]:
    raw = _read_yaml(data_dir / "houses.yaml")
    default_source = str(raw.get("source", ""))
    houses: dict[int, HouseContent] = {}
    for item in raw.get("houses", []):
        number = int(item["number"])
        sources = _tuple(item.get("sources")) or (
            (default_source,) if default_source else ()
        )
        houses[number] = HouseContent(
            number=number,
            name=str(item.get("name", f"House {number}")),
            natural_sign=str(item.get("natural_sign", "")),
            themes=_tuple(item.get("themes")),
            body=str(item.get("body", "")),
            sources=sources,
        )
    return houses


def _load_aspects(data_dir: Path) -> dict[str, AspectContent]:
    raw = _read_yaml(data_dir / "aspects.yaml")
    aspects: dict[str, AspectContent] = {}
    for item in raw.get("aspects", []):
        aspect_id = str(item["id"])
        aspects[aspect_id] = AspectContent(
            id=aspect_id,
            name=str(item.get("name", aspect_id)),
            angle=float(item.get("angle", 0)),
            orb=float(item.get("orb", 0)),
            nature=str(item.get("nature", "")),
            keywords=_tuple(item.get("keywords")),
            body=str(item.get("body", "")),
            sources=_tuple(item.get("sources")),
        )
    return aspects


def _load_moon_phases(data_dir: Path) -> dict[str, MoonPhaseContent]:
    raw = _read_yaml(data_dir / "moon_phases.yaml")
    phases: dict[str, MoonPhaseContent] = {}
    for item in raw.get("phases", []):
        phase_id = str(item["id"])
        phases[phase_id] = MoonPhaseContent(
            id=phase_id,
            name=str(item.get("name", phase_id)),
            angle=float(item.get("angle", 0)),
            keywords=_tuple(item.get("keywords")),
            body=str(item.get("body", "")),
            sources=_tuple(item.get("sources")),
        )
    return phases


def _load_sources(data_dir: Path) -> dict[str, Source]:
    raw = _read_yaml(data_dir / "sources.yaml")
    sources: dict[str, Source] = {}
    for item in raw.get("sources", []):
        source_id = str(item["id"])
        sources[source_id] = Source(
            id=source_id,
            name=str(item.get("name", source_id)),
            url=str(item.get("url", "")),
            license=str(item.get("license", "")),
            used_for=str(item.get("used_for", "")),
        )
    return sources


def _load_nested(data_dir: Path, filename: str) -> dict[str, dict[str, str]]:
    raw = _read_yaml(data_dir / filename)
    entries = raw.get("entries", {})
    if not isinstance(entries, dict):
        raise ValueError(f"{filename} entries must be a mapping")
    return {
        str(outer): {str(inner): str(text) for inner, text in inner_map.items()}
        for outer, inner_map in entries.items()
    }


def _load_planet_in_house(data_dir: Path) -> dict[str, dict[int, str]]:
    nested = _load_nested(data_dir, "planet_in_house.yaml")
    return {
        planet: {int(house): text for house, text in houses.items()}
        for planet, houses in nested.items()
    }


def _load_spread_positions(data_dir: Path) -> dict[str, dict[str, str]]:
    raw = _read_yaml(data_dir / "spread_positions.yaml")
    spreads = raw.get("spreads", {})
    if not isinstance(spreads, dict):
        raise ValueError("spread_positions.yaml spreads must be a mapping")
    return {
        str(spread): {str(position): str(text) for position, text in positions.items()}
        for spread, positions in spreads.items()
    }


def _load_spread_source(data_dir: Path) -> str:
    raw = _read_yaml(data_dir / "spread_positions.yaml")
    return str(raw.get("source", ""))


def _load_templates(data_dir: Path) -> dict[str, tuple[str, ...]]:
    raw = _read_yaml(data_dir / "templates.yaml")
    templates = raw.get("templates", {})
    if not isinstance(templates, dict):
        raise ValueError("templates.yaml templates must be a mapping")
    return {str(key): _tuple(value) for key, value in templates.items()}


def load_pack(path: Path | str | None = None) -> ContentPack:
    """Load a content pack from a directory.

    The directory must contain a ``manifest.yaml`` and any of the content files
    it declares. Missing files load as empty mappings so partial packs can be
    previewed while content is being authored.
    """
    data_dir = Path(path) if path is not None else DEFAULT_DATA_DIR
    manifest = _read_yaml(data_dir / "manifest.yaml")

    return ContentPack(
        name=str(manifest.get("name", data_dir.name)),
        description=str(manifest.get("description", "")),
        cards=_load_cards(data_dir),
        planets=_load_planets(data_dir),
        signs=_load_signs(data_dir),
        houses=_load_houses(data_dir),
        aspects=_load_aspects(data_dir),
        moon_phases=_load_moon_phases(data_dir),
        planet_in_sign=_load_nested(data_dir, "planet_in_sign.yaml"),
        planet_in_house=_load_planet_in_house(data_dir),
        transit_themes=_load_nested(data_dir, "transit_themes.yaml"),
        spread_positions=_load_spread_positions(data_dir),
        templates=_load_templates(data_dir),
        sources=_load_sources(data_dir),
        spread_positions_source=_load_spread_source(data_dir),
        manifest=manifest,
    )
