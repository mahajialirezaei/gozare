"""CI SVG linter: token-only colors, approved stroke widths, fonts, a11y, no external URLs."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKENS_PATH = ROOT / "tokens" / "design-tokens.json"
ASSETS_DIR = ROOT / "assets"

HEX_RE = re.compile(r"#[0-9a-fA-F]{6}\b")
EXTERNAL_URL_RE = re.compile(r"https?://", re.IGNORECASE)
APPROVED_STROKES = {"1", "1.5", "2", "2.5", "3.2"}


def _allowed_hexes() -> set[str]:
    tokens = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))
    allowed: set[str] = set()
    for group in tokens.get("primitive", {}).get("color", {}).values():
        if isinstance(group, dict):
            for val in group.values():
                if isinstance(val, str) and val.startswith("#"):
                    allowed.add(val.upper())
    return allowed


def lint_svg(path: Path, allowed_hexes: set[str]) -> list[str]:
    errors: list[str] = []
    raw = path.read_text(encoding="utf-8")
    name = path.name

    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        return [f"{name}: XML parse error: {exc}"]

    for attr in ("viewBox", "width", "height", "role", "aria-label"):
        if not root.attrib.get(attr):
            errors.append(f"{name}: missing <svg> attribute '{attr}'")
    if root.attrib.get("role") and root.attrib.get("role") != "img":
        errors.append(f"{name}: role must be 'img'")

    ns = "{http://www.w3.org/2000/svg}"
    if root.find(f"{ns}title") is None and root.find("title") is None:
        errors.append(f"{name}: missing <title> element")
    if root.find(f"{ns}desc") is None and root.find("desc") is None:
        errors.append(f"{name}: missing <desc> element")

    cleaned_for_urls = raw.replace("http://www.w3.org/2000/svg", "").replace(
        "http://www.w3.org/1999/xlink", ""
    )
    if EXTERNAL_URL_RE.search(cleaned_for_urls):
        errors.append(f"{name}: external http(s):// URL is forbidden")

    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag == "image":
            errors.append(f"{name}: raster <image> element is forbidden")
        sw = elem.attrib.get("stroke-width")
        if sw is not None and sw not in APPROVED_STROKES:
            errors.append(
                f"{name}: unapproved stroke-width='{sw}' (allowed: {sorted(APPROVED_STROKES)})"
            )
        if tag == "text":
            ff = elem.attrib.get("font-family", "")
            if "Pelak" not in ff and "JetBrains Mono" not in ff:
                errors.append(
                    f"{name}: <text> missing approved font ('Pelak' or 'JetBrains Mono'): {ff}"
                )

    for match in HEX_RE.findall(raw):
        if match.upper() not in allowed_hexes:
            errors.append(f"{name}: off-token hex color '{match}'")

    return errors


def main() -> int:
    allowed = _allowed_hexes()
    all_errors: list[str] = []
    for svg_file in sorted(ASSETS_DIR.glob("*.svg")):
        all_errors.extend(lint_svg(svg_file, allowed))

    if all_errors:
        for err in sorted(set(all_errors)):
            print(f"SVG-LINT ERROR: {err}")
        return 1

    print("SVG lint passed: all assets/*.svg comply with token, stroke, font, and a11y rules.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
