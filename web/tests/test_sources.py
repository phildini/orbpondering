"""Tests for the sources page."""


def test_sources_page_lists_data_sources(client):
    resp = client.get("/sources/")
    assert resp.status_code == 200
    html = resp.content.decode()
    assert "NASA/JPL" in html
    assert "Golden Dawn" in html
    assert "Public domain" in html
