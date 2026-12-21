"""Frontend views."""

from datetime import date, datetime
from functools import lru_cache

from django.shortcuts import render
from orbpondering.compose import compose_reading
from orbpondering.constants import HouseSystem
from orbpondering.content import load_pack
from orbpondering.draw import birth_tarot_draw, tarot_draw_for_date
from orbpondering.models import BirthData

PLANET_MEANINGS = {
    "sun": "Core identity, ego, life force, vitality",
    "moon": "Emotions, intuition, subconscious, habits",
    "mercury": "Communication, thinking, travel, intellect",
    "venus": "Love, beauty, values, relationships, money",
    "mars": "Action, drive, desire, ambition, aggression",
    "jupiter": "Expansion, luck, wisdom, growth, optimism",
    "saturn": "Structure, discipline, responsibility, lessons, time",
    "uranus": "Change, innovation, rebellion, breakthroughs, freedom",
    "neptune": "Dreams, illusion, spirituality, intuition, confusion",
    "pluto": "Transformation, power, rebirth, depth, the unconscious",
}


@lru_cache(maxsize=1)
def _content_pack():
    """Load the bundled content pack once per process."""
    return load_pack()


def _position_context(pos):
    """Convert a CardPosition to template-friendly dict."""
    card = pos.card
    entry = {
        "label": pos.position_label,
        "card": {
            "name": card.name,
            "arcana": card.arcana.value,
            "upright": card.upright,
            "number": card.number,
        },
        "house_number": pos.house_number,
    }
    if card.suit:
        entry["card"]["suit"] = card.suit.full_name
        entry["card"]["element"] = card.suit.element
        entry["card"]["suit_symbol"] = card.suit.symbol
    if card.keywords:
        entry["card"]["keywords"] = list(card.keywords)
    return entry


def index(request):
    """Landing page."""
    return render(request, "frontend/index.html", {"today": date.today().isoformat()})


def sources_view(request):
    """Show the data and content sources used by the readings."""
    pack = _content_pack()
    sources = sorted(pack.sources.values(), key=lambda item: item.name)
    return render(request, "frontend/sources.html", {"sources": sources})


def reading_view(request):
    """Display reading form or process submission."""
    today = date.today().isoformat()

    if request.method == "GET":
        context = {"today": today}
        if request.user.is_authenticated:
            context["profile"] = request.user.orb_profile.default_profile
        return render(request, "frontend/reading_form.html", context)

    # POST — calculate reading
    try:
        d = datetime.strptime(request.POST.get("date", today), "%Y-%m-%d").date()
    except ValueError:
        d = date.today()

    try:
        lat = float(request.POST.get("lat", "0.0"))
    except ValueError:
        lat = 0.0

    try:
        lon = float(request.POST.get("lon", "0.0"))
    except ValueError:
        lon = 0.0

    house_str = request.POST.get("house_system", "whole_sign")
    try:
        house_system = HouseSystem(house_str)
    except ValueError:
        house_system = HouseSystem.WHOLE_SIGN
    if house_system is HouseSystem.PLACIDUS:
        house_system = HouseSystem.WHOLE_SIGN

    spread = request.POST.get("spread", "daily")
    reversed_cards = request.POST.get("reversed") == "on"

    birth_date_str = request.POST.get("birth_date", "")
    use_natal = bool(birth_date_str)

    if use_natal:
        try:
            bd = datetime.strptime(birth_date_str, "%Y-%m-%d").date()
        except ValueError:
            bd = None

        bt = None
        bt_str = request.POST.get("birth_time", "")
        if bt_str:
            try:
                bt = datetime.strptime(bt_str, "%H:%M").time()
            except ValueError:
                pass

        try:
            blt = float(request.POST.get("birth_lat", "0.0"))
        except ValueError:
            blt = 0.0

        try:
            blo = float(request.POST.get("birth_lon", "0.0"))
        except ValueError:
            blo = 0.0

        btz = request.POST.get("birth_tz", "") or None

        if bd:
            birth_data = BirthData(date=bd, time=bt, lat=blt, lon=blo, tz=btz)
            reading = birth_tarot_draw(
                d=d, lat=lat, lon=lon, birth_data=birth_data,
                house_system=house_system, spread_name=spread,
                reversed_cards=reversed_cards,
            )
        else:
            reading = tarot_draw_for_date(
                d=d, lat=lat, lon=lon, house_system=house_system,
                spread_name=spread, reversed_cards=reversed_cards,
            )
    else:
        reading = tarot_draw_for_date(
            d=d, lat=lat, lon=lon, house_system=house_system,
            spread_name=spread, reversed_cards=reversed_cards,
        )

    context = _build_reading_context(reading)
    context["today"] = today

    composed = compose_reading(reading, _content_pack())
    context["composed"] = composed
    context["reading"]["composed"] = [
        {"title": section.title, "body": section.body}
        for section in composed.sections
    ]

    # Save to user history if authenticated
    if request.user.is_authenticated:
        from orbpondering_web.accounts.models import ReadingHistory

        ReadingHistory.objects.update_or_create(
            user=request.user,
            date=reading.date,
            defaults={"reading_data": context.get("reading", {})},
        )
        # Update the user's default profile
        default = request.user.orb_profile.default_profile
        if default:
            default.lat = lat
            default.lon = lon
            try:
                default.house_system = house_system.value
            except AttributeError:
                default.house_system = str(house_system)
            default.spread = spread
            default.reversed_cards = reversed_cards
            default.save()

    is_htmx = request.headers.get("HX-Request") == "true"
    template = "_reading_results.html" if is_htmx else "reading_result.html"
    return render(request, f"frontend/{template}", context)


def _build_reading_context(reading):
    """Build template context from a TarotReading."""
    ctx = {
        "reading": {
            "date": reading.date.isoformat(),
            "house_system": reading.house_system.value,
            "seed": reading.seed,
            "spread": {
                "name": reading.spread.name,
                "positions": list(reading.spread.positions),
            },
            "positions": [_position_context(p) for p in reading.positions],
        }
    }

    if reading.chart:
        chart = reading.chart
        planets = {}
        for body, ppos in chart.planetary_positions.items():
            planets[body] = {
                "longitude": ppos.longitude,
                "sign": ppos.zodiac_sign.full_name,
                "sign_symbol": ppos.zodiac_sign.symbol,
                "element": ppos.zodiac_sign.element,
                "modality": ppos.zodiac_sign.modality,
                "degree": round(ppos.longitude % 30, 1),
                "meaning": PLANET_MEANINGS.get(body, ""),
            }
        ctx["reading"]["chart"] = {
            "date": chart.date.isoformat(),
            "ascendant": round(chart.ascendant, 1),
            "midheaven": round(chart.midheaven, 1),
            "dominant_element": chart.dominant_element,
            "planets": planets,
        }

    if reading.natal_chart:
        ctx["reading"]["natal_chart"] = {
            "birth_date": reading.natal_chart.birth_data.date.isoformat(),
        }

    if reading.aspects:
        tight = []
        loose_count = 0
        for a in reading.aspects:
            entry = {
                "natal_body": a.natal_body,
                "transit_body": a.transit_body,
                "aspect_type": a.aspect_type.value,
                "orb": round(a.orb, 1),
            }
            if a.orb <= 3:
                tight.append(entry)
            else:
                loose_count += 1
        ctx["reading"]["aspects"] = tight
        ctx["reading"]["aspects_loose_count"] = loose_count

    return ctx
