"""Tests for the journal and pattern insights."""

from datetime import date

import pytest
from django.contrib.auth import get_user_model

from orbpondering_web.accounts.models import (
    JournalEntry,
    ReadingHistory,
    SavedProfile,
)
from orbpondering_web.accounts.views import _insights_for_readings


def _reading_data(cards):
    return {
        "seed": 123,
        "spread": {"name": "Tarot of the Day"},
        "positions": [
            {
                "label": "Theme",
                "card": {
                    "name": name,
                    "arcana": "minor",
                    "upright": upright,
                    "suit": suit,
                    "element": element,
                },
            }
            for name, upright, suit, element in cards
        ],
    }


@pytest.mark.django_db
class TestJournalModel:
    def test_create_entry(self):
        user = get_user_model().objects.create_user(
            username="journal", email="journal@example.com"
        )
        reading = ReadingHistory.objects.create(
            user=user, date=date(2026, 6, 1), reading_data=_reading_data([])
        )
        entry = JournalEntry.objects.create(
            user=user, reading=reading, note="A quiet morning."
        )
        assert entry.note == "A quiet morning."
        assert str(entry) == "journal@example.com — 2026-06-01"

    def test_unique_per_reading(self):
        from django.db import IntegrityError

        user = get_user_model().objects.create_user(
            username="journal", email="journal@example.com"
        )
        reading = ReadingHistory.objects.create(
            user=user, date=date(2026, 6, 1), reading_data=_reading_data([])
        )
        JournalEntry.objects.create(user=user, reading=reading, note="One")
        with pytest.raises(IntegrityError):
            JournalEntry.objects.create(user=user, reading=reading, note="Two")


@pytest.mark.django_db
class TestJournalViews:
    def test_requires_login(self, client):
        resp = client.get("/accounts/journal/")
        assert resp.status_code == 302

    def test_lists_readings_and_patterns(self, client):
        user = get_user_model().objects.create_user(
            username="journal", email="journal@example.com"
        )
        user.orb_profile.subscription_status = "active"
        user.orb_profile.save()
        SavedProfile.objects.get(user=user, is_default=True)
        ReadingHistory.objects.create(
            user=user,
            date=date(2026, 6, 1),
            reading_data=_reading_data(
                [
                    ("The Sun", True, "wands", "fire"),
                    ("Ace of Cups", False, "cups", "water"),
                ]
            ),
        )
        client.force_login(user)
        resp = client.get("/accounts/journal/")
        assert resp.status_code == 200
        html = resp.content.decode()
        assert "Your Journal" in html
        assert "Patterns" in html
        assert "The Sun" in html
        assert "/accounts/readings/" in html
        assert "Read reading" in html
        insights = resp.context["insights"]
        assert insights["total_readings"] == 1
        assert insights["total_cards"] == 2
        assert insights["upright"] == 1
        assert insights["reversed"] == 1
        assert ("The Sun", 1) in insights["top_cards"]
        assert ("Wands", 1) in insights["suit_counts"] or (
            "wands",
            1,
        ) in insights["suit_counts"]

    def test_save_note(self, client):
        user = get_user_model().objects.create_user(
            username="journal", email="journal@example.com"
        )
        user.orb_profile.subscription_status = "active"
        user.orb_profile.save()
        reading = ReadingHistory.objects.create(
            user=user, date=date(2026, 6, 1), reading_data=_reading_data([])
        )
        client.force_login(user)
        resp = client.post(
            f"/accounts/journal/{reading.id}/", {"note": "A quiet morning."}
        )
        assert resp.status_code == 302
        assert resp["Location"].endswith(f"#reading-{reading.id}")
        entry = JournalEntry.objects.get(user=user, reading=reading)
        assert entry.note == "A quiet morning."

    def test_cannot_save_on_another_users_reading(self, client):
        owner = get_user_model().objects.create_user(
            username="owner", email="owner@example.com"
        )
        other = get_user_model().objects.create_user(
            username="other", email="other@example.com"
        )
        other.orb_profile.subscription_status = "active"
        other.orb_profile.save()
        reading = ReadingHistory.objects.create(
            user=owner, date=date(2026, 6, 1), reading_data=_reading_data([])
        )
        client.force_login(other)
        resp = client.post(
            f"/accounts/journal/{reading.id}/", {"note": "Not mine."}
        )
        assert resp.status_code == 404

    def test_free_user_sees_upgrade(self, client):
        user = get_user_model().objects.create_user(
            username="free_journal", email="free_journal@example.com"
        )
        client.force_login(user)
        resp = client.get("/accounts/journal/")
        assert resp.status_code == 200
        html = resp.content.decode()
        assert "Upgrade to Orb" in html
        assert "Patterns" not in html

    def test_free_user_cannot_save_note(self, client):
        user = get_user_model().objects.create_user(
            username="free_journal", email="free_journal@example.com"
        )
        reading = ReadingHistory.objects.create(
            user=user, date=date(2026, 6, 1), reading_data=_reading_data([])
        )
        client.force_login(user)
        resp = client.post(
            f"/accounts/journal/{reading.id}/", {"note": "Not allowed."}
        )
        assert resp.status_code == 302
        assert not JournalEntry.objects.filter(user=user).exists()


@pytest.mark.django_db
class TestInsights:
    def test_insights_are_deterministic(self):
        user = get_user_model().objects.create_user(
            username="insights", email="insights@example.com"
        )
        readings = [
            ReadingHistory(
                user=user,
                date=date(2026, 6, 1),
                reading_data=_reading_data(
                    [("The Sun", True, "wands", "fire")]
                ),
            ),
            ReadingHistory(
                user=user,
                date=date(2026, 6, 2),
                reading_data=_reading_data(
                    [("The Sun", False, "wands", "fire")]
                ),
            ),
        ]
        insights = _insights_for_readings(readings)
        assert insights["top_cards"] == [("The Sun", 2)]
        assert insights["suit_counts"] == [("wands", 2)]
        assert insights["element_counts"] == [("fire", 2)]
        assert insights["upright"] == 1
        assert insights["reversed"] == 1
