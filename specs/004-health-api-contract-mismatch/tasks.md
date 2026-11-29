---
description: "Task list for fixing Health API response shape to match OpenAPI contract"
---

# Tasks: Fix Health API Response Shape to Match OpenAPI Contract

**Input**: Design documents from `/specs/004-health-api-contract-mismatch/`
**Prerequisites**: `plan.md`, `spec.md`

## Phase 1: Tests (User Story 1 - P1)

- [ ] T001 [US1] Add/update API contract test for `GET /api/health/` asserting keys `status`, `database`, `active_services` (and `version` if documented) in `tests/`

## Phase 2: Implementation (User Story 1 & 2)

- [ ] T002 [US1] Update `HealthSerializer` in `qa/serializers.py` to define `status`, `database`, `active_services` (and `version` if retained)
- [ ] T003 [US1] Update `HealthAPIView` in `qa/views.py` to return `database` and `active_services` instead of `db` and `services`
- [ ] T004 [US2] Run `python manage.py spectacular --validate` and verify 0 schema errors
- [ ] T005 [US1] Run `pytest` and verify all health API tests pass
