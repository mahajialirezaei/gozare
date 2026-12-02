"""CI token linter: 3-tier schema, WCAG AA contrast, zero raw hexes, logical CSS."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TOKENS_PATH = ROOT / "tokens" / "design-tokens.json"

HEX_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b")
PHYSICAL_CSS_RE = re.compile(
    r"\b(?:margin-left|margin-right|padding-left|padding-right|border-left|border-right)\s*:"
)


def _hex_to_rgb(hex_str: str) -> tuple[float, float, float]:
    h = hex_str.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    return r, g, b


def _rel_luminance(hex_str: str) -> float:
    def _lin(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = _hex_to_rgb(hex_str)
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast_ratio(fg: str, bg: str) -> float:
    l1 = _rel_luminance(fg)
    l2 = _rel_luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _resolve(val: Any, root: dict[str, Any]) -> Any:
    if isinstance(val, str) and val.startswith("{") and val.endswith("}"):
        parts = val[1:-1].split(".")
        cur: Any = root
        for idx, part in enumerate(parts):
            if isinstance(cur, dict):
                remainder = ".".join(parts[idx:])
                if remainder in cur:
                    return _resolve(cur[remainder], root)
                if part in cur:
                    cur = cur[part]
                    continue
            raise ValueError(f"Unresolved token reference: {val}")
        return _resolve(cur, root)
    return val


def main() -> int:
    errors: list[str] = []
    if not TOKENS_PATH.is_file():
        print(f"ERROR: Missing {TOKENS_PATH}")
        return 1

    tokens = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))
    for key in ("version", "primitive", "semantic", "component"):
        if key not in tokens:
            errors.append(f"design-tokens.json missing top-level key: {key}")

    # 1. Resolve all semantic & component references and check WCAG AA contrast
    for mode in ("night", "day"):
        sem_raw = tokens.get("semantic", {}).get(mode, {})
        sem = {k: str(_resolve(v, tokens)) for k, v in sem_raw.items()}
        for _k, v in tokens.get("component", {}).get(mode, {}).items():
            _resolve(v, tokens)

        pairs = [
            ("text.primary", "surface.canvas", 4.5),
            ("text.primary", "surface.default", 4.5),
            ("text.muted", "surface.default", 4.5),
            ("action.primary", "surface.default", 4.5),
            ("action.accent", "surface.default", 4.5),
            ("status.ready.fg", "status.ready.bg", 4.5),
            ("status.processing.fg", "status.processing.bg", 4.5),
            ("status.failed.fg", "status.failed.bg", 4.5),
        ]
        for fg_key, bg_key, min_ratio in pairs:
            fg = sem.get(fg_key, "")
            bg = sem.get(bg_key, "")
            if fg.startswith("#") and bg.startswith("#"):
                ratio = contrast_ratio(fg, bg)
                if ratio < min_ratio:
                    errors.append(
                        f"WCAG AA failure [{mode}] {fg_key} ({fg}) on {bg_key} ({bg}): "
                        f"{ratio:.2f}:1 < {min_ratio}:1"
                    )

    # 2. Check zero hardcoded hexes in CSS & Django templates
    css_file = ROOT / "static" / "admin" / "css" / "gozare_theme.css"
    if css_file.is_file():
        css_text = css_file.read_text(encoding="utf-8")
        if HEX_RE.search(css_text):
            errors.append(f"Hardcoded hex literal found in {css_file.relative_to(ROOT)}")
        if PHYSICAL_CSS_RE.search(css_text):
            errors.append(
                f"Physical directional CSS property found in {css_file.relative_to(ROOT)}"
            )

    for tpl in (ROOT / "templates").rglob("*.html"):
        tpl_text = tpl.read_text(encoding="utf-8")
        if HEX_RE.search(tpl_text):
            errors.append(f"Hardcoded hex literal found in {tpl.relative_to(ROOT)}")

    if errors:
        for err in errors:
            print(f"TOKEN-LINT ERROR: {err}")
        return 1

    print("Token lint passed: 3-tier schema, WCAG AA contrast, zero raw hexes, logical CSS.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
