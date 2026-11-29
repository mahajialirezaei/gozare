---
description: "Task list for fixing missing Persian translation for Theme label"
---

# Tasks: Fix Missing Persian Translation for "Theme" Label

**Input**: Design documents from `/specs/002-fa-translation-theme-label/`
**Prerequisites**: `plan.md`, `spec.md`

## Phase 1: Tests (User Story 2 - P2)

- [ ] T001 [US2] Add i18n unit test verifying `gettext('Theme') == 'تم'` when `fa` is active and `'Theme'` when `en` is active in `tests/test_i18n.py` (or existing i18n test module)

## Phase 2: Implementation (User Story 1 - P1)

- [ ] T002 [US1] Add `msgid "Theme"` / `msgstr "تم"` entry to `locale/fa/LC_MESSAGES/django.po`
- [ ] T003 [US1] Run `python manage.py compilemessages` to regenerate `locale/fa/LC_MESSAGES/django.mo`
- [ ] T004 [US1] Run `pytest` and verify all i18n tests pass
