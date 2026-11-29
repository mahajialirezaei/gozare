---
description: "Task list for supporting lang query parameter switching in API requests"
---

# Tasks: Support Language Switching via `lang` Query Parameter in API Requests

**Input**: Design documents from `/specs/005-lang-query-param-switching/`
**Prerequisites**: `plan.md`, `spec.md`

## Phase 1: Tests

- [ ] T001 Add API tests verifying `?lang=fa` and `?lang=en` switch response language and invalid `?lang=xx` falls back safely in `tests/`

## Phase 2: Implementation

- [ ] T002 Implement `QueryParamLocaleMiddleware` (or update locale middleware) to activate `request.GET.get('lang')` when in `settings.LANGUAGES`
- [ ] T003 Register middleware in `settings.py`
- [ ] T004 Run `pytest` and verify all language-switching tests pass
