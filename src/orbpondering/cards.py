"""All 78 tarot cards with suit, rank, keywords, and arcana type."""

from __future__ import annotations

import re
from dataclasses import dataclass

from orbpondering.constants import Arcana, Suit, ZodiacSign


def card_slug(name: str) -> str:
    """Convert a card name to its content and art identifier."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


@dataclass(frozen=True)
class Card:
    name: str
    arcana: Arcana
    suit: Suit | None = None
    number: int | None = None
    keywords: tuple[str, ...] = ()
    upright: bool = True
    planet: str | None = None
    sign: ZodiacSign | None = None
    decan_start: int | None = None

    @property
    def slug(self) -> str:
        """Stable identifier used by content packs and card art."""
        return card_slug(self.name)

    @property
    def decan_range(self) -> tuple[int, int] | None:
        """Degrees within the decan's sign, or None if the card has no decan."""
        if self.decan_start is None:
            return None
        return (self.decan_start, self.decan_start + 10)


MAJOR_ARCANA: tuple[Card, ...] = tuple(
    Card(name=name, arcana=Arcana.MAJOR, keywords=keywords)
    for name, keywords in [
        ("The Fool", ("beginnings", "innocence", "spontaneity")),
        ("The Magician", ("power", "action", "concentration")),
        ("The High Priestess", ("intuition", "unconscious", "mystery")),
        ("The Empress", ("fertility", "nurture", "abundance")),
        ("The Emperor", ("authority", "structure", "control")),
        ("The Hierophant", ("tradition", "conformity", "morality")),
        ("The Lovers", ("love", "harmony", "relationships")),
        ("The Chariot", ("control", "willpower", "success")),
        ("Strength", ("strength", "courage", "persuasion")),
        ("The Hermit", ("introspection", "guidance", "solitude")),
        ("Wheel of Fortune", ("cycles", "change", "fate")),
        ("Justice", ("justice", "fairness", "truth")),
        ("The Hanged Man", ("pause", "surrender", "new_perspective")),
        ("Death", ("endings", "change", "transformation")),
        ("Temperance", ("balance", "moderation", "patience")),
        ("The Devil", ("shadow", "attachment", "restriction")),
        ("The Tower", ("sudden_change", "upheaval", "chaos")),
        ("The Star", ("hope", "faith", "purpose")),
        ("The Moon", ("illusion", "fear", "anxiety")),
        ("The Sun", ("positivity", "fun", "warmth")),
        ("Judgement", ("judgement", "rebirth", "inner_calling")),
        ("The World", ("completion", "integration", "accomplishment")),
    ]
)

_MINOR_RANKS: list[tuple[str, int, tuple[str, ...]]] = [
    ("Ace", 1, ("beginning", "potential", "opportunity")),
    ("Two", 2, ("balance", "choice", "conflict")),
    ("Three", 3, ("growth", "creativity", "expression")),
    ("Four", 4, ("stability", "foundation", "structure")),
    ("Five", 5, ("change", "challenge", "conflict")),
    ("Six", 6, ("harmony", "cooperation", "communication")),
    ("Seven", 7, ("mystery", "assessment", "patience")),
    ("Eight", 8, ("movement", "focus", "mastery")),
    ("Nine", 9, ("culmination", "fulfillment", "achievement")),
    ("Ten", 10, ("completion", "cycle", "endings")),
    ("Page", 11, ("curiosity", "exploration", "message")),
    ("Knight", 12, ("action", "movement", "passion")),
    ("Queen", 13, ("nurturing", "intuition", "wisdom")),
    ("King", 14, ("authority", "structure", "mastery")),
]

_DECAN_CORRESPONDENCES: dict[tuple[Suit, int], tuple[str, ZodiacSign, int]] = {
    # Wands (fire)
    (Suit.WANDS, 2): ("mars", ZodiacSign.ARIES, 0),
    (Suit.WANDS, 3): ("sun", ZodiacSign.ARIES, 10),
    (Suit.WANDS, 4): ("venus", ZodiacSign.ARIES, 20),
    (Suit.WANDS, 5): ("saturn", ZodiacSign.LEO, 0),
    (Suit.WANDS, 6): ("jupiter", ZodiacSign.LEO, 10),
    (Suit.WANDS, 7): ("mars", ZodiacSign.LEO, 20),
    (Suit.WANDS, 8): ("mercury", ZodiacSign.SAGITTARIUS, 0),
    (Suit.WANDS, 9): ("moon", ZodiacSign.SAGITTARIUS, 10),
    (Suit.WANDS, 10): ("saturn", ZodiacSign.SAGITTARIUS, 20),
    # Cups (water)
    (Suit.CUPS, 2): ("venus", ZodiacSign.CANCER, 0),
    (Suit.CUPS, 3): ("mercury", ZodiacSign.CANCER, 10),
    (Suit.CUPS, 4): ("moon", ZodiacSign.CANCER, 20),
    (Suit.CUPS, 5): ("mars", ZodiacSign.SCORPIO, 0),
    (Suit.CUPS, 6): ("sun", ZodiacSign.SCORPIO, 10),
    (Suit.CUPS, 7): ("venus", ZodiacSign.SCORPIO, 20),
    (Suit.CUPS, 8): ("saturn", ZodiacSign.PISCES, 0),
    (Suit.CUPS, 9): ("jupiter", ZodiacSign.PISCES, 10),
    (Suit.CUPS, 10): ("mars", ZodiacSign.PISCES, 20),
    # Swords (air)
    (Suit.SWORDS, 2): ("moon", ZodiacSign.LIBRA, 0),
    (Suit.SWORDS, 3): ("saturn", ZodiacSign.LIBRA, 10),
    (Suit.SWORDS, 4): ("jupiter", ZodiacSign.LIBRA, 20),
    (Suit.SWORDS, 5): ("venus", ZodiacSign.AQUARIUS, 0),
    (Suit.SWORDS, 6): ("mercury", ZodiacSign.AQUARIUS, 10),
    (Suit.SWORDS, 7): ("moon", ZodiacSign.AQUARIUS, 20),
    (Suit.SWORDS, 8): ("jupiter", ZodiacSign.GEMINI, 0),
    (Suit.SWORDS, 9): ("mars", ZodiacSign.GEMINI, 10),
    (Suit.SWORDS, 10): ("sun", ZodiacSign.GEMINI, 20),
    # Pentacles (earth)
    (Suit.PENTACLES, 2): ("jupiter", ZodiacSign.CAPRICORN, 0),
    (Suit.PENTACLES, 3): ("mars", ZodiacSign.CAPRICORN, 10),
    (Suit.PENTACLES, 4): ("sun", ZodiacSign.CAPRICORN, 20),
    (Suit.PENTACLES, 5): ("mercury", ZodiacSign.TAURUS, 0),
    (Suit.PENTACLES, 6): ("moon", ZodiacSign.TAURUS, 10),
    (Suit.PENTACLES, 7): ("saturn", ZodiacSign.TAURUS, 20),
    (Suit.PENTACLES, 8): ("sun", ZodiacSign.VIRGO, 0),
    (Suit.PENTACLES, 9): ("venus", ZodiacSign.VIRGO, 10),
    (Suit.PENTACLES, 10): ("mercury", ZodiacSign.VIRGO, 20),
}

MINOR_ARCANA: tuple[Card, ...] = tuple(
    Card(
        name=f"{rank} of {suit.full_name.title()}",
        arcana=Arcana.MINOR,
        suit=suit,
        number=num,
        keywords=key,
        planet=decan[0] if decan else None,
        sign=decan[1] if decan else None,
        decan_start=decan[2] if decan else None,
    )
    for suit in Suit
    for rank, num, key in _MINOR_RANKS
    for decan in (_DECAN_CORRESPONDENCES.get((suit, num)),)
)

DECK: tuple[Card, ...] = MAJOR_ARCANA + MINOR_ARCANA
