"""Tests for the precomputed sky database."""

from datetime import date

from orbpondering import astronomy, sky
from orbpondering.sky_precompute import BODIES, precompute


def test_precompute_and_lookup(tmp_path, monkeypatch):
    db = tmp_path / "sky.db"
    precompute(date(2026, 6, 20), date(2026, 6, 22), db)
    monkeypatch.setenv(sky.SKY_DB_ENV, str(db))
    positions = sky.lookup_positions(date(2026, 6, 21))
    assert positions is not None
    assert set(positions) == set(BODIES)
    assert 0 <= positions["sun"] < 360


def test_lookup_missing_database(tmp_path, monkeypatch):
    monkeypatch.setenv(sky.SKY_DB_ENV, str(tmp_path / "missing.db"))
    assert sky.lookup_positions(date(2026, 6, 21)) is None


def test_planetary_positions_uses_cache(tmp_path, monkeypatch):
    db = tmp_path / "sky.db"
    precompute(date(2026, 6, 21), date(2026, 6, 21), db)
    monkeypatch.setenv(sky.SKY_DB_ENV, str(db))

    def fail(*args, **kwargs):
        raise AssertionError("ephemeris path should not run")

    monkeypatch.setattr(astronomy, "_compute_planetary_positions", fail)
    positions = astronomy.planetary_positions(date(2026, 6, 21))
    assert set(positions) == set(BODIES)
