"""Coverage checks for a content pack."""

from __future__ import annotations

from dataclasses import dataclass

from orbpondering.content.schema import ContentPack


@dataclass(frozen=True)
class CoverageIssue:
    """A missing or incomplete content entry."""

    kind: str
    key: str
    message: str


def _required(pack: ContentPack, kind: str) -> list[str]:
    required = pack.manifest.get("required", {})
    if not isinstance(required, dict):
        return []
    values = required.get(kind, [])
    if not isinstance(values, list):
        return []
    return [str(value) for value in values]


def _check_sources(
    pack: ContentPack,
    kind: str,
    key: str,
    sources: tuple[str, ...],
    issues: list[CoverageIssue],
) -> None:
    if not sources:
        issues.append(CoverageIssue(kind, key, "no source cited"))
        return
    for source_id in sources:
        if source_id == "ai_generated":
            issues.append(
                CoverageIssue(kind, key, "AI-generated content is not allowed")
            )
        elif source_id == "project":
            issues.append(
                CoverageIssue(
                    kind, key, "use a specific source, not 'project'"
                )
            )
        elif source_id not in pack.sources:
            issues.append(
                CoverageIssue(kind, key, f"unknown source: {source_id}")
            )


def _check_body(
    pack: ContentPack,
    kind: str,
    key: str | int,
    entries: dict,
    issues: list[CoverageIssue],
) -> None:
    entry = entries.get(key)
    if entry is None:
        issues.append(CoverageIssue(kind, str(key), f"missing {kind} entry"))
        return
    body = getattr(entry, "body", "")
    if not body:
        issues.append(CoverageIssue(kind, str(key), f"{kind} entry has no body"))
    _check_sources(
        pack,
        kind,
        str(key),
        getattr(entry, "sources", ()),
        issues,
    )


def _check_card(
    pack: ContentPack, key: str, issues: list[CoverageIssue]
) -> None:
    card = pack.cards.get(key)
    if card is None:
        issues.append(CoverageIssue("card", key, "missing card entry"))
        return
    if not card.upright:
        issues.append(CoverageIssue("card", key, "card has no upright text"))
    _check_sources(pack, "card", key, card.sources, issues)


def _check_nested(
    pack: ContentPack,
    kind: str,
    key: str,
    entries: dict,
    issues: list[CoverageIssue],
) -> None:
    if ":" not in key:
        issues.append(CoverageIssue(kind, key, "expected outer:inner key"))
        return
    outer, inner = key.split(":", 1)
    text = entries.get(outer, {}).get(inner)
    if not text:
        issues.append(CoverageIssue(kind, key, f"missing {kind} text"))


def _check_planet_in_house(
    pack: ContentPack, key: str, issues: list[CoverageIssue]
) -> None:
    if ":" not in key:
        issues.append(
            CoverageIssue("planet_in_house", key, "expected planet:house key")
        )
        return
    planet, house = key.split(":", 1)
    try:
        house_number = int(house)
    except ValueError:
        issues.append(
            CoverageIssue("planet_in_house", key, "house must be an integer")
        )
        return
    text = pack.planet_in_house.get(planet, {}).get(house_number)
    if not text:
        issues.append(
            CoverageIssue("planet_in_house", key, "missing planet-in-house text")
        )


def _check_source(
    pack: ContentPack, key: str, issues: list[CoverageIssue]
) -> None:
    source = pack.sources.get(key)
    if source is None:
        issues.append(CoverageIssue("source", key, "missing source"))
        return
    if not source.license:
        issues.append(CoverageIssue("source", key, "source has no license"))


def check_coverage(pack: ContentPack) -> list[CoverageIssue]:
    """Return every missing or incomplete entry declared by the manifest."""
    issues: list[CoverageIssue] = []

    for card_id in _required(pack, "cards"):
        _check_card(pack, card_id, issues)

    for planet_id in _required(pack, "planets"):
        _check_body(pack, "planet", planet_id, pack.planets, issues)

    for sign_id in _required(pack, "signs"):
        _check_body(pack, "sign", sign_id, pack.signs, issues)

    for house in _required(pack, "houses"):
        try:
            house_number = int(house)
        except ValueError:
            issues.append(CoverageIssue("house", house, "house must be an integer"))
            continue
        _check_body(pack, "house", house_number, pack.houses, issues)

    for aspect_id in _required(pack, "aspects"):
        _check_body(pack, "aspect", aspect_id, pack.aspects, issues)

    for phase_id in _required(pack, "moon_phases"):
        _check_body(pack, "moon_phase", phase_id, pack.moon_phases, issues)

    for key in _required(pack, "planet_in_sign"):
        _check_nested(pack, "planet_in_sign", key, pack.planet_in_sign, issues)

    for key in _required(pack, "planet_in_house"):
        _check_planet_in_house(pack, key, issues)

    for key in _required(pack, "transit_themes"):
        _check_nested(pack, "transit_theme", key, pack.transit_themes, issues)

    for key in _required(pack, "spread_positions"):
        if ":" not in key:
            issues.append(
                CoverageIssue(
                    "spread_position", key, "expected spread:position key"
                )
            )
            continue
        spread, position = key.split(":", 1)
        if not pack.spread_positions.get(spread, {}).get(position):
            issues.append(
                CoverageIssue(
                    "spread_position", key, "missing spread-position text"
                )
            )

    if not pack.spread_positions_source:
        issues.append(
            CoverageIssue("spread_positions", "*", "no source cited")
        )
    else:
        _check_sources(
            pack,
            "spread_positions",
            "*",
            (pack.spread_positions_source,),
            issues,
        )

    for key in _required(pack, "templates"):
        if not pack.templates.get(key):
            issues.append(
                CoverageIssue("template", key, "missing or empty template")
            )

    for key in _required(pack, "sources"):
        _check_source(pack, key, issues)

    return issues
