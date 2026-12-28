"""Card art paths shared by web templates, API responses, and asset scripts."""

from __future__ import annotations

from orbpondering.cards import Card, card_slug

DEFAULT_DECK = "rider-waite"
CARD_ART_DIR = "img/tarot"
CARD_ART_EXTENSION = "webp"


def card_art_path(card: Card, deck: str = DEFAULT_DECK) -> str:
    """Return the static-relative path for a card's artwork."""
    return f"{CARD_ART_DIR}/{deck}/{card_slug(card.name)}.{CARD_ART_EXTENSION}"


def card_art_url_path(card: Card, deck: str = DEFAULT_DECK) -> str:
    """Return the URL path (leading slash) for a card's artwork."""
    return f"/{card_art_path(card, deck=deck)}"
