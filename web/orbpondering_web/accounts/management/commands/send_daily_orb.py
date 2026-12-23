"""Send the Daily Orb email to active, opted-in subscribers."""

from datetime import date

from django.core.management.base import BaseCommand

from orbpondering_web.accounts.daily_orb import send_daily_orb


class Command(BaseCommand):
    help = "Send the Daily Orb email to active, opted-in subscribers."

    def add_arguments(self, parser):
        parser.add_argument(
            "--date",
            type=date.fromisoformat,
            default=None,
            help="Date to send (default: today).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Count recipients without sending.",
        )

    def handle(self, *args, **options):
        day = options["date"] or date.today()
        if options["dry_run"]:
            count = send_daily_orb(day, dry_run=True)
            self.stdout.write(f"Would send {count} Daily Orb emails for {day}.")
            return
        sent = send_daily_orb(day)
        self.stdout.write(
            self.style.SUCCESS(f"Sent {sent} Daily Orb emails for {day}.")
        )
