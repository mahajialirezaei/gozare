# Implementation Plan: Fix Health API Response Shape to Match OpenAPI Contract

**Branch**: `004-health-api-contract-mismatch` | **Date**: 2026-11-29 | **Spec**: [spec.md](file:///c:/Users/Mohammad/.antigravity-profiles/Farhad/home/Desktop/gozare/specs/004-health-api-contract-mismatch/spec.md)

**Input**: Feature specification from `/specs/004-health-api-contract-mismatch/spec.md`

## Summary

Update `HealthAPIView` and `HealthSerializer` in `qa/` so `GET /api/health/` returns `{status, database, active_services}` (and document `version` if retained) matching `specs/001-gozare-doc-qa/contracts/api-openapi.yaml`, and validate the schema via `python manage.py spectacular --validate`.

## Technical Context

**Language/Version**: Python 3.11+ / Django 5.x  
**Primary Dependencies**: Django REST Framework, `drf-spectacular`  
**Storage**: N/A  
**Testing**: `pytest` (`pytest-django`)  
**Target Platform**: Linux / Windows server  
**Project Type**: Web API (Django REST Framework)  
**Performance Goals**: <50ms response time  
**Constraints**: Must match `specs/001-gozare-doc-qa/contracts/api-openapi.yaml`  
**Scale/Scope**: `qa/views.py`, `qa/serializers.py`, `tests/`

## Constitution Check

- **API Contract Fidelity**: Ensures `GET /api/health/` matches published OpenAPI contract and `drf-spectacular` schema validation passes with 0 errors.

## Project Structure

### Documentation (this feature)

```text
specs/004-health-api-contract-mismatch/
├── spec.md
├── plan.md
└── tasks.md
```

### Source Code (repository root)

```text
qa/views.py
qa/serializers.py
specs/001-gozare-doc-qa/contracts/api-openapi.yaml
tests/
```
