#!/usr/bin/env python3
"""Fetch Rider-Waite-Smith card art and generate optimized WebP derivatives.

Source: the public-domain (PD-old-70) Rider-Waite-Smith scans bundled in
https://github.com/mixvlad/TarotCards (originally from Wikimedia Commons,
"Rider-Waite-Smith tarot deck (Geldard)" category).

Requires Pillow:
    uv run --with pillow python scripts/fetch_tarot_art.py
"""

from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path

from orbpondering.cards import DECK, MAJOR_ARCANA, MINOR_ARCANA

ROOT = Path(__file__).resolve().parents[1]
SOURCE_CACHE = ROOT / "downloads" / "tarot" / "rider-waite" / "720px"
OUTPUT_DIR = (
    ROOT / "web" / "orbpondering_web" / "frontend" / "static" / "img" / "tarot" / "rider-waite"
)
PINNED_REF = "1017b5b692d0466567d530cf627d2bafc848ca62"
RAW_BASE = "https://raw.githubusercontent.com/mixvlad/TarotCards/{ref}/tarot/rider-waite/720px"

MAJOR_FILES = (
    "00_Fool.jpg",
    "01_Magician.jpg",
    "02_High_Priestess.jpg",
    "03_Empress.jpg",
    "04_Emperor.jpg",
    "05_Hierophant.jpg",
    "06_Lovers.jpg",
    "07_Chariot.jpg",
    "08_Strength.jpg",
    "09_Hermit.jpg",
    "10_Wheel_of_Fortune.jpg",
    "11_Justice.jpg",
    "12_Hanged_Man.jpg",
    "13_Death.jpg",
    "14_Temperance.jpg",
    "15_Devil.jpg",
    "16_Tower.jpg",
    "17_Star.jpg",
    "18_Moon.jpg",
    "19_Sun.jpg",
    "20_Judgement.jpg",
    "21_World.jpg",
)
SUIT_PREFIXES = {
    "wands": "Wands",
    "cups": "Cups",
    "swords": "Swords",
    "pentacles": "Pents",
}


def build_mapping() -> dict[str, str]:
    """Map mixvlad source filename to canonical card slug."""
    mapping: dict[str, str] = {}
    for source_file, card in zip(MAJOR_FILES, MAJOR_ARCANA, strict=True):
        mapping[source_file] = card.slug
    for card in MINOR_ARCANA:
        assert card.suit is not None and card.number is not None
        prefix = SUIT_PREFIXES[card.suit.full_name]
        mapping[f"{prefix}{card.number:02d}.jpg"] = card.slug
    slugs = list(mapping.values())
    assert len(slugs) == len(set(slugs)) == len(DECK), "card art mapping is incomplete"
    return mapping


def download(filename: str, ref: str, force: bool = False) -> Path:
    """Download a source image into the gitignored cache directory."""
    destination = SOURCE_CACHE / filename
    if destination.exists() and not force:
        return destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    url = f"{RAW_BASE.format(ref=ref)}/{filename}"
    request = urllib.request.Request(url, headers={"User-Agent": "orbpondering-assets"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            destination.write_bytes(response.read())
    except Exception as exc:  # pragma: no cover - network failure path
        raise SystemExit(f"Failed to download {url}: {exc}") from exc
    return destination


def convert(source: Path, destination: Path, width: int, quality: int) -> None:
    """Resize to ``width`` and write a WebP derivative."""
    from PIL import Image

    with Image.open(source) as image:
        rgb = image.convert("RGB")
        height = round(rgb.height * width / rgb.width)
        resized = rgb.resize((width, height), Image.Resampling.LANCZOS)
        destination.parent.mkdir(parents=True, exist_ok=True)
        resized.save(destination, "WEBP", quality=quality, method=6)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", default=PINNED_REF, help="mixvlad/TarotCards git ref")
    parser.add_argument("--width", type=int, default=480, help="Output width in pixels")
    parser.add_argument("--quality", type=int, default=72, help="WebP quality (1-100)")
    parser.add_argument(
        "--force", action="store_true", help="Re-download cached source JPGs"
    )
    args = parser.parse_args()

    mapping = build_mapping()
    total_bytes = 0
    for filename, slug in sorted(mapping.items(), key=lambda item: item[1]):
        source = download(filename, args.ref, force=args.force)
        destination = OUTPUT_DIR / f"{slug}.webp"
        convert(source, destination, args.width, args.quality)
        total_bytes += destination.stat().st_size

    count = len(mapping)
    print(
        f"Wrote {count} card images ({total_bytes / 1024 / 1024:.2f} MB) to "
        f"{OUTPUT_DIR.relative_to(ROOT)}"
    )


if __name__ == "__main__":
    sys.exit(main())
