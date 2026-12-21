#!/usr/bin/env python3
"""Render a composed reading from a content pack.

Examples:
    uv run python scripts/render_preview.py
    uv run python scripts/render_preview.py --date 2026-06-21 --lat 37.77 --lon -122.42
    uv run python scripts/render_preview.py --check
    uv run python scripts/render_preview.py --html /tmp/reading.html
"""

from __future__ import annotations

import html
import json
from datetime import date as date_type
from pathlib import Path

import click

from orbpondering.compose import ComposedReading, compose_reading
from orbpondering.constants import HouseSystem
from orbpondering.content import check_coverage, load_pack
from orbpondering.draw import tarot_draw_for_date
from orbpondering.spreads import SPREADS


def render_html(composed: ComposedReading) -> str:
    """Render a composed reading as a standalone HTML page."""
    sections = "\n".join(
        f'<section><h2>{html.escape(section.title)}</h2>'
        f"<p>{html.escape(section.body)}</p></section>"
        for section in composed.sections
    )
    missing = ""
    if composed.missing_content:
        items = "".join(
            f"<li>{html.escape(item)}</li>" for item in composed.missing_content
        )
        missing = f"<aside><h2>Missing content</h2><ul>{items}</ul></aside>"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(composed.spread_name)} — {composed.date.isoformat()}</title>
<style>
  :root {{ color-scheme: dark; }}
  body {{ margin: 0; padding: 2rem; background: #120b1f; color: #f2e9ff;
         font: 17px/1.6 ui-monospace, SFMono-Regular, Menlo, monospace; }}
  main {{ max-width: 46rem; margin: 0 auto; }}
  h1 {{ color: #ff7ad9; font-size: 1.6rem; }}
  h2 {{ color: #7af0ff; font-size: 1.05rem; margin-bottom: .25rem; }}
  section {{ border-left: 2px solid #7af0ff33; padding-left: 1rem; margin: 1.5rem 0; }}
  p {{ margin: 0; white-space: pre-wrap; }}
  aside {{ border: 1px solid #ffb86b55; padding: 1rem; margin-top: 2rem; }}
  .meta {{ color: #b9a8d6; font-size: .85rem; }}
</style>
</head>
<body>
<main>
<h1>{html.escape(composed.spread_name)}</h1>
<p class="meta">{composed.date.isoformat()} · seed {composed.seed:016x}</p>
{sections}
{missing}
</main>
</body>
</html>
"""


@click.command()
@click.option("--date", "date_str", default=None, help="ISO date (default: today).")
@click.option("--lat", default=0.0, type=float, show_default=True)
@click.option("--lon", default=0.0, type=float, show_default=True)
@click.option(
    "--house",
    "house_name",
    default=HouseSystem.WHOLE_SIGN.value,
    type=click.Choice([house.value for house in HouseSystem]),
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
    help="Content pack directory (default: the bundled sample pack).",
)
@click.option("--location", default=None, help="Human-readable location label.")
@click.option(
    "--html",
    "html_path",
    default=None,
    type=click.Path(path_type=Path),
    help="Write an HTML preview instead of text.",
)
@click.option("--json-output", is_flag=True, help="Print JSON instead of text.")
@click.option("--check", "check_only", is_flag=True, help="Only run coverage checks.")
def main(
    date_str: str | None,
    lat: float,
    lon: float,
    house_name: str,
    spread_name: str,
    pack_path: Path | None,
    location: str | None,
    html_path: Path | None,
    json_output: bool,
    check_only: bool,
) -> None:
    pack = load_pack(pack_path)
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

    if html_path is not None:
        html_path.write_text(render_html(composed), encoding="utf-8")
        click.echo(f"Wrote {html_path}")
        return

    click.echo(composed.text)
    if composed.missing_content:
        click.echo("\nMissing content:", err=True)
        for key in composed.missing_content:
            click.echo(f"  {key}", err=True)


if __name__ == "__main__":
    main()
