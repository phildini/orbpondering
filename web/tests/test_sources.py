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
