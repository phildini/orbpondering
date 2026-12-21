"""Deterministic composition of a reading from sourced content.

No network calls, no model calls. The reading is assembled from computed
astronomy and content entries that declare their sources.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

from orbpondering.education.content import ELEMENT_MEANINGS

if TYPE_CHECKING:
    from orbpondering.content.schema import ContentPack
    from orbpondering.models import CardPosition, Chart, TarotReading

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
    """A composed reading made from computed sky data and sourced content."""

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


def _location_text(reading: TarotReading, location: str | None) -> str:
    if location:
        return location
    if reading.chart is not None:
        return f"{reading.chart.latitude:.2f}, {reading.chart.longitude:.2f}"
    return "your location"


def _orientation(position: CardPosition) -> str:
    return "upright" if position.card.upright else "reversed"


def _sentence(text: str) -> str:
    """Ensure a content fragment reads as a sentence."""
    cleaned = text.strip()
    if not cleaned:
        return ""
    if cleaned.endswith((".", "!", "?")):
        return cleaned
    return f"{cleaned}."


def compose_reading(
    reading: TarotReading,
    pack: ContentPack,
    *,
    location: str | None = None,
) -> ComposedReading:
    """Compose a deterministic reading from a draw and a content pack."""
    missing: list[str] = []
    sections: list[ComposedSection] = []

    chart = reading.chart
    element = chart.dominant_element if chart is not None else "the sky"
    element_text = _sentence(ELEMENT_MEANINGS.get(element, ""))
    phase_id = moon_phase_id(chart)
    phase = pack.moon_phases.get(phase_id)
    phase_name = phase.name if phase is not None else phase_id.replace("_", " ")
    location_text = _location_text(reading, location)

    opening = (
        f"Reading for {reading.date.isoformat()} at {location_text}. "
        f"Spread: {reading.spread.name}. Seed: {reading.seed:016x}."
    )
    sections.append(ComposedSection("Opening", opening))

    for position in reading.positions:
        card_id = card_slug(position.card.name)
        card = pack.cards.get(card_id)
        orientation = _orientation(position)
        if card is None:
            missing.append(f"card:{card_id}")
            card_name = position.card.name
            keywords = ", ".join(position.card.keywords) or "none"
            card_text = f"Keywords: {keywords}."
        else:
            card_name = card.name
            if position.card.upright:
                card_text = card.upright
            else:
                card_text = card.reversed or (
                    "The cited source gives no separate reversed meaning; "
                    f"the upright meaning is: {card.upright}"
                )
            if not card.sources:
                missing.append(f"card_source:{card_id}")

        position_text = pack.spread_positions.get(
            reading.spread.name, {}
        ).get(position.position_label, "")
        house_text = ""
        if position.house_number is not None and position.house_number > 0:
            house = pack.houses.get(position.house_number)
            if house is None:
                missing.append(f"house:{position.house_number}")
            else:
                house_text = (
                    f"House {house.number} ({house.name}): {house.body}"
                )

        body_parts = [
            f"{card_name} ({orientation}) in the {position.position_label} "
            "position.",
            _sentence(card_text),
            _sentence(position_text),
            _sentence(house_text),
        ]
        body = " ".join(part for part in body_parts if part)
        sections.append(
            ComposedSection(f"{position.position_label}: {card_name}", body)
        )

    sky_parts = [
        f"Dominant element: {element}.",
        element_text,
        f"Moon phase: {phase_name}.",
    ]
    if phase is not None:
        sky_parts.append(_sentence(phase.body))
        if not phase.sources:
            missing.append(f"moon_phase_source:{phase_id}")
    sections.append(
        ComposedSection("The Sky", " ".join(part for part in sky_parts if part))
    )

    if reading.aspects:
        aspect = min(reading.aspects, key=lambda item: item.orb)
        aspect_key = aspect.aspect_type.name.lower()
        aspect_content = pack.aspects.get(aspect_key)
        aspect_name = (
            aspect_content.name if aspect_content is not None else aspect_key
        )
        aspect_body = (
            aspect_content.body if aspect_content is not None else ""
        )
        if aspect_content is None:
            missing.append(f"aspect:{aspect_key}")
        elif not aspect_content.sources:
            missing.append(f"aspect_source:{aspect_key}")
        body = (
            f"{aspect.transit_body} {aspect_name} {aspect.natal_body} "
            f"(orb {aspect.orb:.1f}°). {_sentence(aspect_body)}"
        ).strip()
        sections.append(ComposedSection("The Aspect", body))

    return ComposedReading(
        date=reading.date,
        spread_name=reading.spread.name,
        seed=reading.seed,
        sections=tuple(sections),
        missing_content=tuple(missing),
    )
