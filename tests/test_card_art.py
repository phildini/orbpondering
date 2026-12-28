"""Tests for card artwork mapping and bundled assets."""

from __future__ import annotations

from pathlib import Path

from orbpondering.art import DEFAULT_DECK, card_art_path, card_art_url_path
from orbpondering.cards import DECK, card_slug
from orbpondering.content import load_pack

ART_DIR = (
    Path(__file__).parents[1]
    / "web"
    / "orbpondering_web"
    / "frontend"
    / "static"
    / "img"
    / "tarot"
    / DEFAULT_DECK
)


def test_card_slug_and_slug_property():
    assert card_slug("The Fool") == "the_fool"
    assert card_slug("Ace of Cups") == "ace_of_cups"
    assert card_slug("King of Pentacles") == "king_of_pentacles"
    assert DECK[0].slug == "the_fool"


def test_card_art_paths_use_card_slugs():
    fool = DECK[0]
    assert card_art_path(fool) == "img/tarot/rider-waite/the_fool.webp"
    assert card_art_url_path(fool) == "/img/tarot/rider-waite/the_fool.webp"
    assert card_art_path(fool, deck="other") == "img/tarot/other/the_fool.webp"


def test_every_card_has_bundled_art():
    expected = {card.slug for card in DECK}
    assert len(expected) == 78
    actual = {path.stem for path in ART_DIR.glob("*.webp")}
    assert actual == expected
    for card in DECK:
        art_file = ART_DIR / f"{card.slug}.webp"
        assert art_file.stat().st_size > 0, art_file


def test_card_slugs_match_content_pack_ids():
    pack = load_pack()
    assert {card.slug for card in DECK} <= set(pack.cards)
