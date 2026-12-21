"""Tests for the sky precompute management command."""

from django.core.management import call_command


def test_precompute_sky_command(tmp_path):
    output = tmp_path / "sky.db"
    call_command(
        "precompute_sky",
        "--start",
        "2026-06-21",
        "--end",
        "2026-06-21",
        "--output",
        str(output),
    )
    assert output.exists()
