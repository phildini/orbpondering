"""Daily Orb email delivery."""

from __future__ import annotations

import logging
from datetime import date

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.urls import reverse
from orbpondering.compose import compose_reading
from orbpondering.constants import HouseSystem
from orbpondering.draw import birth_tarot_draw, tarot_draw_for_date
from orbpondering.models import BirthData

from .models import ReadingHistory, UserProfile

logger = logging.getLogger(__name__)


def _house_system(value: str) -> HouseSystem:
    try:
        system = HouseSystem(value)
    except ValueError:
        return HouseSystem.WHOLE_SIGN
    if system is HouseSystem.PLACIDUS:
        return HouseSystem.WHOLE_SIGN
    return system


def _site_base_url() -> str:
    domain = Site.objects.get_current().domain
    if domain.startswith(("http://", "https://")):
        return domain.rstrip("/")
    return f"https://{domain}"


def build_daily_reading(profile: UserProfile, day: date):
    """Draw, compose, and store the reading for a profile on a day."""
    from orbpondering_web.frontend.views import (
        _build_reading_context,
        _content_pack,
        composed_sections_context,
    )

    house = _house_system(profile.house_system)
    if profile.birth_date is not None:
        birth = BirthData(
            date=profile.birth_date,
            time=profile.birth_time,
            lat=profile.birth_lat,
            lon=profile.birth_lon,
            tz=profile.birth_tz or None,
        )
        reading = birth_tarot_draw(
            day,
            profile.lat,
            profile.lon,
            birth,
            house,
            profile.spread,
            profile.reversed_cards,
        )
    else:
        reading = tarot_draw_for_date(
            day,
            profile.lat,
            profile.lon,
            house,
            profile.spread,
            profile.reversed_cards,
        )

    pack = _content_pack()
    composed = compose_reading(reading, pack)
    sections, _sources = composed_sections_context(pack, composed.sections)
    summary = _build_reading_context(reading, pack)["reading"]
    summary["composed"] = sections
    history, _ = ReadingHistory.objects.update_or_create(
        user=profile.user,
        date=reading.date,
        defaults={"reading_data": summary},
    )
    summary["reading_id"] = history.id
    return reading, composed, summary


def daily_orb_recipients():
    """Return active, opted-in profiles with an email address."""
    return (
        UserProfile.objects.filter(
            subscription_status="active",
            daily_orb=True,
            user__email__isnull=False,
        )
        .exclude(user__email="")
        .select_related("user")
    )


def send_daily_orb(day: date, *, dry_run: bool = False) -> int:
    """Send the Daily Orb to every active, opted-in subscriber."""
    if dry_run:
        return daily_orb_recipients().count()

    sent = 0
    base_url = _site_base_url()
    from orbpondering_web.frontend.views import (
        _content_pack,
        composed_sections_context,
    )

    for orb_profile in daily_orb_recipients():
        profile = orb_profile.default_profile
        if profile is None:
            continue
        try:
            _reading, composed, summary = build_daily_reading(profile, day)
            reading_id = summary.get("reading_id")
            reading_url = (
                f"{base_url}{reverse('accounts-reading-detail', args=[reading_id])}"
                if reading_id
                else f"{base_url}/accounts/dashboard/"
            )
            sections, composed_sources = composed_sections_context(
                _content_pack(),
                composed.sections,
                source_base=base_url,
            )
            context = {
                "date": day,
                "composed": {
                    "sections": sections,
                    "sources": composed_sources,
                },
                "reading_url": reading_url,
                "journal_url": f"{base_url}/accounts/journal/",
                "settings_url": f"{base_url}/accounts/settings/",
                "sources_url": f"{base_url}{reverse('sources')}#methodology",
            }
            subject = f"Your Daily Orb — {day.isoformat()}"
            text = render_to_string("accounts/email/daily_orb.txt", context)
            html = render_to_string("accounts/email/daily_orb.html", context)
            send_mail(
                subject,
                text,
                getattr(
                    settings,
                    "DEFAULT_FROM_EMAIL",
                    "noreply@orbpondering.fly.dev",
                ),
                [orb_profile.user.email],
                html_message=html,
                fail_silently=False,
            )
            sent += 1
        except Exception:
            logger.exception("Daily Orb failed for user %s", orb_profile.user_id)
    return sent
