"""Tests for the content graph loader and coverage checks."""

from dataclasses import replace

from orbpondering.content import check_coverage, load_pack


def test_core_pack_loads():
    pack = load_pack()
    assert pack.name == "core"
    assert "the_fool" in pack.cards
    assert pack.cards["the_fool"].upright
    assert pack.cards["the_fool"].reversed
    assert pack.cards["the_fool"].sources
    assert "sun" in pack.planets
    assert 1 in pack.houses
    assert "Tarot of the Day" in pack.spread_positions
    assert pack.spread_positions_source == "orbpondering_original"
    assert len(pack.cards) == 78
    assert "jpl_de440" in pack.sources
    assert pack.sources["jpl_de440"].license
    assert pack.sources["golden_dawn_book_t"].used_for
    assert "orbpondering_original" in pack.sources
    assert "project" not in pack.sources


def test_core_pack_coverage_is_complete():
    pack = load_pack()
    assert check_coverage(pack) == []


def test_coverage_reports_missing_card():
    pack = load_pack()
    pack.manifest["required"]["cards"].append("missing_card")
    issues = check_coverage(pack)
    assert any(
        issue.kind == "card" and issue.key == "missing_card" for issue in issues
    )


def test_coverage_rejects_ai_generated_source():
    pack = load_pack()
    pack.cards["the_fool"] = replace(
        pack.cards["the_fool"], sources=("ai_generated",)
    )
    issues = check_coverage(pack)
    assert any(
        issue.kind == "card" and "AI-generated" in issue.message
        for issue in issues
    )


def test_coverage_requires_card_source():
    pack = load_pack()
    pack.cards["the_fool"] = replace(pack.cards["the_fool"], sources=())
    issues = check_coverage(pack)
    assert any(
        issue.kind == "card" and issue.key == "the_fool" for issue in issues
    )


def test_coverage_rejects_project_placeholder():
    pack = load_pack()
    pack.cards["the_fool"] = replace(
        pack.cards["the_fool"], sources=("project",)
    )
    issues = check_coverage(pack)
    assert any(
        issue.kind == "card" and "project" in issue.message
        for issue in issues
    )


def test_coverage_reports_missing_spread_position():
    pack = load_pack()
    pack.manifest["required"]["spread_positions"].append("Celtic Cross:Missing")
    issues = check_coverage(pack)
    assert any(
        issue.kind == "spread_position"
        and issue.key == "Celtic Cross:Missing"
        for issue in issues
    )


def test_coverage_reports_missing_source():
    pack = load_pack()
    pack.manifest["required"]["sources"].append("missing_source")
    issues = check_coverage(pack)
    assert any(
        issue.kind == "source" and issue.key == "missing_source"
        for issue in issues
    )
