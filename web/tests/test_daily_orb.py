"""Tests for the Daily Orb email delivery."""

from datetime import date

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from orbpondering_web.accounts.daily_orb import (
    build_daily_reading,
    send_daily_orb,
)
from orbpondering_web.accounts.models import ReadingHistory


def _configure(user, *, status: str, opted_in: bool) -> None:
    profile = user.orb_profile
    profile.subscription_status = status
    profile.daily_orb = opted_in
    profile.save()


@pytest.mark.django_db
class TestBuildDailyReading:
    def test_builds_and_saves(self):
        user = get_user_model().objects.create_user(
            username="orb", email="orb@example.com"
        )
        profile = user.orb_profile.default_profile
        reading, composed, summary = build_daily_reading(
            profile, date(2026, 6, 21)
        )
        assert reading.date == date(2026, 6, 21)
        assert composed.sections
        assert summary["composed"]
        history = ReadingHistory.objects.get(user=user, date=date(2026, 6, 21))
        assert history.reading_data["composed"]


@pytest.mark.django_db
class TestSendDailyOrb:
    def test_only_active_opted_in(self, mailoutbox, settings):
        settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
        User = get_user_model()
        active = User.objects.create_user(
            username="active", email="active@example.com"
        )
        _configure(active, status="active", opted_in=True)
        active_no = User.objects.create_user(
            username="active_no", email="active_no@example.com"
        )
        _configure(active_no, status="active", opted_in=False)
        free = User.objects.create_user(
            username="free", email="free@example.com"
        )
        _configure(free, status="free", opted_in=True)

        sent = send_daily_orb(date(2026, 6, 21))
        assert sent == 1
        assert len(mailoutbox) == 1
        message = mailoutbox[0]
        assert message.to == ["active@example.com"]
        assert "Daily Orb" in message.subject
        assert "Your Daily Orb" in message.body
        assert "saved to your history" in message.body
        assert "Opening" in message.body
        assert "Manage your Daily Orb" in message.body
        assert "/accounts/readings/" in message.body
        assert "/sources/#methodology" in message.body
        assert "/sources/#waite_pictorial_key" in message.body
        html = message.alternatives[0][0]
        assert "/sources/#waite_pictorial_key" in html
        assert "Sources:" in message.body

    def test_dry_run_does_not_send(self, mailoutbox, settings):
        settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
        user = get_user_model().objects.create_user(
            username="orb", email="orb@example.com"
        )
        _configure(user, status="active", opted_in=True)
        count = send_daily_orb(date(2026, 6, 21), dry_run=True)
        assert count == 1
        assert mailoutbox == []

    def test_management_command(self, mailoutbox, settings):
        settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
        user = get_user_model().objects.create_user(
            username="orb", email="orb@example.com"
        )
        _configure(user, status="active", opted_in=True)
        call_command("send_daily_orb", "--date", "2026-06-21")
        assert len(mailoutbox) == 1

    def test_management_command_dry_run(self, mailoutbox, settings):
        settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
        user = get_user_model().objects.create_user(
            username="orb", email="orb@example.com"
        )
        _configure(user, status="active", opted_in=True)
        call_command("send_daily_orb", "--date", "2026-06-21", "--dry-run")
        assert mailoutbox == []


@pytest.mark.django_db
def test_settings_daily_orb_opt_in(client):
    user = get_user_model().objects.create_user(
        username="orb", email="orb@example.com"
    )
    client.force_login(user)
    client.post("/accounts/settings/", {"lat": "0", "lon": "0", "daily_orb": "on"})
    user.orb_profile.refresh_from_db()
    assert user.orb_profile.daily_orb is True
    client.post("/accounts/settings/", {"lat": "0", "lon": "0"})
    user.orb_profile.refresh_from_db()
    assert user.orb_profile.daily_orb is False
