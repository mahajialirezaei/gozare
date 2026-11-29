# Feature Specification: Fix Health API Response Shape to Match OpenAPI Contract

**Feature Branch**: `004-health-api-contract-mismatch`

**Created**: 2026-11-29

**Status**: Draft

**Input**: Audit finding — `GET /api/health/` returns `{status, version, db, services}` but the
OpenAPI contract in `specs/001-gozare-doc-qa/contracts/api-openapi.yaml` defines the response as
`{status, database, active_services}`. Field names `db` → `database` and `services` → `active_services`
are mismatched, and the extra `version` field is undocumented.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - API Health Response Matches Published OpenAPI Contract (Priority: P1)

An operator or integration tool calls `GET /api/health/` to check system status.
Any client generated from the OpenAPI spec (`api-openapi.yaml`) or any test validating
the spec will fail because the actual field names differ from the documented ones.

**Why this priority**: API contract mismatches break generated clients, automated monitoring,
and integration tests. This is a data integrity / API reliability issue affecting every consumer
of the health endpoint.

**Independent Test**: Call `GET /api/health/` and assert the JSON keys are exactly
`status`, `database`, and `active_services` (optionally `version` if added to spec).
This test is independent of all other features.

**Acceptance Scenarios**:

1. **Given** the Django server is running, **When** `GET /api/health/` is called,
   **Then** the response JSON contains keys `status`, `database`, and `active_services`
   (not `db` or `services`).
2. **Given** the OpenAPI schema is auto-generated via `drf-spectacular`, **When** the schema
   is validated with `python manage.py spectacular --validate`, **Then** validation passes with 0 errors.
3. **Given** the health endpoint returns `version`, **When** the OpenAPI spec is inspected,
   **Then** `version` is a documented field in the `HealthResponse` schema.

---

### User Story 2 - OpenAPI Spec and Implementation Stay in Sync (Priority: P2)

A developer adds a new field to the health endpoint. The OpenAPI spec must automatically
reflect this change via `drf-spectacular` serializer introspection rather than requiring
manual YAML edits.

**Why this priority**: Manual spec maintenance is error-prone and already caused this bug.
The spec should be generated from the serializer definitions (single source of truth).

**Independent Test**: After the fix, run `python manage.py spectacular --validate`
and confirm it exits 0 with no discrepancies between serializer and spec.

**Acceptance Scenarios**:

1. **Given** `HealthSerializer` defines `status`, `database`, `active_services`, and optionally `version`,
   **When** `python manage.py spectacular --validate --file -` is run,
   **Then** the generated schema contains those exact field names.
2. **Given** a new field is added to `HealthSerializer`, **When** the schema is regenerated,
   **Then** the new field appears in the YAML without any manual edit.

---

### Edge Cases

- What if the `database` field value is not a simple string but a dict (e.g., `{ok: true, latency_ms: 42}`)?
  → The fix must decide on the response shape and document it in the serializer.
- What if the `active_services` field is an empty list? → Must still match the spec (array type, not null).
- What about backward compatibility? → `db` and `services` are undocumented fields; renaming
  them is not a breaking API change since they were never in the spec.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: `GET /api/health/` MUST return a JSON object with field `database` (not `db`)
  containing the database connectivity status.
- **FR-002**: `GET /api/health/` MUST return a JSON object with field `active_services` (not `services`)
  containing the list of registered active service names.
- **FR-003**: The `version` field MUST either be removed from the response or added to the
  OpenAPI spec (`api-openapi.yaml`) with documentation — it MUST NOT be an undocumented field.
- **FR-004**: The `HealthAPIView` serializer class MUST define all response fields explicitly
  so that `drf-spectacular` can generate a correct schema automatically.
- **FR-005**: An automated API test MUST assert the exact field names returned by `GET /api/health/`
  match `{status, database, active_services}` (and optionally `version`).
- **FR-006**: `python manage.py spectacular --validate` MUST exit 0 after the fix.

### Key Entities

- **`qa/views.py` → `HealthAPIView`**: Returns the health response; field names must change.
- **`qa/serializers.py` → `HealthSerializer`** (or equivalent): Must define `database` and
  `active_services` fields matching the OpenAPI contract.
- **`specs/001-gozare-doc-qa/contracts/api-openapi.yaml`**: Either update to include `version`
  or keep as is; `database` and `active_services` naming must be enforced.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: `curl http://127.0.0.1:8000/api/health/` returns JSON with keys
  `status`, `database`, `active_services` confirmed by automated test.
- **SC-002**: `python manage.py spectacular --validate --file NUL` exits 0.
- **SC-003**: The key `db` and `services` do NOT appear in the health response JSON.
- **SC-004**: `pytest` suite passes 100% with the updated health endpoint test.

## Assumptions

- The simplest fix is to rename the view's response dict keys from `db`/`services` to
  `database`/`active_services` and update (or add) a `HealthSerializer` with explicit field names.
- The `version` field may be retained if added to the OpenAPI spec; alternatively it may be dropped.
  Decision: **retain `version`** and add it to the spec as an optional field, since it provides
  useful operational metadata.
- No existing production client depends on the current `db`/`services` field names since they
  were never in the spec and this is an internal project.
