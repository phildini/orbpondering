#!/usr/bin/env python3
"""Render a composed reading from a content pack.

Examples:
    uv run python scripts/render_preview.py
    uv run python scripts/render_preview.py --date 2026-06-21 --lat 37.77 --lon -122.42
    uv run python scripts/render_preview.py --check
"""

from __future__ import annotations

import json
from datetime import date as date_type
from pathlib import Path

import click

from orbpondering.compose import compose_reading
from orbpondering.constants import HouseSystem
from orbpondering.content import check_coverage, load_pack
from orbpondering.draw import tarot_draw_for_date
from orbpondering.spreads import SPREADS


@click.command()
@click.option("--date", "date_str", default=None, help="ISO date (default: today).")
@click.option("--lat", default=0.0, type=float, show_default=True)
@click.option("--lon", default=0.0, type=float, show_default=True)
@click.option(
    "--house",
    "house_name",
    default=HouseSystem.WHOLE_SIGN.value,
    type=click.Choice(
        [house.value for house in HouseSystem if house is not HouseSystem.PLACIDUS]
    ),
    show_default=True,
)
@click.option(
    "--spread",
    "spread_name",
    default="daily",
    type=click.Choice(sorted(SPREADS)),
    show_default=True,
)
@click.option(
    "--pack",
    "pack_path",
    default=None,
    type=click.Path(path_type=Path),
    help="Content pack directory (default: the bundled core pack).",
)
@click.option("--location", default=None, help="Human-readable location label.")
@click.option("--json-output", is_flag=True, help="Print JSON instead of text.")
@click.option(
    "--sources",
    "show_sources",
    is_flag=True,
    help="Print the content pack sources and licenses.",
)
@click.option("--check", "check_only", is_flag=True, help="Only run coverage checks.")
def main(
    date_str: str | None,
    lat: float,
    lon: float,
    house_name: str,
    spread_name: str,
    pack_path: Path | None,
    location: str | None,
    json_output: bool,
    show_sources: bool,
    check_only: bool,
) -> None:
    pack = load_pack(pack_path)
    if show_sources:
        for source in sorted(pack.sources.values(), key=lambda item: item.id):
            click.echo(f"{source.name} — {source.license}")
            click.echo(f"  {source.url}")
            click.echo(f"  {source.used_for}")
        return

    issues = check_coverage(pack)
    if check_only:
        if issues:
            for issue in issues:
                click.echo(f"{issue.kind} {issue.key}: {issue.message}", err=True)
            raise SystemExit(1)
        click.echo(f"Coverage OK for {pack.name} ({len(pack.cards)} cards).")
        return

    draw_date = date_type.fromisoformat(date_str) if date_str else date_type.today()
    reading = tarot_draw_for_date(
        draw_date,
        lat=lat,
        lon=lon,
        house_system=HouseSystem(house_name),
        spread_name=spread_name,
    )
    composed = compose_reading(reading, pack, location=location)

    if json_output:
        click.echo(
            json.dumps(
                {
                    "date": composed.date.isoformat(),
                    "spread": composed.spread_name,
                    "seed": f"{composed.seed:016x}",
                    "sections": [
                        {"title": section.title, "body": section.body}
                        for section in composed.sections
                    ],
                    "missing_content": list(composed.missing_content),
                },
                indent=2,
            )
        )
        return

    click.echo(composed.text)
    if composed.missing_content:
        click.echo("\nMissing content:", err=True)
        for key in composed.missing_content:
            click.echo(f"  {key}", err=True)


if __name__ == "__main__":
    main()
