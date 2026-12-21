"""Tests for the reading view and composed reading output."""

import pytest


@pytest.mark.django_db
def test_reading_view_renders_composed_reading(client):
    resp = client.post(
        "/reading/",
        {
            "date": "2026-06-21",
            "lat": "37.77",
            "lon": "-122.42",
            "house_system": "whole_sign",
            "spread": "daily",
        },
    )
    assert resp.status_code == 200
    html = resp.content.decode()
    assert "Your Reading" in html
    assert "The Sky" in html
