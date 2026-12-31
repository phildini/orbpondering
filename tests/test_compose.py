"""Tests for the deterministic composition engine."""

from __future__ import annotations

import ast
from datetime import date, time
from pathlib import Path

from orbpondering.compose import card_slug, compose_reading
from orbpondering.constants import HouseSystem
from orbpondering.content import load_pack
from orbpondering.draw import birth_tarot_draw, tarot_draw_for_date
from orbpondering.models import BirthData


def _reading():
    return tarot_draw_for_date(
        date(2026, 6, 21),
        lat=37.77,
        lon=-122.42,
        house_system=HouseSystem.WHOLE_SIGN,
        spread_name="three_card",
    )


def test_card_slug():
    assert card_slug("The Fool") == "the_fool"
    assert card_slug("Ace of Cups") == "ace_of_cups"
    assert card_slug("Two of Wands") == "two_of_wands"


def test_compose_is_deterministic():
    pack = load_pack()
    reading = _reading()
    first = compose_reading(reading, pack)
    second = compose_reading(reading, pack)
    assert first.text == second.text
    assert first.seed == reading.seed
    assert first.sections == second.sections


def test_compose_has_expected_sections():
    pack = load_pack()
    composed = compose_reading(_reading(), pack)
    titles = [section.title for section in composed.sections]
    assert titles[0] == "Opening"
    assert "The Sky" in titles
    assert "Journal" not in titles
    assert "Affirmation" not in titles
    assert titles[-1] == "The Sky"
    assert any(title.startswith("Past:") for title in titles)
    assert any(title.startswith("Present:") for title in titles)
    assert any(title.startswith("Future:") for title in titles)


def test_compose_uses_card_content_when_available():
    pack = load_pack()
    reading = _reading()
    composed = compose_reading(reading, pack)
    for position in reading.positions:
        card_id = card_slug(position.card.name)
        if card_id in pack.cards:
            card = pack.cards[card_id]
            expected = (
                card.upright
                if position.card.upright
                else (card.reversed or card.upright)
            )
            assert expected in composed.text


def test_compose_reports_missing_content():
    pack = load_pack()
    pack.cards.pop("the_fool", None)
    reading = _reading()
    composed = compose_reading(reading, pack)
    if any(position.card.name == "The Fool" for position in reading.positions):
        assert "card:the_fool" in composed.missing_content


def test_compose_sections_record_their_sources():
    pack = load_pack()
    reading = _reading()
    composed = compose_reading(reading, pack)
    by_title = {section.title: section for section in composed.sections}
    for position in reading.positions:
        section = by_title[f"{position.position_label}: {position.card.name}"]
        assert "orbpondering_original" in section.sources
        card = pack.cards.get(card_slug(position.card.name))
        if card:
            for source_id in card.sources:
                assert source_id in section.sources
    assert "jpl_de440" in by_title["The Sky"].sources
    assert "astropy" in by_title["The Sky"].sources


def test_compose_includes_aspect_for_natal_reading():
    pack = load_pack()
    birth = BirthData(
        date=date(1990, 5, 15),
        time=time(14, 30),
        lat=41.88,
        lon=-87.63,
        tz="America/Chicago",
    )
    reading = birth_tarot_draw(
        date(2026, 6, 21),
        37.77,
        -122.42,
        birth,
        HouseSystem.WHOLE_SIGN,
        "daily",
    )
    assert reading.aspects
    composed = compose_reading(reading, pack)
    aspect_section = next(
        section for section in composed.sections if section.title == "The Aspect"
    )
    assert "jpl_de440" in aspect_section.sources
    assert "astropy" in aspect_section.sources


def test_compose_has_no_network_or_model_imports():
    source_path = Path(__file__).parents[1] / "src" / "orbpondering" / "compose.py"
    tree = ast.parse(source_path.read_text(encoding="utf-8"))
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module.split(".")[0])
    forbidden = {
        "aiohttp",
        "anthropic",
        "httpx",
        "openai",
        "requests",
        "socket",
        "urllib",
    }
    assert imports.isdisjoint(forbidden)


def test_compose_does_not_embed_house_descriptions():
    pack = load_pack()
    reading = _reading()
    composed = compose_reading(reading, pack)
    assert "House " not in composed.text
