"""Main API: draw tarot spreads seeded by daily astrology."""

from __future__ import annotations

import random
from datetime import date, datetime

from orbpondering.aspects import find_aspects
from orbpondering.cards import DECK, Card
from orbpondering.constants import HouseSystem
from orbpondering.models import (
    BirthData,
    CardPosition,
    Chart,
    NatalChart,
    TarotReading,
)
from orbpondering.seed import chart_seed
from orbpondering.spreads import Spread, get_spread
from orbpondering.utils import zodiac_sign_for_degree


def _shuffle_and_deal(
    seed: int, spread: Spread, reversed_cards: bool = False
) -> list[tuple[str, Card]]:
    rng = random.Random(seed)
    cards = list(DECK)
    rng.shuffle(cards)
    drawn = cards[: len(spread.positions)]

    # Apply reversals if requested
    if reversed_cards:
        # Reverse some cards (simple approach: reverse half)
        num_reversed = len(drawn) // 2
        reversed_indices = rng.sample(range(len(drawn)), num_reversed)
        drawn_with_reversals = []
        for i, (label, card) in enumerate(zip(spread.positions, drawn, strict=True)):
            # Create a new card with reversed upright status if selected
            if i in reversed_indices:
                drawn_with_reversals.append(
                    (
                        label,
                        Card(
                            name=card.name,
                            arcana=card.arcana,
                            suit=card.suit,
                            number=card.number,
                            keywords=card.keywords,
                            upright=False,  # Reversed
                            planet=card.planet,
                            sign=card.sign,
                            decan_start=card.decan_start,
                        ),
                    )
                )
            else:
                drawn_with_reversals.append((label, card))
        return drawn_with_reversals

    return list(zip(spread.positions, drawn, strict=True))


def _house_for_longitude(longitude: float, cusps: list[float]) -> int | None:
    """Return the 1-based house containing a longitude."""
    if not cusps:
        return None
    for index, cusp in enumerate(cusps):
        next_cusp = cusps[(index + 1) % len(cusps)]
        if next_cusp > cusp:
            in_house = cusp <= longitude < next_cusp
        else:
            in_house = longitude >= cusp or longitude < next_cusp
        if in_house:
            return index + 1
    return None


def _decan_midpoint(card: Card) -> float | None:
    """Midpoint longitude of the card's Golden Dawn decan band."""
    if card.sign is None or card.decan_start is None:
        return None
    return (card.sign.start_deg + card.decan_start + 5.0) % 360.0


def _infer_house_index(
    card: Card,
    chart: Chart,
) -> int | None:
    """Locate the card's decan band in the chart's houses by its midpoint."""
    midpoint = _decan_midpoint(card)
    if midpoint is None:
        return None
    return _house_for_longitude(midpoint, chart.house_cusps)


def compute_chart(
    d: date | datetime,
    lat: float,
    lon: float,
    house_system: HouseSystem,
    tz: str | None = None,
) -> Chart:
    from orbpondering.astronomy import (
        ascendant,
        midheaven,
        planetary_positions,
        sidereal_time,
    )
    from orbpondering.houses import house_cusps
    from orbpondering.models import PlanetaryPosition

    positions = planetary_positions(d, tz)
    asc = ascendant(d, lat, lon, tz)
    mc = midheaven(d, lat, lon, tz)
    sidereal_time(d, lon, tz)
    cusps = house_cusps(d, lat, lon, house_system)

    planetary_posns = {
        body: PlanetaryPosition(
            body=body,
            longitude=deg,
            zodiac_sign=zodiac_sign_for_degree(deg),
        )
        for body, deg in positions.items()
    }

    elements = {"fire": 0, "earth": 0, "air": 0, "water": 0}
    for deg in positions.values():
        sign = zodiac_sign_for_degree(deg)
        elements[sign.element] += 1
    dominant = max(elements, key=lambda name: elements[name])

    seed = chart_seed(d, lat, lon, house_system, tz=tz)
    return Chart(
        date=d,
        latitude=lat,
        longitude=lon,
        house_system=house_system,
        planetary_positions=planetary_posns,
        ascendant=asc,
        midheaven=mc,
        house_cusps=cusps,
        seed=seed,
        dominant_element=dominant,
    )


def compute_natal_chart(birth_data: BirthData) -> NatalChart:
    from orbpondering.astronomy import planetary_positions
    from orbpondering.models import NatalChart

    positions = planetary_positions(birth_data.date, birth_data.tz)
    return NatalChart(
        birth_data=birth_data,
        planetary_positions=positions,
    )


def daily_tarot_draw(
    d: date | datetime,
    lat: float,
    lon: float,
    house_system: HouseSystem,
    spread: Spread,
    tz: str | None = None,
    reversed_cards: bool = False,
) -> TarotReading:
    seed = chart_seed(d, lat, lon, house_system, tz=tz)
    positions = _shuffle_and_deal(seed, spread, reversed_cards)

    chart = compute_chart(d, lat, lon, house_system, tz)

    card_positions = []
    for label, card in positions:
        house_num = _infer_house_index(card, chart)
        card_positions.append(
            CardPosition(
                position_label=label,
                card=card,
                house_number=house_num,
                resonant_planet=card.planet,
                resonant_sign=card.sign,
            )
        )

    return TarotReading(
        date=d,
        house_system=house_system,
        spread=spread,
        seed=seed,
        positions=card_positions,
        chart=chart,
    )


def birth_tarot_draw(
    d: date | datetime,
    lat: float,
    lon: float,
    birth_data: BirthData,
    house_system: HouseSystem,
    spread_name: str,
    reversed_cards: bool = False,
) -> TarotReading:
    """Draw a tarot spread using the user's natal chart + current transits."""
    from orbpondering.spreads import get_spread

    spread = get_spread(spread_name)
    transit_chart = compute_chart(d, lat, lon, house_system, birth_data.tz)
    natal_chart = compute_natal_chart(birth_data)
    aspects = find_aspects(natal_chart, transit_chart)
    seed = chart_seed(d, lat, lon, house_system, natal_chart, aspects, birth_data.tz)
    positions = _shuffle_and_deal(seed, spread, reversed_cards)

    card_positions = [
        CardPosition(
            position_label=label,
            card=card,
            house_number=_infer_house_index(card, transit_chart),
            resonant_planet=card.planet,
            resonant_sign=card.sign,
        )
        for label, card in positions
    ]

    return TarotReading(
        date=d,
        house_system=house_system,
        spread=spread,
        seed=seed,
        positions=card_positions,
        chart=transit_chart,
        natal_chart=natal_chart,
        aspects=aspects,
    )


def tarot_draw_from_seed(
    seed: int,
    spread_name: str,
    reversed_cards: bool = False,
) -> TarotReading:
    from orbpondering.constants import HouseSystem

    spread = get_spread(spread_name)
    positions = _shuffle_and_deal(seed, spread, reversed_cards)

    card_positions = [
        CardPosition(position_label=label, card=card) for label, card in positions
    ]

    return TarotReading(
        date=date.today(),
        house_system=HouseSystem.WHOLE_SIGN,
        spread=spread,
        seed=seed,
        positions=card_positions,
        chart=None,
    )


def tarot_draw_for_date(
    d: date,
    lat: float = 0.0,
    lon: float = 0.0,
    house_system: HouseSystem | None = None,
    spread_name: str = "daily",
    reversed_cards: bool = False,
) -> TarotReading:
    from orbpondering.constants import HouseSystem
    from orbpondering.spreads import get_spread

    if house_system is None:
        house_system = HouseSystem.WHOLE_SIGN

    spread: Spread = get_spread(spread_name)
    return daily_tarot_draw(
        d, lat, lon, house_system, spread, reversed_cards=reversed_cards
    )
