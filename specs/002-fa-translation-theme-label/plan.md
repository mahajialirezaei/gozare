# Implementation Plan: Fix Missing Persian Translation for "Theme" Label

**Branch**: `002-fa-translation-theme-label` | **Date**: 2026-11-29 | **Spec**: [spec.md](file:///c:/Users/Mohammad/.antigravity-profiles/Farhad/home/Desktop/gozare/specs/002-fa-translation-theme-label/spec.md)

**Input**: Feature specification from `/specs/002-fa-translation-theme-label/spec.md`

## Summary

Add the missing `msgid "Theme"` / `msgstr "تم"` entry to `locale/fa/LC_MESSAGES/django.po`, recompile the binary `.mo` catalog with `python manage.py compilemessages`, and add an automated pytest test verifying `gettext('Theme')` resolves to `"تم"` in the `fa` locale.

## Technical Context

**Language/Version**: Python 3.11+ / Django 5.x  
**Primary Dependencies**: Django i18n (`django.utils.translation`), `gettext` / `msgfmt`  
**Storage**: N/A (PO/MO locale files)  
**Testing**: `pytest` (`pytest-django`)  
**Target Platform**: Linux / Windows server  
**Project Type**: Web application (Django Admin)  
**Performance Goals**: N/A  
**Constraints**: Zero hardcoded display strings (Constitution Principle IV)  
**Scale/Scope**: Single translation entry in `locale/fa/LC_MESSAGES/django.po` + 1 unit test

## Constitution Check

- **Principle IV (Zero hardcoded display strings)**: Directly enforced by this fix.
- **Test-first / Verification**: Automated test will verify `gettext('Theme')` in `fa` and `en` locales.

## Project Structure

### Documentation (this feature)

```text
specs/002-fa-translation-theme-label/
├── spec.md
├── plan.md
└── tasks.md
```

### Source Code (repository root)

```text
locale/fa/LC_MESSAGES/django.po
locale/fa/LC_MESSAGES/django.mo
tests/
```
