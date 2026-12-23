"""Shared presentation helpers for stored reading data."""

from __future__ import annotations

from typing import Any


def reading_to_card_summary(rd: dict[str, Any]) -> dict[str, Any]:
    """Extract a card summary from a reading dict for template display."""
    positions = rd.get("positions", [])
    cards = []
    for p in positions:
        card = p.get("card", {})
        cards.append(
            {
                "name": card.get("name", "?"),
                "arcana": card.get("arcana", ""),
                "element": card.get("element", ""),
                "suit": card.get("suit", ""),
                "upright": card.get("upright", True),
                "label": p.get("label", ""),
            }
        )
    return {
        "spread": rd.get("spread", {}).get("name", "Reading"),
        "seed": rd.get("seed", ""),
        "cards": cards,
    }
