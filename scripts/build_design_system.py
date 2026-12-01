"""Generate static inspectable design-system documentation from tokens/design-tokens.json."""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TOKENS_PATH = ROOT / "tokens" / "design-tokens.json"
OUT_PATH = ROOT / "docs" / "design-system" / "index.html"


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
            raise KeyError(val)
        return _resolve(cur, root)
    return val


def render_html(tokens: dict[str, Any]) -> str:
    night_sem = {k: _resolve(v, tokens) for k, v in tokens["semantic"]["night"].items()}
    day_sem = {k: _resolve(v, tokens) for k, v in tokens["semantic"]["day"].items()}

    def _rows(mapping: dict[str, str], prefix: str) -> str:
        items = []
        for k, v in mapping.items():
            swatch = (
                f'<span class="swatch" style="background:{html.escape(v)}"></span>'
                if str(v).startswith("#")
                else ""
            )
            items.append(
                f"<tr><td><code>{html.escape(prefix + k)}</code></td>"
                f"<td>{swatch}<code>{html.escape(str(v))}</code></td></tr>"
            )
        return "\n".join(items)

    return f"""<!DOCTYPE html>
<html lang="en" dir="ltr" data-theme="night">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Gozare (گزاره) Design System v{html.escape(tokens["version"])}</title>
  <style>
    :root {{
      --bg: {night_sem["surface.canvas"]};
      --surface: {night_sem["surface.default"]};
      --elevated: {night_sem["surface.elevated"]};
      --border: {night_sem["border.hairline"]};
      --text: {night_sem["text.primary"]};
      --muted: {night_sem["text.muted"]};
      --primary: {night_sem["action.primary"]};
      --accent: {night_sem["action.accent"]};
      --danger: {night_sem["action.danger"]};
      --on-primary: {night_sem["text.on_primary"]};
    }}
    html[data-theme="day"] {{
      --bg: {day_sem["surface.canvas"]};
      --surface: {day_sem["surface.default"]};
      --elevated: {day_sem["surface.elevated"]};
      --border: {day_sem["border.hairline"]};
      --text: {day_sem["text.primary"]};
      --muted: {day_sem["text.muted"]};
      --primary: {day_sem["action.primary"]};
      --accent: {day_sem["action.accent"]};
      --danger: {day_sem["action.danger"]};
      --on-primary: {day_sem["text.on_primary"]};
    }}
    body {{
      background: var(--bg);
      color: var(--text);
      font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
      max-width: 1120px;
      margin-inline: auto;
      padding: 32px 20px;
      line-height: 1.6;
    }}
    header {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      padding-block-end: 16px;
      border-block-end: 1px solid var(--border);
      margin-block-end: 24px;
    }}
    .controls {{ display: flex; gap: 8px; }}
    .btn {{
      padding: 8px 14px;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      cursor: pointer;
      font-weight: 600;
    }}
    .btn-primary {{
      background: var(--primary);
      color: var(--on-primary);
      border-color: transparent;
    }}
    .btn-danger {{
      background: var(--danger);
      color: var(--on-primary);
      border-color: transparent;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
      gap: 16px;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px;
    }}
    .citation {{
      background: var(--elevated);
      border-inline-start: 3px solid var(--accent);
      border-radius: 6px;
      padding: 12px;
    }}
    .badge {{
      display: inline-block;
      padding: 3px 8px;
      border-radius: 6px;
      border: 1px solid var(--border);
      font-family: monospace;
      font-size: 12px;
      font-weight: 600;
    }}
    .empty {{
      border: 1px dashed var(--border);
      border-radius: 10px;
      padding: 24px;
      text-align: center;
      color: var(--muted);
    }}
    table {{ width: 100%; border-collapse: collapse; margin-block-start: 12px; }}
    th, td {{ text-align: start; padding: 8px; border-block-end: 1px solid var(--border); }}
    .swatch {{
      display: inline-block;
      width: 14px;
      height: 14px;
      border-radius: 3px;
      border: 1px solid var(--border);
      vertical-align: middle;
      margin-inline-end: 8px;
    }}
  </style>
</head>
<body>
  <header>
    <div>
      <h1>Gozare (گزاره) Design System v{html.escape(tokens["version"])}</h1>
      <p style="color:var(--muted);margin:0">
        Three-tier token reference &amp; 6 component contracts
      </p>
    </div>
    <div class="controls">
      <button
        class="btn"
        onclick="document.documentElement.dataset.theme =
          document.documentElement.dataset.theme === 'night' ? 'day' : 'night'">
        Toggle Night/Day
      </button>
      <button
        class="btn"
        onclick="document.documentElement.dir =
          document.documentElement.dir === 'ltr' ? 'rtl' : 'ltr'">
        Toggle LTR/RTL
      </button>
    </div>
  </header>

  <section>
    <h2>Component Contracts</h2>
    <div class="grid">
      <div class="card">
        <h3>1. Button (<code>.gz-btn</code>)</h3>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn btn-primary">Primary</button>
          <button class="btn">Secondary</button>
          <button class="btn btn-danger">Danger</button>
          <button class="btn" disabled style="opacity:0.6">Disabled</button>
        </div>
      </div>
      <div class="card">
        <h3>2. Badge (<code>.gz-badge</code>)</h3>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <span class="badge" style="color:var(--accent)">ready</span>
          <span class="badge">pending</span>
          <span class="badge" style="color:var(--danger)">failed</span>
        </div>
      </div>
      <div class="card">
        <h3>3. Citation Block (<code>.gz-citation</code>)</h3>
        <div class="citation">
          <div style="font-size:12px;color:var(--muted)">
            <strong>[C1]</strong> Gozare Guide · #0 · score=0.94
          </div>
          <p style="margin:6px 0 0">
            Hybrid retrieval combines pgvector HNSW and tsvector GIN via RRF.
          </p>
        </div>
      </div>
      <div class="card">
        <h3>4. Chunk Card (<code>.gz-chunk-card</code>)</h3>
        <div class="card" style="background:var(--elevated)">
          <div style="font-family:monospace;font-size:12px;color:var(--muted)">
            chunk #0 · 0..420 · 64 tokens
          </div>
          <p style="margin:6px 0 0">Normalized bilingual passage content.</p>
        </div>
      </div>
      <div class="card">
        <h3>5. Empty State (<code>.gz-empty-state</code>)</h3>
        <div class="empty">No supporting citations found in indexed documents.</div>
      </div>
      <div class="card">
        <h3>6. Loading State (<code>.gz-loading-state</code>)</h3>
        <div
          class="card"
          style="background:var(--elevated);color:var(--muted)"
          role="status"
          aria-live="polite">
          Retrieving &amp; reranking candidate passages...
        </div>
      </div>
    </div>
  </section>

  <section style="margin-block-start:32px">
    <h2>Semantic Tokens (Night vs Day)</h2>
    <div class="grid">
      <div class="card">
        <h3>Night — Arcane Archive</h3>
        <table><tbody>{_rows(night_sem, "semantic.night.")}</tbody></table>
      </div>
      <div class="card">
        <h3>Day — Morning Archive</h3>
        <table><tbody>{_rows(day_sem, "semantic.day.")}</tbody></table>
      </div>
    </div>
  </section>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Verify generated HTML is up-to-date.")
    args = parser.parse_args()

    tokens = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))
    rendered = render_html(tokens)

    if args.check:
        if not OUT_PATH.is_file() or OUT_PATH.read_text(encoding="utf-8") != rendered:
            print(f"ERROR: {OUT_PATH} is out of date. Run python scripts/build_design_system.py")
            return 1
        print("Design system docs are up-to-date.")
        return 0

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(rendered, encoding="utf-8")
    print(f"Generated {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
