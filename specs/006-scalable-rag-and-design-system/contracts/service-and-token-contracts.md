# Phase 1 Service & Design-Token Contracts

## 1. `BaseReranker` (`qa/retrieval/base.py`)

```python
class BaseReranker(ABC):
    reranker_name: str = "base"

    @abstractmethod
    def rerank(
        self,
        query: str,
        candidates: list[RetrievedChunk],
        *,
        top_k: int,
    ) -> list[RetrievedChunk]:
        """Rescore and order candidate chunks within latency budget."""
```

- Registered under `GOZARE_SERVICES["rerankers"]`:
  - `"heuristic"`: `qa.retrieval.reranker.HeuristicReranker`
  - `"cross_encoder"`: `qa.retrieval.reranker.CrossEncoderReranker`
- Active key configured via `GOZARE_ACTIVE_RERANKER` (env) or `config/rag.json["retrieval"]["reranker"]`.

## 2. `tokens/design-tokens.json` Schema

```json
{
  "version": "2.0.0",
  "primitive": {
    "color": { "indigo": {...}, "teal": {...}, "amber": {...}, "coral": {...}, "slate": {...}, "alabaster": {...} },
    "space": { "1": "4px", "2": "8px", "3": "12px", "4": "16px", "6": "24px", "8": "32px" },
    "radius": { "sm": "6px", "md": "10px", "lg": "14px" },
    "border_width": { "hairline": "1px", "accent": "3px" },
    "font": { "sans": "...", "mono": "...", "icon": "...", "size": {...}, "line_height": {...} },
    "motion": { "duration_fast": "150ms", "easing_standard": "cubic-bezier(0.2, 0, 0, 1)" }
  },
  "semantic": {
    "night": { "surface.canvas": "...", "surface.default": "...", "surface.elevated": "...", "text.primary": "...", "text.muted": "...", ... },
    "day": { ... }
  },
  "component": {
    "night": { "button.primary.bg": "...", "badge.ready.bg": "...", "citation.border": "...", "chunk_card.bg": "...", ... },
    "day": { ... }
  }
}
```

## 3. CSS Component Contracts (`static/admin/css/gozare_theme.css`)

| Component | Root Class | Variants | Required States & ARIA |
| :--- | :--- | :--- | :--- |
| Button | `.gz-btn` | `--primary`, `--secondary`, `--danger` | `:hover`, `:focus-visible`, `:disabled`, `[aria-busy="true"]` |
| Badge | `.gz-badge` | `--ready`, `--processing`, `--pending`, `--failed`, `--lang` | `role="status"` when dynamic |
| Citation Block | `.gz-citation` | default | `border-inline-start`, `.gz-citation__tag`, `.gz-citation__meta` |
| Chunk Card | `.gz-chunk-card` | default | `dir="auto"` content, mono header metadata |
| Empty State | `.gz-empty-state` | default | `aria-hidden="true"` icon, localized title + hint |
| Loading State | `.gz-loading-state` | default | `role="status"`, `aria-live="polite"`, reduced-motion safe |
