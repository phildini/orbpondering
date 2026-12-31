"""Frontend views."""

from datetime import date, datetime
from functools import lru_cache
from urllib.parse import urlencode

from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST
from orbpondering.compose import card_slug, compose_reading
from orbpondering.constants import HouseSystem
from orbpondering.content import load_pack
from orbpondering.draw import birth_tarot_draw, tarot_draw_for_date
from orbpondering.models import BirthData

from orbpondering_web.card_art import card_image_url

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

SPREAD_NAMES = {"daily", "three_card", "celtic_cross"}
ASTROLOGY_SOURCE_IDS = ("jpl_de440", "astropy", "meeus_astronomical_algorithms")


@lru_cache(maxsize=1)
def _content_pack():
    """Load the bundled content pack once per process."""
    return load_pack()


def _source_dicts(pack, source_ids):
    """Return JSON-safe source records for template display."""
    sources = []
    seen = set()
    for source_id in source_ids:
        if not source_id or source_id in seen:
            continue
        seen.add(source_id)
        source = pack.sources.get(source_id)
        if source is None:
            continue
        sources.append(
            {
                "id": source.id,
                "name": source.name,
                "url": source.url,
                "license": source.license,
                "used_for": source.used_for,
                "anchor": f"{reverse('sources')}#{source.id}",
            }
        )
    return sources


def composed_sections_context(pack, sections, *, source_base=""):
    """Return display sections with globally numbered source links."""
    source_index = {}
    records = []
    contexts = []
    for section in sections:
        section_sources = []
        for source_id in section.sources:
            record = source_index.get(source_id)
            if record is None:
                source = pack.sources.get(source_id)
                if source is None:
                    continue
                record = {
                    "number": len(records) + 1,
                    "id": source.id,
                    "name": source.name,
                    "url": source.url,
                    "license": source.license,
                    "used_for": source.used_for,
                    "anchor": f"{source_base}{reverse('sources')}#{source.id}",
                }
                source_index[source_id] = record
                records.append(record)
            section_sources.append(record)
        contexts.append(
            {
                "title": section.title,
                "body": section.body,
                "sources": section_sources,
            }
        )
    return contexts, records


def _position_context(pos, pack):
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
        "image_url": card_image_url(card),
        "image_alt": card.name if card.upright else f"{card.name} (reversed)",
        "house_number": pos.house_number,
    }
    content = pack.cards.get(card_slug(card.name))
    if content:
        entry["card"]["sources"] = _source_dicts(pack, content.sources)
    if card.suit:
        entry["card"]["suit"] = card.suit.full_name
        entry["card"]["element"] = card.suit.element
        entry["card"]["suit_symbol"] = card.suit.symbol
    if card.keywords:
        entry["card"]["keywords"] = list(card.keywords)
    if card.planet and card.sign is not None and card.decan_range is not None:
        planet = pack.planets.get(card.planet)
        start, end = card.decan_range
        house = pack.houses.get(pos.house_number) if pos.house_number else None
        entry["resonance"] = {
            "planet": card.planet,
            "planet_name": planet.name if planet else card.planet.title(),
            "planet_symbol": planet.symbol if planet else "",
            "sign": card.sign.full_name,
            "sign_symbol": card.sign.symbol,
            "decan_start": start,
            "decan_end": end,
            "house_number": pos.house_number,
            "house_name": house.name if house else None,
        }
    return entry


def _parse_date(value, fallback):
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return fallback


def _as_float(value, fallback):
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback


def _parse_reading_inputs(data, fallback_date):
    """Normalize form or query-string input into deterministic draw inputs."""
    day = _parse_date(data.get("date") or fallback_date.isoformat(), fallback_date)
    house_raw = data.get("house_system", "whole_sign")
    try:
        house_system = HouseSystem(house_raw)
    except (TypeError, ValueError):
        house_system = HouseSystem.WHOLE_SIGN
    if house_system is HouseSystem.PLACIDUS:
        house_system = HouseSystem.WHOLE_SIGN

    spread = data.get("spread", "daily")
    if spread not in SPREAD_NAMES:
        spread = "daily"

    birth_data = None
    birth_date_raw = str(data.get("birth_date") or "").strip()
    if birth_date_raw:
        birth_day = _parse_date(birth_date_raw, None)
        if birth_day:
            birth_time = None
            birth_time_raw = str(data.get("birth_time") or "").strip()
            if birth_time_raw:
                try:
                    birth_time = datetime.strptime(birth_time_raw, "%H:%M").time()
                except ValueError:
                    pass
            birth_data = BirthData(
                date=birth_day,
                time=birth_time,
                lat=_as_float(data.get("birth_lat"), 0.0),
                lon=_as_float(data.get("birth_lon"), 0.0),
                tz=(str(data.get("birth_tz") or "").strip() or None),
            )

    return {
        "date": day,
        "lat": _as_float(data.get("lat"), 0.0),
        "lon": _as_float(data.get("lon"), 0.0),
        "house_system": house_system,
        "spread": spread,
        "reversed": str(data.get("reversed", "")).lower()
        in {"on", "true", "1", "yes"},
        "birth_data": birth_data,
    }


def _reading_query(params):
    query = {
        "lat": params["lat"],
        "lon": params["lon"],
        "house_system": params["house_system"].value,
        "spread": params["spread"],
    }
    if params["reversed"]:
        query["reversed"] = "on"
    birth_data = params.get("birth_data")
    if birth_data:
        query["birth_date"] = birth_data.date.isoformat()
        if birth_data.time:
            query["birth_time"] = birth_data.time.strftime("%H:%M")
        query["birth_lat"] = birth_data.lat
        query["birth_lon"] = birth_data.lon
        if birth_data.tz:
            query["birth_tz"] = birth_data.tz
    return urlencode(query)


def _reading_result_url(params):
    path = reverse(
        "reading-result",
        kwargs={"reading_date": params["date"].isoformat()},
    )
    return f"{path}?{_reading_query(params)}"


def reading_url_for_profile(profile, day):
    """Build the canonical readable URL for a profile's reading on a day."""
    data = {
        "date": day.isoformat(),
        "lat": profile.lat,
        "lon": profile.lon,
        "house_system": profile.house_system,
        "spread": profile.spread,
        "reversed": "on" if profile.reversed_cards else "",
    }
    if profile.birth_date:
        data.update(
            {
                "birth_date": profile.birth_date.isoformat(),
                "birth_time": (
                    profile.birth_time.strftime("%H:%M")
                    if profile.birth_time
                    else ""
                ),
                "birth_lat": profile.birth_lat,
                "birth_lon": profile.birth_lon,
                "birth_tz": profile.birth_tz,
            }
        )
    return _reading_result_url(_parse_reading_inputs(data, day))


def _calculate_reading(params):
    if params["birth_data"] is not None:
        return birth_tarot_draw(
            d=params["date"],
            lat=params["lat"],
            lon=params["lon"],
            birth_data=params["birth_data"],
            house_system=params["house_system"],
            spread_name=params["spread"],
            reversed_cards=params["reversed"],
        )
    return tarot_draw_for_date(
        d=params["date"],
        lat=params["lat"],
        lon=params["lon"],
        house_system=params["house_system"],
        spread_name=params["spread"],
        reversed_cards=params["reversed"],
    )


def _save_form_context(params):
    """Values needed to repost a canonical reading into the user's history."""
    birth_data = params.get("birth_data")
    return {
        "date": params["date"].isoformat(),
        "lat": params["lat"],
        "lon": params["lon"],
        "house_system": params["house_system"].value,
        "spread": params["spread"],
        "reversed": params["reversed"],
        "birth_date": birth_data.date.isoformat() if birth_data else "",
        "birth_time": (
            birth_data.time.strftime("%H:%M")
            if birth_data and birth_data.time
            else ""
        ),
        "birth_lat": birth_data.lat if birth_data else "",
        "birth_lon": birth_data.lon if birth_data else "",
        "birth_tz": (birth_data.tz or "") if birth_data else "",
    }


def index(request):
    """Landing page, or dashboard for signed-in users."""
    if request.user.is_authenticated:
        return redirect("accounts-dashboard")
    return render(request, "frontend/index.html", {"today": date.today().isoformat()})


def sources_view(request):
    """Show the data and content sources used by the readings."""
    pack = _content_pack()
    sources = sorted(pack.sources.values(), key=lambda item: item.name)
    return render(request, "frontend/sources.html", {"sources": sources})


def reading_view(request):
    """Display reading form or process submission."""
    today = date.today()

    if request.method == "GET":
        requested = request.GET.get("date")
        chosen = _parse_date(requested, today) if requested else today
        if (
            request.user.is_authenticated
            and request.GET.get("new") != "1"
            and request.GET.get("natal") != "1"
        ):
            from orbpondering_web.accounts.models import ReadingHistory

            history = ReadingHistory.objects.filter(
                user=request.user, date=chosen
            ).first()
            if history is not None:
                return redirect(
                    "accounts-reading-detail",
                    reading_id=history.id,
                )
        context = {
            "today": chosen.isoformat(),
            "open_natal": request.GET.get("natal") == "1",
        }
        if request.user.is_authenticated:
            context["profile"] = request.user.orb_profile.default_profile
        return render(request, "frontend/reading_form.html", context)

    params = _parse_reading_inputs(request.POST, today)
    target = _reading_result_url(params)

    if request.headers.get("HX-Request") == "true":
        response = HttpResponse(status=204)
        response["HX-Redirect"] = target
        return response
    return redirect(target)


@require_POST
def reading_save_view(request):
    """Save the reading for a date to the signed-in user's history."""
    today = date.today()
    params = _parse_reading_inputs(request.POST, today)
    preview_url = _reading_result_url(params)

    if not request.user.is_authenticated:
        return redirect(preview_url)

    reading = _calculate_reading(params)
    context = _reading_page_context(reading)
    from orbpondering_web.accounts.models import ReadingHistory

    history, _ = ReadingHistory.objects.update_or_create(
        user=request.user,
        date=reading.date,
        defaults={"reading_data": context["reading"]},
    )
    target = reverse("accounts-reading-detail", kwargs={"reading_id": history.id})

    if request.headers.get("HX-Request") == "true":
        response = HttpResponse(status=204)
        response["HX-Redirect"] = target
        return response
    return redirect(target)


def _reading_signature(reading_data):
    """Identify a specific draw so preview and saved readings can be compared."""
    if not reading_data:
        return None
    spread = reading_data.get("spread") or {}
    chart = reading_data.get("chart") or {}
    positions = reading_data.get("positions") or []
    return (
        reading_data.get("date"),
        reading_data.get("seed"),
        reading_data.get("house_system"),
        spread.get("name"),
        tuple(
            (
                pos.get("label"),
                (pos.get("card") or {}).get("name"),
                (pos.get("card") or {}).get("upright"),
                pos.get("house_number"),
            )
            for pos in positions
        ),
        chart.get("ascendant"),
        chart.get("midheaven"),
        reading_data.get("natal_chart"),
    )


def reading_result_view(request, reading_date):
    """Render the canonical, deterministic reading for a date and inputs."""
    day = _parse_date(reading_date, None)
    if day is None:
        raise Http404("Reading not found")

    data = {"date": day.isoformat()}
    if request.user.is_authenticated:
        profile = request.user.orb_profile.default_profile
        if profile is not None:
            data.update(_profile_input_data(profile))
    for key in (
        "lat",
        "lon",
        "house_system",
        "spread",
        "reversed",
        "birth_date",
        "birth_time",
        "birth_lat",
        "birth_lon",
        "birth_tz",
    ):
        if key in request.GET:
            data[key] = request.GET[key]

    params = _parse_reading_inputs(data, day)
    reading = _calculate_reading(params)
    context = _reading_page_context(reading)
    context["canonical"] = True
    context["save_params"] = _save_form_context(params)
    context["today"] = date.today().isoformat()

    saved_for_date = None
    if request.user.is_authenticated:
        from orbpondering_web.accounts.models import ReadingHistory

        saved_for_date = ReadingHistory.objects.filter(
            user=request.user, date=day
        ).first()
    context["saved_for_date"] = saved_for_date
    context["saved_matches_preview"] = (
        saved_for_date is not None
        and _reading_signature(saved_for_date.reading_data)
        == _reading_signature(context["reading"])
    )
    return render(request, "frontend/reading_result.html", context)


def _profile_input_data(profile):
    data = {
        "lat": profile.lat,
        "lon": profile.lon,
        "house_system": profile.house_system,
        "spread": profile.spread,
        "reversed": "on" if profile.reversed_cards else "",
    }
    if profile.birth_date:
        data.update(
            {
                "birth_date": profile.birth_date.isoformat(),
                "birth_time": (
                    profile.birth_time.strftime("%H:%M")
                    if profile.birth_time
                    else ""
                ),
                "birth_lat": profile.birth_lat,
                "birth_lon": profile.birth_lon,
                "birth_tz": profile.birth_tz,
            }
        )
    return data


def reading_for_profile(profile, day):
    """Draw the deterministic reading for a saved profile on a day."""
    params = _parse_reading_inputs(_profile_input_data(profile), day)
    return _calculate_reading(params)


def reading_page_context(reading):
    """Build the template context shared by reading pages."""
    return _reading_page_context(reading)


def _reading_page_context(reading):
    pack = _content_pack()
    context = _build_reading_context(reading, pack)
    composed = compose_reading(reading, pack)
    sections, _sources = composed_sections_context(pack, composed.sections)
    context["composed"] = {
        "sections": sections,
        "missing_content": composed.missing_content,
    }
    context["reading"]["composed"] = sections
    return context


def _build_reading_context(reading, pack=None):
    """Build template context from a TarotReading."""
    pack = pack or _content_pack()
    source_ids = []

    def collect(*ids):
        for source_id in ids:
            if source_id and source_id not in source_ids:
                source_ids.append(source_id)

    positions = []
    for pos in reading.positions:
        position = _position_context(pos, pack)
        positions.append(position)
        collect(*(source["id"] for source in position["card"].get("sources", ())))

    collect(pack.spread_positions_source)
    ctx = {
        "reading": {
            "date": reading.date.isoformat(),
            "house_system": reading.house_system.value,
            "house_system_label": reading.house_system.value.replace("_", " ").title(),
            "seed": reading.seed,
            "spread": {
                "name": reading.spread.name,
                "positions": list(reading.spread.positions),
            },
            "positions": positions,
        }
    }

    if reading.chart:
        chart = reading.chart
        planets = {}
        for body, ppos in chart.planetary_positions.items():
            planet = pack.planets.get(body)
            planet_sources = _source_dicts(pack, planet.sources) if planet else []
            collect(*(source["id"] for source in planet_sources))
            planets[body] = {
                "longitude": ppos.longitude,
                "sign": ppos.zodiac_sign.full_name,
                "sign_symbol": ppos.zodiac_sign.symbol,
                "element": ppos.zodiac_sign.element,
                "modality": ppos.zodiac_sign.modality,
                "degree": round(ppos.longitude % 30, 1),
                "meaning": (
                    planet.body
                    if planet and planet.body
                    else PLANET_MEANINGS.get(body, "")
                ),
                "sources": planet_sources,
            }
        astronomy_sources = _source_dicts(pack, ASTROLOGY_SOURCE_IDS)
        collect(*ASTROLOGY_SOURCE_IDS)
        ctx["reading"]["chart"] = {
            "date": chart.date.isoformat(),
            "ascendant": round(chart.ascendant, 1),
            "midheaven": round(chart.midheaven, 1),
            "dominant_element": chart.dominant_element,
            "latitude": chart.latitude,
            "longitude": chart.longitude,
            "planets": planets,
            "sources": astronomy_sources,
        }
        ctx["reading"]["location"] = {
            "lat": chart.latitude,
            "lon": chart.longitude,
        }

    if reading.natal_chart:
        natal = reading.natal_chart.birth_data
        ctx["reading"]["natal_chart"] = {
            "birth_date": natal.date.isoformat(),
            "birth_time": natal.time.strftime("%H:%M") if natal.time else "",
            "birth_lat": natal.lat,
            "birth_lon": natal.lon,
            "birth_tz": natal.tz or "",
        }

    if reading.aspects:
        tight = []
        loose_count = 0
        for aspect in reading.aspects:
            entry = {
                "natal_body": aspect.natal_body,
                "transit_body": aspect.transit_body,
                "aspect_type": aspect.aspect_type.name.lower(),
                "orb": round(aspect.orb, 1),
            }
            if aspect.orb <= 3:
                tight.append(entry)
            else:
                loose_count += 1
        ctx["reading"]["aspects"] = tight
        ctx["reading"]["aspects_loose_count"] = loose_count

    ctx["reading"]["sources"] = _source_dicts(pack, source_ids)
    return ctx
