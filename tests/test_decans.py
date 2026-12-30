"""Tests for Golden Dawn decan correspondences on the deck and content pack."""

from orbpondering.cards import DECK, MAJOR_ARCANA, MINOR_ARCANA
from orbpondering.constants import Suit, ZodiacSign
from orbpondering.content import load_pack

# Card -> (planet, sign, decan_start) from Golden Dawn Book T / Crowley 777.
EXPECTED_DECANS = {
    "Two of Wands": ("mars", ZodiacSign.ARIES, 0),
    "Three of Wands": ("sun", ZodiacSign.ARIES, 10),
    "Four of Wands": ("venus", ZodiacSign.ARIES, 20),
    "Five of Wands": ("saturn", ZodiacSign.LEO, 0),
    "Six of Wands": ("jupiter", ZodiacSign.LEO, 10),
    "Seven of Wands": ("mars", ZodiacSign.LEO, 20),
    "Eight of Wands": ("mercury", ZodiacSign.SAGITTARIUS, 0),
    "Nine of Wands": ("moon", ZodiacSign.SAGITTARIUS, 10),
    "Ten of Wands": ("saturn", ZodiacSign.SAGITTARIUS, 20),
    "Two of Cups": ("venus", ZodiacSign.CANCER, 0),
    "Three of Cups": ("mercury", ZodiacSign.CANCER, 10),
    "Four of Cups": ("moon", ZodiacSign.CANCER, 20),
    "Five of Cups": ("mars", ZodiacSign.SCORPIO, 0),
    "Six of Cups": ("sun", ZodiacSign.SCORPIO, 10),
    "Seven of Cups": ("venus", ZodiacSign.SCORPIO, 20),
    "Eight of Cups": ("saturn", ZodiacSign.PISCES, 0),
    "Nine of Cups": ("jupiter", ZodiacSign.PISCES, 10),
    "Ten of Cups": ("mars", ZodiacSign.PISCES, 20),
    "Two of Swords": ("moon", ZodiacSign.LIBRA, 0),
    "Three of Swords": ("saturn", ZodiacSign.LIBRA, 10),
    "Four of Swords": ("jupiter", ZodiacSign.LIBRA, 20),
    "Five of Swords": ("venus", ZodiacSign.AQUARIUS, 0),
    "Six of Swords": ("mercury", ZodiacSign.AQUARIUS, 10),
    "Seven of Swords": ("moon", ZodiacSign.AQUARIUS, 20),
    "Eight of Swords": ("jupiter", ZodiacSign.GEMINI, 0),
    "Nine of Swords": ("mars", ZodiacSign.GEMINI, 10),
    "Ten of Swords": ("sun", ZodiacSign.GEMINI, 20),
    "Two of Pentacles": ("jupiter", ZodiacSign.CAPRICORN, 0),
    "Three of Pentacles": ("mars", ZodiacSign.CAPRICORN, 10),
    "Four of Pentacles": ("sun", ZodiacSign.CAPRICORN, 20),
    "Five of Pentacles": ("mercury", ZodiacSign.TAURUS, 0),
    "Six of Pentacles": ("moon", ZodiacSign.TAURUS, 10),
    "Seven of Pentacles": ("saturn", ZodiacSign.TAURUS, 20),
    "Eight of Pentacles": ("sun", ZodiacSign.VIRGO, 0),
    "Nine of Pentacles": ("venus", ZodiacSign.VIRGO, 10),
    "Ten of Pentacles": ("mercury", ZodiacSign.VIRGO, 20),
}


def test_pip_cards_have_expected_decans():
    pips = {
        card.name: (card.planet, card.sign, card.decan_start)
        for card in MINOR_ARCANA
        if card.decan_range is not None
    }
    assert pips == EXPECTED_DECANS


def test_decan_cards_inherit_their_suit_element():
    by_name = {card.name: card for card in DECK}
    for name in EXPECTED_DECANS:
        card = by_name[name]
        assert card.suit is not None
        assert card.sign is not None
        assert card.sign.element == card.suit.element


def test_non_decan_cards_have_no_correspondence():
    by_name = {card.name: card for card in DECK}
    for card in MAJOR_ARCANA:
        assert card.planet is None
        assert card.sign is None
        assert card.decan_start is None
        assert card.decan_range is None
    for card in MINOR_ARCANA:
        if card.decan_range is None:
            assert card.planet is None
            assert card.sign is None
            assert card.decan_start is None
            assert card.number in (1, 11, 12, 13, 14)
    assert len(by_name) == 78


def test_content_pack_decans_match_deck():
    pack = load_pack()
    for name, (planet, sign, decan_start) in EXPECTED_DECANS.items():
        card = next(card for card in DECK if card.name == name)
        assert card.suit is not None
        content = pack.cards[card.slug]
        assert content.planet == planet
        assert content.sign == sign.name.lower()
        assert content.decan == f"{decan_start}-{decan_start + 10}"
        assert "golden_dawn_book_t" in content.sources
        assert "crowley_777" in content.sources


def test_decan_suits_cover_all_elements():
    suits_by_element = {}
    for name in EXPECTED_DECANS:
        card = next(card for card in DECK if card.name == name)
        assert card.suit is not None
        suits_by_element.setdefault(card.sign.element, set()).add(card.suit)
    assert set(suits_by_element) == {"fire", "water", "air", "earth"}
    assert all(len(suits) == 1 for suits in suits_by_element.values())
    assert Suit.WANDS in suits_by_element["fire"]


def test_education_renderer_shows_decan_and_house():
    from datetime import date

    from rich.console import Console

    from orbpondering.constants import HouseSystem
    from orbpondering.draw import tarot_draw_for_date
    from orbpondering.education.steps import _render_card_with_context

    reading = tarot_draw_for_date(
        date(2026, 6, 21),
        37.77,
        -122.42,
        HouseSystem.WHOLE_SIGN,
        "three_card",
    )
    console = Console(record=True, width=120)
    for position in reading.positions:
        _render_card_with_context(position, {}, console)
    text = console.export_text()
    decan_positions = [
        position
        for position in reading.positions
        if position.card.decan_range is not None
    ]
    assert decan_positions
    for position in decan_positions:
        card = position.card
        start, end = card.decan_range  # type: ignore[misc]
        assert (
            f"Decan: {card.planet.title()} in "
            f"{card.sign.full_name} ({start}\u2013{end}\u00b0)"
        ) in text
        if position.house_number:
            assert f"today in House {position.house_number}" in text
