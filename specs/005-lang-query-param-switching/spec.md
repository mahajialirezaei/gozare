# Feature Specification: Add ?lang= Query Parameter Support for API Language Switching

**Feature Branch**: `005-lang-query-param-switching`

**Created**: 2026-11-29

**Status**: Draft

**Input**: Audit finding — Spec US3 states "switching languages via `Accept-Language` / `?lang=` in
API requests". The `GozareLanguageMiddleware` in `core/middleware.py` only inspects
`HTTP_ACCEPT_LANGUAGE` header and session/cookie, but NOT the `?lang=` query parameter.
API calls with `?lang=fa` or `?lang=en` have no effect unless the session/cookie is already set.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - API Clients Can Set Response Language via ?lang= Parameter (Priority: P1)

An API client (e.g., a mobile app, curl, or integration tool) sends a request to
`POST /api/ask/?lang=fa` without managing cookies or setting an `Accept-Language` header.
The response (error messages, not-found text, citations) must arrive in Persian.

Conversely, `POST /api/ask/?lang=en` must return English responses regardless of session state.

**Why this priority**: Spec US3 explicitly requires `?lang=` support as an API-level language switch.
Without it, stateless API clients have no way to request a specific language in a single request,
making the API non-compliant with its own specification.

**Independent Test**: Can be tested by sending `POST /api/ask/?lang=fa` and
`POST /api/ask/?lang=en` with identical bodies and verifying the error/not-found messages
differ by language. No session or cookie state required.

**Acceptance Scenarios**:

1. **Given** no session cookie and no `Accept-Language` header, **When** `POST /api/ask/?lang=fa`
   is called with a blank question, **Then** the validation error message is in Persian ("این فیلد نمی‌تواند خالی باشد").
2. **Given** no session cookie and no `Accept-Language` header, **When** `POST /api/ask/?lang=en`
   is called with a blank question, **Then** the validation error message is in English ("This field may not be blank").
3. **Given** a session language of `fa`, **When** `POST /api/ask/?lang=en` is called,
   **Then** the response is in English (query param overrides session).
4. **Given** an invalid `?lang=xyz` value, **When** any API endpoint is called,
   **Then** the system falls back to the session/cookie language or the default (`fa`) without error.

---

### User Story 2 - ?lang= Parameter Works Across All API Endpoints (Priority: P2)

Not just `/api/ask/`, but all API endpoints that return translatable messages (validation errors,
health status descriptions, not-found messages) should respect `?lang=`.

**Why this priority**: Consistency — if `?lang=` works for `/api/ask/` but not `/api/documents/`
or `/api/health/`, the API is inconsistent and clients must use different mechanisms per endpoint.

**Independent Test**: Send requests to `/api/documents/`, `/api/ask/`, and `/api/health/` each
with `?lang=en` and `?lang=fa` and verify the error message language changes accordingly.

**Acceptance Scenarios**:

1. **Given** `POST /api/documents/?lang=en` with an invalid file type, **When** the request is processed,
   **Then** the error message is in English.
2. **Given** `POST /api/documents/?lang=fa` with an invalid file type, **When** the request is processed,
   **Then** the error message is in Persian.
3. **Given** `GET /api/health/?lang=en`, **When** the response arrives,
   **Then** any translatable status text is in English.

---

### User Story 3 - ?lang= Parameter Priority Is Documented in OpenAPI Spec (Priority: P3)

API documentation (`/api/docs/` and `api-openapi.yaml`) explicitly shows the `?lang=` parameter
as a supported query parameter on relevant endpoints, with valid values `fa` and `en`.

**Why this priority**: Without documentation, API consumers won't know the feature exists.
Lower priority than the implementation itself.

**Independent Test**: Visit `/api/docs/` and confirm `lang` appears as a query parameter
on the `/api/ask/` endpoint with documentation.

**Acceptance Scenarios**:

1. **Given** the OpenAPI spec, **When** the `/api/ask/` endpoint definition is inspected,
   **Then** a `lang` query parameter with enum values `["fa", "en"]` is listed.
2. **Given** the interactive Swagger UI at `/api/docs/`, **When** the ask endpoint is expanded,
   **Then** the `lang` parameter appears with its description and allowed values.

---

### Edge Cases

- What if `?lang=` is an empty string? → Treat as absent; fall back to session/cookie/default.
- What if the `lang` value is uppercase (`?lang=FA`)? → Normalize to lowercase before activating.
- What is the priority order? → `?lang=` query param > `Accept-Language` header > session > cookie > default (`fa`).
- Does `?lang=` persist the language preference to session/cookie? → **No**; it is per-request only
  for stateless API use. Session/cookie persistence remains controlled by the `/set-language/` endpoint.
- What about CSRF — does adding a query param to POST endpoints create a security risk? → No; `?lang=`
  is read-only and does not modify any application state; it only controls the response translation.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: `GozareLanguageMiddleware` MUST check for a `lang` query parameter in `request.GET`
  BEFORE checking `Accept-Language` header, session, and cookie.
- **FR-002**: Valid values for `?lang=` are `fa` and `en` (case-insensitive).
  Any other value MUST be silently ignored and fall back to lower-priority detection.
- **FR-003**: The `?lang=` query parameter MUST be per-request only — it MUST NOT persist the
  language preference to session or cookie.
- **FR-004**: The `?lang=` switch MUST work for all existing API endpoints under `/api/`.
- **FR-005**: Automated tests MUST verify that:
  - `POST /api/ask/?lang=fa` returns Persian error messages (blank question validation).
  - `POST /api/ask/?lang=en` returns English error messages (blank question validation).
  - `?lang=` takes precedence over session language.
- **FR-006**: The `lang` query parameter MUST be documented in the OpenAPI spec for
  the `/api/ask/` endpoint (and optionally all `/api/` endpoints) using a `drf-spectacular`
  `@extend_schema` decorator or equivalent.

### Key Entities

- **`core/middleware.py` → `GozareLanguageMiddleware`**: Must be extended to read `request.GET.get('lang')`.
- **`qa/views.py` → `AskAPIView`**: May need `@extend_schema` to document the `lang` query param.
- **`specs/001-gozare-doc-qa/contracts/api-openapi.yaml`**: Should document `lang` query param.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: `POST /api/ask/?lang=fa` with empty `question` → validation error message in Persian,
  confirmed by automated test.
- **SC-002**: `POST /api/ask/?lang=en` with empty `question` → validation error message in English,
  confirmed by automated test.
- **SC-003**: Session language `fa` + `?lang=en` → response in English (query param wins),
  confirmed by automated test.
- **SC-004**: `pytest` suite passes 100% with new `?lang=` middleware and API tests.
- **SC-005**: `python manage.py spectacular --validate` exits 0 after documenting the `lang` param.

## Assumptions

- The language activation is atomic within a single request; no thread-safety issues arise
  since Django's `translation.activate()` is already used per-request in the middleware.
- The `?lang=` parameter name is fixed (not configurable) and matches US3's wording.
- Supported languages are determined by `settings.LANGUAGES` (currently `fa` and `en`);
  the middleware validates against this list.
- The `Accept-Language` header support (already implemented) is NOT removed; `?lang=` is
  added as a higher-priority source, completing the full language negotiation chain.
