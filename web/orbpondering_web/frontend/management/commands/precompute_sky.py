"""Precompute daily planetary positions into SQLite."""

from datetime import date

from django.core.management.base import BaseCommand
from orbpondering.sky import sky_db_path
from orbpondering.sky_precompute import precompute


class Command(BaseCommand):
    help = "Precompute daily planetary positions into SQLite."

    def add_arguments(self, parser):
        parser.add_argument(
            "--start",
            type=date.fromisoformat,
            default=date(2020, 1, 1),
        )
        parser.add_argument(
            "--end",
            type=date.fromisoformat,
            default=date(2035, 12, 31),
        )
        parser.add_argument(
            "--output",
            default=None,
            help="SQLite output path (default: ORBPONDERING_SKY_DB).",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Overwrite an existing database.",
        )

    def handle(self, *args, **options):
        output = precompute(
            options["start"],
            options["end"],
            options["output"] or sky_db_path(),
            force=options["force"],
        )
        self.stdout.write(self.style.SUCCESS(f"Wrote {output}"))
