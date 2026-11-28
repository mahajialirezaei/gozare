"""TDD integration tests for Admin dynamic Day/Night theming, CSS variables, and static assets."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from django.conf import settings
from django.contrib.staticfiles import finders
from django.urls import reverse
from rest_framework.test import APIClient

from core.config_loader import load_themes


@pytest.mark.integration
@pytest.mark.django_db
def test_themes_api_and_admin_theme_switcher(
    api_client: APIClient,
    admin_client: Any,
) -> None:
    themes = load_themes()

    api_resp = api_client.get("/api/themes/")
    assert api_resp.status_code == 200
    body = api_resp.json()
    assert body["default"] == "night"
    assert {item["id"] for item in body["themes"]} >= {"night", "day"}

    switch_url = reverse("admin-set-theme")
    admin_index = reverse("admin:index")

    # Switch to Day ("Morning Archive")
    resp_day = admin_client.post(
        switch_url,
        data={"theme": "day", "next": admin_index},
        follow=True,
    )
    assert resp_day.status_code == 200
    html_day = resp_day.content.decode("utf-8")
    assert f"--gz-base: {themes['day']['colors']['base']};" in html_day
    assert f"--gz-primary: {themes['day']['colors']['primary']};" in html_day
    assert "logo-mark.svg" in html_day

    # Unknown theme ID falls back to default ("night")
    resp_unknown = admin_client.post(
        switch_url,
        data={"theme": "nonexistent-theme", "next": admin_index},
        follow=True,
    )
    assert resp_unknown.status_code == 200
    html_night = resp_unknown.content.decode("utf-8")
    assert f"--gz-base: {themes['night']['colors']['base']};" in html_night


@pytest.mark.integration
def test_admin_templates_avoid_hardcoded_hex_and_emojis() -> None:
    base_dir = Path(settings.BASE_DIR)
    templates_dir = base_dir / "templates" / "admin"
    hex_re = re.compile(r"#[0-9a-fA-F]{3,8}\b")

    for html_file in templates_dir.rglob("*.html"):
        content = html_file.read_text(encoding="utf-8")
        assert not hex_re.search(content), f"Hardcoded hex color found in {html_file}"
        for emoji in ("🌙", "☀️", "✨", "🚀", "📄", "🔍"):
            assert emoji not in content, f"Emoji {emoji!r} found in {html_file}"


@pytest.mark.integration
def test_static_assets_fonts_and_logos_resolve() -> None:
    expected_assets = [
        "fonts/Pelak-Regular.woff2",
        "fonts/Pelak-Bold.woff2",
        "fonts/JetBrainsMono-Regular.woff2",
        "logo-mark.svg",
        "logo-gozare.svg",
        "admin/css/gozare_theme.css",
    ]
    for asset in expected_assets:
        assert finders.find(asset) is not None, f"Static asset not found: {asset}"

    css_path = Path(finders.find("admin/css/gozare_theme.css"))
    css_text = css_path.read_text(encoding="utf-8")
    assert "@font-face" in css_text
    assert "Pelak" in css_text
    assert "JetBrains Mono" in css_text
    assert "Material Symbols Outlined" in css_text
    assert "prefers-reduced-motion" in css_text
