"""TDD unit tests for themes/night.json and themes/day.json schema & DESIGN.md compliance."""

from __future__ import annotations

import pytest

from core.config_loader import load_themes


@pytest.mark.unit
def test_night_and_day_themes_match_design_contract() -> None:
    themes = load_themes()
    assert set(themes.keys()) >= {"night", "day"}

    night = themes["night"]
    day = themes["day"]

    assert night["mode"] == "dark"
    assert day["mode"] == "light"

    required_colors = {
        "base",
        "surface",
        "surface_alt",
        "border",
        "primary",
        "accent",
        "highlight",
        "text",
        "text_muted",
        "danger",
    }
    assert required_colors <= set(night["colors"].keys())
    assert required_colors <= set(day["colors"].keys())

    # Exact DESIGN.md palette checks
    assert night["colors"]["base"] == "#0B1026"
    assert night["colors"]["primary"] == "#6C5CE7"
    assert night["colors"]["accent"] == "#00D9C0"
    assert night["colors"]["highlight"] == "#F4B942"

    assert day["colors"]["base"] == "#FAF9F6"
    assert day["colors"]["primary"] == "#5A4FCF"
    assert day["colors"]["accent"] == "#00A896"
    assert day["colors"]["highlight"] == "#E6A817"

    # Self-hosted font tokens
    for theme in (night, day):
        fonts = theme["fonts"]
        assert "Pelak" in fonts["sans"]
        assert "JetBrains Mono" in fonts["mono"]
        assert "Material Symbols Outlined" in fonts["icon"]
        assert "spacing" in theme and "radius" in theme
        assert theme["spacing"]["space_1"] == "4px"
        assert theme["spacing"]["space_2"] == "8px"
