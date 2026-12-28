"""Resolve card artwork URLs for templates and API payloads."""

from __future__ import annotations

from django.conf import settings
from django.templatetags.static import static
from orbpondering.art import card_art_path
from orbpondering.cards import Card


def card_image_url(card: Card, request=None) -> str:
    """Return the public URL for a card's bundled artwork."""
    path = card_art_path(card)
    base_url = getattr(settings, "TAROT_IMAGE_BASE_URL", "").strip()
    if base_url:
        return f"{base_url.rstrip('/')}/{path}"
    url = static(path)
    if not url.startswith(("http://", "https://", "/")):
        url = f"/{url}"
    if request is not None:
        return request.build_absolute_uri(url)
    return url
