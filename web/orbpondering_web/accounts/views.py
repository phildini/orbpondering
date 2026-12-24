"""Account views: dashboard, settings, profiles, pricing, journal."""

import logging
from collections import Counter
from datetime import date, timedelta
from typing import Any

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from orbpondering_web.frontend.views import (
    _build_reading_context,
    reading_for_profile,
    reading_url_for_profile,
)

from .models import JournalEntry, ReadingHistory, SavedProfile
from .summaries import reading_to_card_summary

logger = logging.getLogger(__name__)


def _summary_from_reading_data(reading_data):
    summary = reading_to_card_summary(reading_data)
    location = reading_data.get("location")
    if location:
        summary["location"] = f"{location['lat']:.2f}, {location['lon']:.2f}"
    return summary


def _relative_label(day, today):
    delta = (day - today).days
    if delta == 0:
        return "Today"
    if delta > 0:
        return f"in {delta} day{'s' if delta != 1 else ''}"
    days_ago = abs(delta)
    return f"{days_ago} day{'s' if days_ago != 1 else ''} ago"


def _dashboard_day(day, today, section, profile, histories):
    history = histories.get(day)
    if history is not None:
        return {
            "date": day,
            "is_today": day == today,
            "is_future": day > today,
            "reading": _summary_from_reading_data(history.reading_data),
            "from_db": True,
            "url": reverse(
                "accounts-reading-detail", kwargs={"reading_id": history.id}
            ),
            "status_label": "Saved",
            "status_class": "badge-success",
            "relative_label": _relative_label(day, today),
            "error": False,
        }

    if section == "past":
        return {
            "date": day,
            "is_today": False,
            "is_future": False,
            "reading": None,
            "from_db": False,
            "url": f"{reverse('reading-form')}?date={day.isoformat()}",
            "status_label": "Not saved",
            "status_class": "badge-ghost",
            "relative_label": _relative_label(day, today),
            "error": False,
        }

    try:
        reading = reading_for_profile(profile, day)
        context = _build_reading_context(reading)
        summary = _summary_from_reading_data(context.get("reading", {}))
        return {
            "date": day,
            "is_today": day == today,
            "is_future": day > today,
            "reading": summary,
            "from_db": False,
            "url": reading_url_for_profile(profile, day),
            "status_label": "Fixed for today" if day == today else "Fixed preview",
            "status_class": "badge-outline",
            "relative_label": _relative_label(day, today),
            "error": False,
        }
    except Exception:
        logger.exception("Failed to build dashboard reading for %s", day)
        return {
            "date": day,
            "is_today": day == today,
            "is_future": day > today,
            "reading": None,
            "from_db": False,
            "url": None,
            "status_label": "Unavailable",
            "status_class": "badge-error",
            "relative_label": _relative_label(day, today),
            "error": True,
        }


@login_required
def dashboard(request):
    """Show today, the next 7 days, and the previous 7 days of readings."""
    today = date.today()
    profile = request.user.orb_profile.default_profile
    if profile is None:
        return redirect("accounts-settings")

    window_start = today - timedelta(days=7)
    window_end = today + timedelta(days=7)
    histories = {
        reading.date: reading
        for reading in ReadingHistory.objects.filter(
            user=request.user, date__range=(window_start, window_end)
        )
    }

    today_day = _dashboard_day(today, today, "today", profile, histories)
    upcoming_days = [
        _dashboard_day(
            today + timedelta(days=offset),
            today,
            "future",
            profile,
            histories,
        )
        for offset in range(1, 8)
    ]
    past_days = [
        _dashboard_day(
            today - timedelta(days=offset),
            today,
            "past",
            profile,
            histories,
        )
        for offset in range(1, 8)
    ]

    spread_labels = {
        "daily": "Daily (1 card)",
        "three_card": "Three Card",
        "celtic_cross": "Celtic Cross",
    }
    return render(
        request,
        "accounts/dashboard.html",
        {
            "today_day": today_day,
            "upcoming_days": upcoming_days,
            "past_days": past_days,
            "profile": profile,
            "profile_house_system": profile.house_system.replace("_", " ").title(),
            "profile_spread": spread_labels.get(profile.spread, profile.spread),
        },
    )


@login_required
def reading_detail(request, reading_id: int):
    """Show a saved reading owned by the current user."""
    reading = get_object_or_404(
        ReadingHistory, id=reading_id, user=request.user
    )
    data = reading.reading_data
    sections = data.get("composed") or []
    composed = {"sections": sections} if sections else None
    return render(
        request,
        "frontend/reading_result.html",
        {
            "reading": data,
            "composed": composed,
            "saved_reading": reading,
        },
    )


@login_required
def settings_view(request):
    """View and update the user's default SavedProfile."""
    profile = request.user.orb_profile.default_profile
    if profile is None:
        profile = SavedProfile.objects.create(
            user=request.user, name="Default", is_default=True
        )

    if request.method == "POST":
        try:
            profile.lat = float(request.POST.get("lat", "0.0"))
        except ValueError:
            pass
        try:
            profile.lon = float(request.POST.get("lon", "0.0"))
        except ValueError:
            pass
        profile.house_system = request.POST.get("house_system", "whole_sign")
        profile.spread = request.POST.get("spread", "daily")
        profile.reversed_cards = request.POST.get("reversed") == "on"
        # Natal fields
        bd = request.POST.get("birth_date", "").strip()
        if bd:
            from datetime import datetime
            try:
                profile.birth_date = datetime.strptime(bd, "%Y-%m-%d").date()
            except ValueError:
                pass
        else:
            profile.birth_date = None
        bt = request.POST.get("birth_time", "").strip()
        if bt:
            from datetime import datetime
            try:
                profile.birth_time = datetime.strptime(bt, "%H:%M").time()
            except ValueError:
                pass
        else:
            profile.birth_time = None
        try:
            profile.birth_lat = float(request.POST.get("birth_lat", "0.0"))
        except ValueError:
            pass
        try:
            profile.birth_lon = float(request.POST.get("birth_lon", "0.0"))
        except ValueError:
            pass
        profile.birth_tz = request.POST.get("birth_tz", "")
        profile.save()
        orb_profile = request.user.orb_profile
        orb_profile.daily_orb = request.POST.get("daily_orb") == "on"
        orb_profile.save(update_fields=["daily_orb"])
        return redirect("accounts-settings")

    return render(
        request,
        "accounts/settings.html",
        {
            "profile": profile,
            "max_profiles": request.user.orb_profile.max_profiles,
            "daily_orb": request.user.orb_profile.daily_orb,
        },
    )


@login_required
def profiles_view(request):
    """List and manage saved profiles (Orb for additional ones)."""
    orb_profile = request.user.orb_profile
    is_orb = orb_profile.subscription_status == "active"
    max_profiles = orb_profile.max_profiles

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "create":
            name = request.POST.get("name", "").strip()
            if name and request.user.saved_profiles.count() < max_profiles:
                try:
                    lat = float(request.POST.get("lat", "0.0"))
                except ValueError:
                    lat = 0.0
                try:
                    lon = float(request.POST.get("lon", "0.0"))
                except ValueError:
                    lon = 0.0
                bd = request.POST.get("birth_date", "").strip()
                birth_date = None
                if bd:
                    from datetime import datetime
                    try:
                        birth_date = datetime.strptime(bd, "%Y-%m-%d").date()
                    except ValueError:
                        pass
                bt = request.POST.get("birth_time", "").strip()
                birth_time = None
                if bt:
                    from datetime import datetime
                    try:
                        birth_time = datetime.strptime(bt, "%H:%M").time()
                    except ValueError:
                        pass
                try:
                    birth_lat = float(request.POST.get("birth_lat", "0.0"))
                except ValueError:
                    birth_lat = 0.0
                try:
                    birth_lon = float(request.POST.get("birth_lon", "0.0"))
                except ValueError:
                    birth_lon = 0.0
                SavedProfile.objects.create(
                    user=request.user,
                    name=name,
                    lat=lat,
                    lon=lon,
                    house_system=request.POST.get("house_system", "whole_sign"),
                    spread=request.POST.get("spread", "daily"),
                    reversed_cards=request.POST.get("reversed") == "on",
                    birth_date=birth_date,
                    birth_time=birth_time,
                    birth_lat=birth_lat,
                    birth_lon=birth_lon,
                    birth_tz=request.POST.get("birth_tz", ""),
                )
        elif action == "delete":
            SavedProfile.objects.filter(
                id=request.POST.get("id"), user=request.user, is_default=False
            ).delete()
        elif action == "set_default":
            SavedProfile.objects.filter(user=request.user).update(is_default=False)
            SavedProfile.objects.filter(
                id=request.POST.get("id"), user=request.user
            ).update(is_default=True)
        return redirect("accounts-profiles")

    saved = request.user.saved_profiles.all()
    count = saved.count()
    return render(
        request,
        "accounts/profiles.html",
        {
            "profiles": saved,
            "profile_count": count,
            "max_profiles": max_profiles,
            "is_orb": is_orb,
            "must_upgrade": request.GET.get("upgrade") == "1",
        },
    )


@login_required
def subscribe_view(request):
    """Redirect to Stripe Checkout or billing portal."""
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "subscribe":
            if settings.STRIPE_SECRET_KEY:
                from .stripe_integration import create_checkout_session
                return create_checkout_session(request)
            # Fallback to mock for development
            profile = request.user.orb_profile
            profile.subscription_status = "active"
            profile.save()
            return redirect("accounts-pricing")
        elif action == "unsubscribe":
            if settings.STRIPE_SECRET_KEY and request.user.orb_profile.stripe_customer_id:
                from .stripe_integration import billing_portal
                return billing_portal(request)
            # Fallback to mock for development
            profile = request.user.orb_profile
            profile.subscription_status = "free"
            profile.save()
            return redirect("accounts-pricing")
    return redirect("accounts-pricing")


def pricing_view(request):
    """Show pricing plans."""
    is_orb = False
    if request.user.is_authenticated:
        is_orb = request.user.orb_profile.subscription_status == "active"
    price = getattr(settings, "ORB_PRICE_CENTS", 499)
    has_stripe = bool(settings.STRIPE_SECRET_KEY and settings.STRIPE_ORB_PRICE_ID)
    return render(
        request,
        "accounts/pricing.html",
        {
            "is_orb": is_orb,
            "price_dollars": price / 100,
            "must_upgrade": request.GET.get("upgrade") == "1",
            "has_stripe": has_stripe,
        },
    )


def _insights_for_readings(readings: list[ReadingHistory]) -> dict[str, Any]:
    """Compute deterministic patterns from a user's reading history."""
    card_counts: Counter[str] = Counter()
    suit_counts: Counter[str] = Counter()
    element_counts: Counter[str] = Counter()
    upright = 0
    reversed_count = 0
    for reading in readings:
        for card in reading_to_card_summary(reading.reading_data)["cards"]:
            card_counts[card["name"]] += 1
            if card["suit"]:
                suit_counts[card["suit"]] += 1
            if card["element"]:
                element_counts[card["element"]] += 1
            if card["upright"]:
                upright += 1
            else:
                reversed_count += 1
    return {
        "total_readings": len(readings),
        "total_cards": sum(card_counts.values()),
        "top_cards": card_counts.most_common(5),
        "suit_counts": suit_counts.most_common(),
        "element_counts": element_counts.most_common(),
        "upright": upright,
        "reversed": reversed_count,
    }


@login_required
def journal_view(request):
    """Show the user's journal and deterministic reading patterns."""
    if request.user.orb_profile.subscription_status != "active":
        return render(
            request,
            "accounts/journal.html",
            {"is_orb": False, "rows": [], "insights": {}, "entry_count": 0},
        )
    readings = list(
        ReadingHistory.objects.filter(user=request.user).order_by("-date")[:90]
    )
    entries = {
        entry.reading_id: entry
        for entry in JournalEntry.objects.filter(
            user=request.user, reading__in=readings
        )
    }
    rows = []
    for reading in readings:
        entry = entries.get(reading.id)
        rows.append(
            {
                "reading": reading,
                "summary": reading_to_card_summary(reading.reading_data),
                "entry": entry,
                "note": entry.note if entry else "",
            }
        )
    return render(
        request,
        "accounts/journal.html",
        {
            "is_orb": True,
            "rows": rows,
            "insights": _insights_for_readings(readings),
            "entry_count": len(entries),
        },
    )


@login_required
def journal_entry_view(request, reading_id: int):
    """Create or update the journal note for a reading."""
    if request.user.orb_profile.subscription_status != "active":
        return redirect("accounts-pricing")
    reading = get_object_or_404(ReadingHistory, id=reading_id, user=request.user)
    if request.method == "POST":
        note = request.POST.get("note", "").strip()
        JournalEntry.objects.update_or_create(
            user=request.user,
            reading=reading,
            defaults={"note": note},
        )
    return redirect(f"{reverse('accounts-journal')}#reading-{reading_id}")
