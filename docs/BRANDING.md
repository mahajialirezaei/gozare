# Brand & Product Identity Guidelines: Gozare (گزاره)

> **Design Token Contract**: All palette hexes, spacing scale (`4px`/`8px`), border radii, type scale, motion rules (`prefers-reduced-motion`), and two-viewport (`375px` / `1280px`) requirements are formally defined in [`DESIGN.md`](../DESIGN.md).

<div align="center">
  <img src="../assets/logo-gozare.svg" alt="Gozare — گزاره logo" />
</div>

## 1. Product Positioning (PM Brief)

- **Name**: **Gozare** (Persian: **گزاره**, meaning *proposition / grounded statement*).
- **Tagline (EN)**: *Grounded bilingual document Q&A, traced to every source.*
- **Tagline (FA)**: *گزاره؛ پاسخ‌های مستند و قابل ردیابی از دل اسناد شما.*
- **Target Users**: Administrators curating Persian and English organizational documents (`.docx` & text), and analysts/API consumers querying knowledge with strict source accountability.
- **Core Product Promise**:
  1. **Zero Hallucination by Design** — Answers come strictly from retrieved chunks with explicit citations or a transparent "not found" response.
  2. **First-Class Bilingual UX** — Native Persian (`fa`, RTL) and English (`en`, LTR) parity in typography, labels, errors, and search normalization.
  3. **Calm Archive Aesthetic** — High-contrast, distraction-free Day (*Morning Archive*) and Night (*Arcane Archive*) admin themes.

## 2. Visual Marks, Diagrams & Declared Visual Intent

| Asset | Role & Viewing Context | Target Audience & Technical Message |
|-------|------------------------|-------------------------------------|
| [`assets/logo-mark.svg`](../assets/logo-mark.svg) | Standalone Icon & Favicon (`32×32` header, `<link rel="icon">`) | Admin users & developers — architectural citation brackets `[ ]` framing passage bars with highlighted chunk and amber index pin |
| [`assets/logo-gozare.svg`](../assets/logo-gozare.svg) | Primary Horizontal Lockup (`360×80`, `BRANDING.md`, `README.md`) | Readers & presenters — bilingual brand lockup (`Gozare · گزاره`) |
| [`assets/banner-gozare.svg`](../assets/banner-gozare.svg) | Repository Hero Banner (`1200×300`, top of `README.md`) | Evaluators & engineers — bilingual grounded document Q&A stack (Django Admin, DRF, LangChain, PostgreSQL, OpenRouter) |
| [`assets/system-architecture.svg`](../assets/system-architecture.svg) | Architecture Diagram (`1200×660`, `README.md`) | Backend & DevOps reviewers — layered Admin/DRF → `core/` → `documents/` & `qa/` → PostgreSQL/Docker/CI |
| [`assets/user-journey.svg`](../assets/user-journey.svg) | Workflow Diagram (`1200×500`, `README.md`) | Product reviewers & admins — atomic ingestion flow + grounded retrieval-to-citation Q&A flow |
| [`assets/rag-pipeline.svg`](../assets/rag-pipeline.svg) | RAG Deep-Dive Diagram (`1200×630`, `README.md`) | ML/RAG engineers — BM25 + TF-IDF + optional embeddings, reranking, grounded prompt, and `QueryLog` |
| [`assets/service-extensibility.svg`](../assets/service-extensibility.svg) | Extensibility Diagram (`1200×490`, `README.md`) | Contributors — `ServiceRegistry` contracts, JSON theming/i18n, and TDD CI/CD gates |

**Logo Rules**:
- Maintain clear padding around the mark equal to at least `25%` of icon width.
- Never stretch, skew, or recolor strokes/pins outside the approved Night/Day tokens in [`DESIGN.md`](../DESIGN.md), and never substitute generic AI sparkle icons.
- SVG banners and diagrams MUST NOT reference external CDN webfont URLs; they declare relative `@font-face` rules pointing strictly to self-hosted `fonts/` (`assets/fonts/`) alongside system fallbacks (`'Vazirmatn'`, `system-ui`, `Tahoma`).

## 3. Typography System (Self-Hosted in `assets/fonts/`)

To guarantee crisp geometric Persian & Latin typography matching our brand visual direction offline inside Docker without external CDN dependencies, all fonts are self-hosted in `assets/fonts/`:

| Role | Font Family | Asset Files (`assets/fonts/`) | Weights |
|------|-------------|-------------------------------|---------|
| **Primary UI & Bilingual Prose (FA/EN)** | `Pelak` | `Pelak-light.woff2` (300), `Pelak-Regular.woff2` (400), `Pelak-Medium.woff2` (500), `Pelak-SemiBold.ttf` (600), `Pelak-Bold.woff2` (700), `Pelak-ExtraBold.ttf` (800), `Pelak-Black.woff2` (900) | `300`–`900` |
| **Monospace (Code, Citations, Chunk IDs, Logs)** | `JetBrains Mono` | `JetBrainsMono-Regular.woff2` | `400` |
| **UI Iconography** | `Material Symbols Outlined` | `material-symbols-outlined.woff2` | `400` |

**Fallback Stacks** (configured in `themes/*.json` — never hardcoded in CSS/HTML):
- Persian/UI: `'Pelak', 'Vazirmatn', 'Inter', system-ui, -apple-system, 'Segoe UI', Tahoma, sans-serif`
- Code/Mono: `'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace`
- Icons: `'Material Symbols Outlined'`

## 4. Color System (Defined in `themes/*.json`)

| Token | Night — *Arcane Archive* (`themes/night.json`) | Day — *Morning Archive* (`themes/day.json`) | Semantic Role |
|-------|-----------------------------------------------|---------------------------------------------|---------------|
| `base` | `#0B1026` | `#FAF9F6` | Page canvas background |
| `surface` | `#151A35` | `#FFFFFF` | Cards, panels, tables, header bar |
| `primary` | `#6C5CE7` | `#5A4FCF` | Primary actions, active links, focus rings |
| `accent` | `#00D9C0` | `#00A896` | Citations, ready status, subtle highlights |
| `highlight` | `#F4B942` | `#E6A817` | Grounded node accent, warnings, badges |
| `text` | `#F5F3FF` | `#1E1E2F` | Primary foreground copy |
| `danger` | `#FF6B6B` | `#E63946` | Errors, failed ingestion, destructive actions |

## 5. Voice & Copy Standards

- **Concise & Direct**: Prefer short action labels (`Upload DOCX`, `بارگذاری فایل DOCX`, `Re-index`, `بازنمایه`).
- **Translatable Only**: Every user-facing string MUST live in `locale/fa/LC_MESSAGES/django.po` and `locale/en/LC_MESSAGES/django.po`.
- **Evidence-First**: Answers and Admin previews always foreground source document titles, chunk indices, and scores.
