"""Tests for house inference."""

from orbpondering.draw import _house_for_longitude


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
