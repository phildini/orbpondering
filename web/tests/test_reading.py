"""Tests for the reading view and composed reading output."""

import re
from datetime import date

import pytest
from django.contrib.auth import get_user_model
from orbpondering.cards import DECK, card_slug

from orbpondering_web.accounts.models import ReadingHistory


def _valid_post_data():
    return {
        "date": "2026-06-21",
        "lat": "37.77",
        "lon": "-122.42",
        "house_system": "whole_sign",
        "spread": "daily",
    }


@pytest.mark.django_db
def test_reading_post_redirects_to_canonical_reading(client):
    resp = client.post("/reading/", _valid_post_data())
    assert resp.status_code == 302
    assert resp["Location"].startswith("/reading/2026-06-21/?")

    result = client.get(resp["Location"])
    assert result.status_code == 200
    html = result.content.decode()
    assert "Your Reading" in html
    assert "The Sky" in html
    assert "same inputs always produce the same spread" in html
    assert "NASA/JPL" in html
    assert "A. E. Waite" in html


@pytest.mark.django_db
def test_reading_post_previews_without_saving_for_signed_in_user(client):
    User = get_user_model()
    user = User.objects.create_user(username="reader", email="reader@example.com")
    client.force_login(user)

    resp = client.post("/reading/", _valid_post_data())
    assert resp.status_code == 302
    assert resp["Location"].startswith("/reading/2026-06-21/?")
    assert not ReadingHistory.objects.filter(user=user).exists()

    preview = client.get(resp["Location"])
    assert preview.status_code == 200
    html = preview.content.decode()
    assert "Not saved yet" in html
    assert "Save to my history" in html


@pytest.mark.django_db
def test_save_reading_post_saves_and_redirects_to_saved_detail(client):
    User = get_user_model()
    user = User.objects.create_user(username="reader", email="reader@example.com")
    client.force_login(user)

    resp = client.post("/reading/save/", _valid_post_data())
    history = ReadingHistory.objects.get(user=user, date=date(2026, 6, 21))
    assert resp.status_code == 302
    assert resp["Location"] == f"/accounts/readings/{history.id}/"

    detail = client.get(resp["Location"])
    assert detail.status_code == 200
    html = detail.content.decode()
    assert "Saved Reading" in html
    assert "Back to readings" in html
    assert history.reading_data["sources"]


@pytest.mark.django_db
def test_save_reading_does_not_change_default_profile(client):
    User = get_user_model()
    user = User.objects.create_user(username="reader", email="reader@example.com")
    client.force_login(user)

    client.post(
        "/reading/save/",
        {
            **_valid_post_data(),
            "lat": "40.7128",
            "lon": "-74.0060",
            "spread": "three_card",
        },
    )
    profile = user.orb_profile.default_profile
    assert profile.lat == 0.0
    assert profile.lon == 0.0
    assert profile.spread == "daily"


@pytest.mark.django_db
def test_anonymous_save_redirects_to_preview_without_saving(client):
    resp = client.post("/reading/save/", _valid_post_data())
    assert resp.status_code == 302
    assert resp["Location"].startswith("/reading/2026-06-21/?")
    assert not ReadingHistory.objects.exists()


@pytest.mark.django_db
def test_reading_post_htmx_returns_redirect_header(client):
    resp = client.post(
        "/reading/",
        _valid_post_data(),
        HTTP_HX_REQUEST="true",
    )
    assert resp.status_code == 204
    assert resp["HX-Redirect"].startswith("/reading/2026-06-21/?")


@pytest.mark.django_db
def test_canonical_reading_shows_save_form_for_signed_in_user(client):
    User = get_user_model()
    user = User.objects.create_user(username="reader", email="reader@example.com")
    client.force_login(user)
    resp = client.get(
        "/reading/2026-06-21/?lat=37.77&lon=-122.42&house_system=whole_sign&spread=daily"
    )
    assert resp.status_code == 200
    assert "Save to my history" in resp.content.decode()
    assert not ReadingHistory.objects.filter(user=user).exists()


@pytest.mark.django_db
def test_canonical_reading_shows_saved_state_when_preview_matches(client):
    User = get_user_model()
    user = User.objects.create_user(username="reader", email="reader@example.com")
    client.force_login(user)
    url = (
        "/reading/2026-06-21/?lat=37.77&lon=-122.42"
        "&house_system=whole_sign&spread=daily"
    )
    preview = client.get(url)
    assert preview.status_code == 200
    ReadingHistory.objects.create(
        user=user,
        date=date(2026, 6, 21),
        reading_data=preview.context["reading"],
    )

    resp = client.get(url)
    html = resp.content.decode()
    assert "This reading is saved in your history" in html
    assert "View saved reading" in html
    assert "Save to my history" not in html


@pytest.mark.django_db
def test_canonical_reading_offers_replace_for_different_saved_reading(client):
    User = get_user_model()
    user = User.objects.create_user(username="reader", email="reader@example.com")
    client.force_login(user)
    url = (
        "/reading/2026-06-21/?lat=37.77&lon=-122.42"
        "&house_system=whole_sign&spread=daily"
    )
    preview = client.get(url)
    saved_data = dict(preview.context["reading"])
    saved_data["seed"] = 999
    ReadingHistory.objects.create(
        user=user,
        date=date(2026, 6, 21),
        reading_data=saved_data,
    )

    resp = client.get(url)
    html = resp.content.decode()
    assert "Saved reading differs" in html
    assert "Replace saved reading" in html
    assert "View saved reading" in html


@pytest.mark.django_db
def test_saving_same_date_replaces_existing_reading(client):
    User = get_user_model()
    user = User.objects.create_user(username="reader", email="reader@example.com")
    client.force_login(user)

    client.post("/reading/save/", _valid_post_data())
    client.post(
        "/reading/save/",
        {**_valid_post_data(), "spread": "three_card"},
    )
    histories = ReadingHistory.objects.filter(user=user, date=date(2026, 6, 21))
    assert histories.count() == 1
    assert histories.first().reading_data["spread"]["name"] == "Three Card Spread"


@pytest.mark.django_db
def test_saved_reading_detail_is_owner_only(client):
    User = get_user_model()
    owner = User.objects.create_user(username="owner", email="owner@example.com")
    other = User.objects.create_user(username="other", email="other@example.com")
    history = ReadingHistory.objects.create(
        user=owner, date=date(2026, 6, 21), reading_data={"seed": 1, "positions": []}
    )
    client.force_login(other)
    assert client.get(f"/accounts/readings/{history.id}/").status_code == 404


@pytest.mark.django_db
def test_canonical_reading_rejects_invalid_date(client):
    assert client.get("/reading/not-a-date/").status_code == 404


@pytest.mark.django_db
def test_reading_form_redirects_to_saved_reading_for_day(client):
    User = get_user_model()
    user = User.objects.create_user(username="reader", email="reader@example.com")
    history = ReadingHistory.objects.create(
        user=user,
        date=date.today(),
        reading_data={"seed": 1, "positions": []},
    )
    client.force_login(user)
    resp = client.get("/reading/")
    assert resp.status_code == 302
    assert resp["Location"] == f"/accounts/readings/{history.id}/"


@pytest.mark.django_db
def test_reading_form_redirects_to_saved_reading_for_requested_date(client):
    User = get_user_model()
    user = User.objects.create_user(username="reader", email="reader@example.com")
    history = ReadingHistory.objects.create(
        user=user,
        date=date(2026, 6, 21),
        reading_data={"seed": 1, "positions": []},
    )
    client.force_login(user)
    resp = client.get("/reading/?date=2026-06-21")
    assert resp.status_code == 302
    assert resp["Location"] == f"/accounts/readings/{history.id}/"


@pytest.mark.django_db
def test_reading_form_opens_when_no_saved_reading_for_day(client):
    User = get_user_model()
    user = User.objects.create_user(username="reader", email="reader@example.com")
    client.force_login(user)
    resp = client.get("/reading/")
    assert resp.status_code == 200
    assert "Preview a Reading" in resp.content.decode()


@pytest.mark.django_db
def test_reading_form_new_bypasses_saved_reading_redirect(client):
    User = get_user_model()
    user = User.objects.create_user(username="reader", email="reader@example.com")
    ReadingHistory.objects.create(
        user=user,
        date=date.today(),
        reading_data={"seed": 1, "positions": []},
    )
    client.force_login(user)
    resp = client.get("/reading/?new=1")
    assert resp.status_code == 200
    assert "Preview a Reading" in resp.content.decode()


@pytest.mark.django_db
def test_reading_form_natal_bypasses_saved_reading_redirect(client):
    User = get_user_model()
    user = User.objects.create_user(username="reader", email="reader@example.com")
    ReadingHistory.objects.create(
        user=user,
        date=date.today(),
        reading_data={"seed": 1, "positions": []},
    )
    client.force_login(user)
    resp = client.get("/reading/?natal=1")
    assert resp.status_code == 200
    assert 'collapse-arrow bg-base-300" open' in resp.content.decode()


@pytest.mark.django_db
def test_natal_landing_link_opens_natal_mode(client):
    resp = client.get("/reading/?natal=1")
    assert resp.status_code == 200
    assert 'collapse-arrow bg-base-300" open' in resp.content.decode()


@pytest.mark.django_db
def test_canonical_reading_renders_card_art(client):
    resp = client.get(
        "/reading/2026-06-21/?lat=37.77&lon=-122.42&house_system=whole_sign&spread=three_card"
    )
    assert resp.status_code == 200
    html = resp.content.decode()
    assert html.count('class="tarot-card-art') == 3
    sources = re.findall(
        r'<img src="(/static/img/tarot/rider-waite/[a-z0-9_]+\.webp)"', html
    )
    assert len(sources) == 3
    slugs = {path.rsplit("/", 1)[-1].removesuffix(".webp") for path in sources}
    assert slugs <= {card.slug for card in DECK}
    assert len(slugs) == 3


@pytest.mark.django_db
def test_canonical_reading_marks_reversed_card_art(client):
    resp = client.get(
        "/reading/2026-06-21/?lat=37.77&lon=-122.42&house_system=whole_sign"
        "&spread=three_card&reversed=on"
    )
    assert resp.status_code == 200
    html = resp.content.decode()
    assert html.count('class="tarot-card-art') == 3
    assert html.count("tarot-card-art--reversed") == 1
    assert "(reversed)" in html


@pytest.mark.django_db
def test_saved_reading_detail_renders_card_art(client):
    User = get_user_model()
    user = User.objects.create_user(username="reader", email="reader@example.com")
    client.force_login(user)
    resp = client.post("/reading/save/", {**_valid_post_data(), "spread": "three_card"})
    detail = client.get(resp["Location"])
    assert detail.status_code == 200
    assert detail.content.decode().count('class="tarot-card-art') == 3


@pytest.mark.django_db
def test_api_reading_includes_card_image_url(client, monkeypatch):
    monkeypatch.delenv("ORBPONDERING_API_KEY", raising=False)
    resp = client.post(
        "/api/reading/",
        {
            "date": "2026-06-21",
            "lat": 37.77,
            "lon": -122.42,
            "house_system": "whole_sign",
            "spread": "three_card",
        },
        content_type="application/json",
        HTTP_X_API_KEY="dev-key",
    )
    assert resp.status_code == 200
    positions = resp.json()["reading"]["positions"]
    assert len(positions) == 3
    for position in positions:
        card = position["card"]
        expected_slug = card_slug(card["name"])
        assert card["image_url"] == (
            f"http://testserver/static/img/tarot/rider-waite/{expected_slug}.webp"
        )


@pytest.mark.django_db
def test_canonical_reading_renders_source_footnotes(client):
    resp = client.get(
        "/reading/2026-06-21/?lat=37.77&lon=-122.42&house_system=whole_sign&spread=three_card"
    )
    assert resp.status_code == 200
    html = resp.content.decode()
    markers = re.findall(
        r'<sup class="source-marker"><a href="(/sources/#[a-z0-9_]+)"[^>]*>\d+</a></sup>',
        html,
    )
    assert markers
    assert "/sources/#waite_pictorial_key" in markers
    assert "/sources/#orbpondering_original" in markers
    assert "/sources/#jpl_de440" in markers


@pytest.mark.django_db
def test_canonical_reading_cards_use_info_popover_for_sources(client):
    resp = client.get(
        "/reading/2026-06-21/?lat=37.77&lon=-122.42&house_system=whole_sign&spread=three_card"
    )
    assert resp.status_code == 200
    html = resp.content.decode()
    assert html.count('class="card-sources__toggle"') == 3
    assert html.count('class="card-sources__popover"') == 3
    assert "Sources" in html
    assert 'href="/sources/#waite_pictorial_key"' in html


@pytest.mark.django_db
def test_saved_reading_detail_keeps_source_footnotes(client):
    User = get_user_model()
    user = User.objects.create_user(username="reader", email="reader@example.com")
    client.force_login(user)
    resp = client.post("/reading/", _valid_post_data())
    detail = client.get(resp["Location"])
    html = detail.content.decode()
    assert 'class="source-marker"' in html
    assert 'href="/sources/#waite_pictorial_key"' in html


@pytest.mark.django_db
def test_canonical_reading_shows_decan_house_resonance(client):
    resp = client.get(
        "/reading/2026-06-21/?lat=37.77&lon=-122.42"
        "&house_system=whole_sign&spread=three_card"
    )
    assert resp.status_code == 200
    html = resp.content.decode()
    positions = resp.context["reading"]["positions"]
    resonant = [p for p in positions if p.get("resonance")]
    assert resonant
    for position in resonant:
        resonance = position["resonance"]
        assert (
            f"{resonance['planet_symbol']} {resonance['planet_name']} in "
            f"{resonance['sign_symbol']} {resonance['sign']}" in html
        )
        assert (
            f"decan {resonance['decan_start']}–{resonance['decan_end']}°" in html
        )
        assert f"Falls in House {resonance['house_number']}" in html
    assert "How card houses are derived" in html
    assert "Home, family, roots, private life" not in html


def test_build_reading_context_exposes_resonance():
    from orbpondering.cards import DECK
    from orbpondering.constants import HouseSystem
    from orbpondering.draw import tarot_draw_for_date

    from orbpondering_web.frontend.views import _build_reading_context

    reading = tarot_draw_for_date(
        date(2026, 6, 21),
        37.77,
        -122.42,
        HouseSystem.WHOLE_SIGN,
        "three_card",
    )
    positions = _build_reading_context(reading)["reading"]["positions"]
    by_name = {card.name: card for card in DECK}
    resonant = [p for p in positions if p.get("resonance")]
    assert resonant
    for position in positions:
        card = by_name[position["card"]["name"]]
        if card.decan_range is None:
            assert "resonance" not in position
            assert position["house_number"] is None
            continue
        resonance = position["resonance"]
        assert resonance["planet"] == card.planet
        assert resonance["sign"] == card.sign.full_name
        assert (resonance["decan_start"], resonance["decan_end"]) == card.decan_range
        assert resonance["house_number"] == position["house_number"]
        assert resonance["planet_name"] and resonance["planet_symbol"]
        assert resonance["sign_symbol"]
