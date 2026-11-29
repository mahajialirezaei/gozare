# Implementation Plan: Support Language Switching via `lang` Query Parameter in API Requests

**Branch**: `005-lang-query-param-switching` | **Date**: 2026-11-29 | **Spec**: [spec.md](file:///c:/Users/Mohammad/.antigravity-profiles/Farhad/home/Desktop/gozare/specs/005-lang-query-param-switching/spec.md)

**Input**: Feature specification from `/specs/005-lang-query-param-switching/spec.md`

## Summary

Add middleware or DRF/Django request handling so `?lang=fa` or `?lang=en` query parameters activate the requested language for API responses (error messages, localized fields, etc.), while falling back gracefully to `Accept-Language` or default settings when omitted or invalid.

## Technical Context

**Language/Version**: Python 3.11+ / Django 5.x  
**Primary Dependencies**: Django REST Framework, `django.utils.translation`  
**Storage**: N/A  
**Testing**: `pytest` (`pytest-django`)  
**Target Platform**: Linux / Windows server  
**Project Type**: Web API (Django REST Framework)  
**Performance Goals**: Negligible overhead (<1ms per request)  
**Constraints**: Must only activate supported languages (`fa`, `en`)  
**Scale/Scope**: Middleware / API base view + i18n API tests

## Constitution Check

- **Principle IV (Bilingual Support)**: Ensures API consumers can explicitly select `fa` or `en` via `?lang=`.

## Project Structure

### Documentation (this feature)

```text
specs/005-lang-query-param-switching/
├── spec.md
├── plan.md
└── tasks.md
```

### Source Code (repository root)

```text
gozare/middleware.py (or settings.py)
tests/
```
