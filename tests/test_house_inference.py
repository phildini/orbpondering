"""Tests for house inference."""

from datetime import date

from orbpondering.cards import DECK
from orbpondering.constants import Arcana, HouseSystem
from orbpondering.draw import _house_for_longitude, _infer_house_index
from orbpondering.models import Chart


def _chart(cusps: list[float]) -> Chart:
    return Chart(
        date=date(2026, 6, 21),
        latitude=37.77,
        longitude=-122.42,
        house_system=HouseSystem.WHOLE_SIGN,
        planetary_positions={},
        ascendant=cusps[0],
        midheaven=0.0,
        house_cusps=cusps,
        seed=1,
        dominant_element="fire",
    )


def _card(name: str):
    return next(card for card in DECK if card.name == name)


def test_house_for_longitude_with_equal_cusps():
    cusps = [float(degree) for degree in range(0, 360, 30)]
    assert _house_for_longitude(15.0, cusps) == 1
    assert _house_for_longitude(45.0, cusps) == 2
    assert _house_for_longitude(345.0, cusps) == 12


def test_house_for_longitude_wraps_past_zero():
    cusps = [
        350.0,
        20.0,
        50.0,
        80.0,
        110.0,
        140.0,
        170.0,
        200.0,
        230.0,
        260.0,
        290.0,
        320.0,
    ]
    assert _house_for_longitude(355.0, cusps) == 1
    assert _house_for_longitude(10.0, cusps) == 1
    assert _house_for_longitude(30.0, cusps) == 2


def test_house_for_longitude_without_cusps():
    assert _house_for_longitude(15.0, []) is None


def test_decan_band_midpoint_lands_in_expected_house():
    cusps = [float(degree) for degree in range(0, 360, 30)]
    # Three of Wands = Sun in Aries, 10-20° -> midpoint 15°
    assert _infer_house_index(_card("Three of Wands"), _chart(cusps)) == 1
    # Ten of Pentacles = Mercury in Virgo, 20-30° -> midpoint 175°
    assert _infer_house_index(_card("Ten of Pentacles"), _chart(cusps)) == 6


def test_house_follows_the_reading_chart_cusps():
    # Taurus rising: Aries (and its decans) fall in house 12.
    taurus_rising = [float(degree % 360) for degree in range(30, 390, 30)]
    assert _infer_house_index(_card("Three of Wands"), _chart(taurus_rising)) == 12


def test_non_decan_cards_have_no_house():
    cusps = [float(degree) for degree in range(0, 360, 30)]
    chart = _chart(cusps)
    for name in ("The Fool", "Ace of Wands", "Page of Cups", "Knight of Swords"):
        card = _card(name)
        assert card.arcana in (Arcana.MAJOR, Arcana.MINOR)
        assert _infer_house_index(card, chart) is None
