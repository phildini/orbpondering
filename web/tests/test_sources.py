"""Tests for the sources page."""


def test_sources_page_lists_data_sources(client):
    resp = client.get("/sources/")
    assert resp.status_code == 200
    html = resp.content.decode()
    assert "NASA/JPL" in html
    assert "Golden Dawn" in html
    assert "Public domain" in html


def test_sources_page_explains_determinism_and_has_anchors(client):
    resp = client.get("/sources/")
    html = resp.content.decode()
    assert 'id="methodology"' in html
    assert 'id="jpl_de440"' in html
    assert "precomputed sky table" in html
    assert "same inputs always produce the same spread" in html
    assert "Card interpretations are original prose" not in html


def test_sources_page_explains_decan_house_derivation(client):
    resp = client.get("/sources/")
    html = resp.content.decode()
    assert 'id="decan-houses"' in html
    assert "How card houses are derived" in html
    assert "Three of Wands is Sun in Aries, 10–20°" in html
    assert "not a traditional doctrine" in html
    assert "Golden Dawn Book T" in html
