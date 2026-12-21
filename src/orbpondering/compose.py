"""Deterministic composition of a reading from the content graph.

No network calls, no model calls, no hidden state. The reading's seed selects
among human-authored variants, so the same chart always produces the same text.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass
from datetime import date
from string import Template
from typing import TYPE_CHECKING

from orbpondering.education.content import ELEMENT_MEANINGS

if TYPE_CHECKING:
    from orbpondering.content.schema import ContentPack
    from orbpondering.models import Chart, TarotReading

PHASE_IDS = (
    "new_moon",
    "waxing_crescent",
    "first_quarter",
    "waxing_gibbous",
    "full_moon",
    "waning_gibbous",
    "last_quarter",
    "waning_crescent",
)


@dataclass(frozen=True)
class ComposedSection:
    """One titled section of a composed reading."""

    title: str
    body: str


@dataclass(frozen=True)
class ComposedReading:
    """A composed reading made from computed sky data and authored content."""

    date: date
    spread_name: str
    seed: int
    sections: tuple[ComposedSection, ...]
    missing_content: tuple[str, ...] = ()

    @property
    def text(self) -> str:
        """Render the reading as plain text."""
        return "\n\n".join(
            f"{section.title}\n{section.body}" for section in self.sections
        )


def card_slug(name: str) -> str:
    """Convert a card name to its content id."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def moon_phase_id(chart: Chart | None) -> str:
    """Return the nearest of the eight moon phases for a chart."""
    if chart is None:
        return "new_moon"
    sun = chart.planetary_positions["sun"].longitude
    moon = chart.planetary_positions["moon"].longitude
    angle = (moon - sun) % 360
    index = int((angle + 22.5) // 45) % 8
    return PHASE_IDS[index]


def _pick(rng: random.Random, values: tuple[str, ...], fallback: str = "") -> str:
    return rng.choice(values) if values else fallback


def _render(
    pack: ContentPack,
    key: str,
    rng: random.Random,
    mapping: dict[str, str],
    fallback: str,
) -> str:
    template = _pick(rng, pack.templates.get(key, ()), fallback)
    return Template(template).safe_substitute(mapping).strip()


def _element_text(element: str) -> str:
    return ELEMENT_MEANINGS.get(element, "")


def _location_text(reading: TarotReading, location: str | None) -> str:
    if location:
        return location
    if reading.chart is not None:
        return (
            f"{reading.chart.latitude:.2f}, {reading.chart.longitude:.2f}"
        )
    return "your location"


def compose_reading(
    reading: TarotReading,
    pack: ContentPack,
    *,
    location: str | None = None,
) -> ComposedReading:
    """Compose a deterministic reading from a draw and a content pack."""
    rng = random.Random(reading.seed)
    missing: list[str] = []
    sections: list[ComposedSection] = []

    chart = reading.chart
    element = chart.dominant_element if chart is not None else "the sky"
    element_text = _element_text(element)
    phase_id = moon_phase_id(chart)
    phase = pack.moon_phases.get(phase_id)
    phase_name = phase.name if phase is not None else phase_id.replace("_", " ")
    phase_text = phase.body if phase is not None else ""
    location_text = _location_text(reading, location)

    opening_mapping = {
        "date": reading.date.isoformat(),
        "location": location_text,
        "element": element,
        "element_text": element_text,
        "moon_phase": phase_name,
        "moon_phase_text": phase_text,
        "spread": reading.spread.name,
        "seed": f"{reading.seed:016x}",
    }
    opening = _render(
        pack,
        "opening",
        rng,
        opening_mapping,
        f"The sky over {location_text} on {reading.date.isoformat()} is asking "
        "for your attention.",
    )
    sections.append(ComposedSection("Opening", opening))

    journal_prompt = ""
    for position in reading.positions:
        card_id = card_slug(position.card.name)
        card = pack.cards.get(card_id)
        if card is None:
            missing.append(f"card:{card_id}")
            card_name = position.card.name
            card_text = (
                f"{card_name} carries the keywords "
                f"{', '.join(position.card.keywords) or 'of the unknown'}."
            )
        else:
            card_name = card.name
            card_text = card.upright if position.card.upright else card.reversed
            if not journal_prompt:
                journal_prompt = card.prompt

        position_text = pack.spread_positions.get(
            reading.spread.name, {}
        ).get(position.position_label, "")
        house_text = ""
        if position.house_number is not None:
            house = pack.houses.get(position.house_number)
            if house is None:
                missing.append(f"house:{position.house_number}")
            else:
                house_text = (
                    f"It lands in the {house.name} house: {house.body}"
                )

        mapping = {
            "card_name": card_name,
            "card_text": card_text,
            "card_keywords": ", ".join(position.card.keywords),
            "position": position.position_label,
            "position_text": position_text,
            "house": str(position.house_number or ""),
            "house_text": house_text,
            "orientation": "upright" if position.card.upright else "reversed",
            "element": element,
        }
        body = _render(
            pack,
            "card",
            rng,
            mapping,
            f"{card_name} in {position.position_label}: {card_text} "
            f"{position_text} {house_text}".strip(),
        )
        sections.append(
            ComposedSection(f"{position.position_label}: {card_name}", body)
        )

    sky_mapping = {
        **opening_mapping,
        "element": element,
        "element_text": element_text,
        "moon_phase": phase_name,
        "moon_phase_text": phase_text,
    }
    sky_body = _render(
        pack,
        "sky",
        rng,
        sky_mapping,
        f"The chart leans {element}. {element_text}. The Moon is {phase_name}. "
        f"{phase_text}",
    )
    sections.append(ComposedSection("The Sky", sky_body))

    if reading.aspects:
        aspect = min(reading.aspects, key=lambda item: item.orb)
        aspect_key = aspect.aspect_type.name.lower()
        aspect_content = pack.aspects.get(aspect_key)
        aspect_name = (
            aspect_content.name if aspect_content is not None else aspect_key
        )
        aspect_text = aspect_content.body if aspect_content is not None else ""
        transit_text = pack.transit_themes.get(aspect.transit_body, {}).get(
            aspect.natal_body, ""
        )
        if not transit_text:
            missing.append(
                f"transit_theme:{aspect.transit_body}:{aspect.natal_body}"
            )
        aspect_mapping = {
            "transit": aspect.transit_body,
            "natal": aspect.natal_body,
            "aspect": aspect_name,
            "aspect_text": aspect_text,
            "transit_text": transit_text,
            "orb": f"{aspect.orb:.1f}",
        }
        aspect_body = _render(
            pack,
            "aspect",
            rng,
            aspect_mapping,
            f"{aspect.transit_body} meets {aspect.natal_body} in a "
            f"{aspect_name}. {aspect_text} {transit_text}".strip(),
        )
        sections.append(ComposedSection("The Aspect", aspect_body))

    if not journal_prompt:
        journal_prompt = "What do you notice in today's sky?"
    journal_body = _render(
        pack, "journal", rng, {"prompt": journal_prompt}, journal_prompt
    )
    sections.append(ComposedSection("Journal", journal_body))

    affirmation = _render(
        pack,
        "affirmation",
        rng,
        {"element": element, "moon_phase": phase_name},
        "I move with the sky, not against it.",
    )
    sections.append(ComposedSection("Affirmation", affirmation))

    return ComposedReading(
        date=reading.date,
        spread_name=reading.spread.name,
        seed=reading.seed,
        sections=tuple(sections),
        missing_content=tuple(missing),
    )
