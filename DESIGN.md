# Gozare (گزاره) Design Contract (`DESIGN.md`)

This document is the single source of truth for all visual tokens, typography, spacing, layout constraints, motion rules, and visual assets used in **Gozare (گزاره)** (Django Admin UI, OpenAPI docs branding, and repository SVG diagrams). Every CSS custom property in `static/admin/css/gozare_theme.css`, JSON entry in `themes/*.json`, and SVG asset in `assets/` must trace back to this contract.

---

## 1. Visual Philosophy & Scope

- **Sole UI**: Enhanced Django Admin (`templates/admin/base_site.html`, `templates/admin/qa_console.html`) plus DRF/OpenAPI documentation. No standalone SPA is introduced.
- **Anti-Slop Guardrails**:
  - Zero hardcoded colors, font stacks, or magic spacing pixels inside templates or Python code; all theme tokens load dynamically from `themes/*.json`.
  - No "card soup": separate document chunks, citation lists, and admin sections using spacing and 1px hairline borders (`border` token) rather than heavy drop-shadowed boxes. Elevation is reserved for interactive controls, focus states, and popovers.
  - No emojis as UI icons: use self-hosted `Material Symbols Outlined` or inline SVG (`assets/logo-mark.svg`).
  - Bilingual symmetry: every spacing, alignment, and border rule uses CSS logical properties (`margin-inline`, `padding-inline`, `border-inline-start`) so Persian (`fa`, `dir="rtl"`) and English (`en`, `dir="ltr"`) mirror cleanly.

---

## 2. Color Tokens (`themes/*.json`)

| Token | CSS Variable | Night — *Arcane Archive* (`themes/night.json`) | Day — *Morning Archive* (`themes/day.json`) | Semantic Role |
| :--- | :--- | :--- | :--- | :--- |
| `base` | `--gz-base` | `#0B1026` | `#FAF9F6` | Page canvas background |
| `surface` | `--gz-surface` | `#151A35` | `#FFFFFF` | Header bar, forms, panels, table surfaces |
| `surface_alt` | `--gz-surface-alt` | `#10293A` | `#F3F2EE` | Highlighted grounded panels & active rows |
| `border` | `--gz-border` | `#2D375E` | `#E2E0D8` | 1px hairline dividers & table cell borders |
| `primary` | `--gz-primary` | `#6C5CE7` | `#5A4FCF` | Primary actions, active nav links, focus rings |
| `accent` | `--gz-accent` | `#00D9C0` | `#00A896` | Citations, `ready` badges, retrieval indicators |
| `highlight` | `--gz-highlight` | `#F4B942` | `#E6A817` | Warnings, `processing` badges, grounded star |
| `text` | `--gz-text` | `#F5F3FF` | `#1E1E2F` | Primary foreground copy |
| `text_muted` | `--gz-text-muted` | `#94A3B8` | `#5A5A72` | Secondary labels, timestamps, metadata |
| `danger` | `--gz-danger` | `#FF6B6B` | `#E63946` | Validation errors, `failed` status, delete actions |

---

## 3. Typography System (`assets/fonts/`)

Self-hosted in `assets/fonts/` for offline Docker reproducibility (no external CDN requests):

- **Persian & UI Sans (`--gz-font-sans`)**: `'Pelak', 'Vazirmatn', 'Inter', system-ui, -apple-system, 'Segoe UI', Tahoma, sans-serif` (weights `300`–`900`).
- **Monospace (`--gz-font-mono`)**: `'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace` (weight `400`).
- **Icons (`--gz-font-icon`)**: `'Material Symbols Outlined'` (weight `400`).

### Type Scale

| Role | Size | Line Height | Weight | Usage |
| :--- | :--- | :--- | :--- | :--- |
| `display` | `1.75rem` (`28px`) | `1.3` | `700` | Admin Q&A console title, login hero |
| `h1` | `1.375rem` (`22px`) | `1.35` | `700` | Django Admin page headings |
| `h2` | `1.125rem` (`18px`) | `1.4` | `600` | Section headers, fieldset legends |
| `body` | `0.9375rem` (`15px`) | `1.65` | `400` | Prose, document previews, answers (generous for Persian readability) |
| `small` | `0.8125rem` (`13px`) | `1.5` | `500` | Table metadata, help texts, switcher controls |
| `mono` | `0.8125rem` (`13px`) | `1.55` | `400` | Chunk IDs, `[C1]` citation tags, SHA-256 checksums, JSON logs |

---

## 4. Spacing, Radius & Elevation Scale

Strict `4px` / `8px` grid — zero arbitrary pixel one-offs:

| Token | Value | Usage |
| :--- | :--- | :--- |
| `--gz-space-1` | `4px` | Inline icon-to-label gap, tight badge padding |
| `--gz-space-2` | `8px` | Compact control spacing, switcher pills |
| `--gz-space-3` | `12px` | Form field vertical gaps, table cell padding |
| `--gz-space-4` | `16px` | Default panel padding, section gap |
| `--gz-space-6` | `24px` | Major section separation |
| `--gz-space-8` | `32px` | Page header / workspace breathing room |

- **Border Radius**: `--gz-radius-sm: 6px` (inputs, badges, pills), `--gz-radius-md: 10px` (panels, tables, answer blocks), `--gz-radius-lg: 14px` (brand emblem, login box).
- **Focus Ring**: `2px solid var(--gz-primary)` with `2px` offset for keyboard accessibility.

---

## 5. Responsive & Motion Contract

- **Two-Viewport Verification Gate**: Every Django Admin template (`base_site.html`, `qa_console.html`, changelist/changeform views) must render cleanly without horizontal overflow or clipped header controls at:
  - **Mobile (`375px`)**: Header brand mark + language/theme switchers wrap gracefully; tables scroll inside a constrained container rather than breaking page width.
  - **Desktop (`1280px`)**: Full horizontal header toolbar, balanced sidebar/content columns, clear citation grids.
- **Reduced Motion**:
  - Subtle hover/theme transitions (`150ms ease`) are wrapped or overridden by `@media (prefers-reduced-motion: reduce) { *, *::before, *::after { transition: none !important; animation: none !important; } }`.

---

## 6. Visual Assets & Declared Visual Intent (`assets/*.svg`)

| Asset | Target Audience | Technical Message | Viewing Context |
| :--- | :--- | :--- | :--- |
| `assets/banner-gozare.svg` | Evaluators, engineers, stakeholders | Gozare (گزاره) is a bilingual FA/EN grounded document Q&A system built on Django Admin, DRF, LangChain, PostgreSQL, and OpenRouter | Top of `README.md` (`1200×300`) |
| `assets/logo-mark.svg` | Admin users, developers | Architectural citation brackets `[ ]` framing passage bars with highlighted chunk and amber index pin | Django Admin header (`32×32`), favicon |
| `assets/logo-gozare.svg` | Readers, presenters | Bilingual brand lockup (`Gozare · گزاره`) | `docs/BRANDING.md`, `README.md`, presentations |
| `assets/system-architecture.svg` | Backend & DevOps reviewers | Layered architecture: Admin/DRF boundary → `core/` config/i18n/registry → `documents/` & `qa/` → PostgreSQL + Docker + CI | `README.md` architecture section (`1200×660`) |
| `assets/user-journey.svg` | Product reviewers & admins | Dual flows: atomic DOCX/text ingestion and grounded retrieval-to-citation answering | `README.md` workflow section (`1200×500`) |
| `assets/rag-pipeline.svg` | ML/RAG engineers | Indexing + question-time hybrid BM25/TF-IDF/embedding retrieval, reranking, grounded prompt, and `QueryLog` | `README.md` RAG deep-dive (`1200×630`) |
| `assets/service-extensibility.svg` | Contributors extending Gozare | Pluggable `ServiceRegistry` contracts (`BaseDocumentParser`, `BaseRetriever`, `BaseLLMProvider`), JSON theming, and TDD CI gates | `README.md` extensibility guide (`1200×490`) |
