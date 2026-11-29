# Feature Specification: Fix Missing Persian Translation for "Theme" Label

**Feature Branch**: `002-fa-translation-theme-label`

**Created**: 2026-11-29

**Status**: Draft

**Input**: Audit finding — Runtime `gettext('Theme')` returns `'Theme'` unchanged in Farsi locale.
The `{% trans "Theme" %}` tag in `templates/admin/base_site.html` has no corresponding `msgid`/`msgstr`
entry in `locale/fa/LC_MESSAGES/django.po`, violating Constitution Principle IV (zero hardcoded display strings).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Persian Admin UI Shows "تم" for Theme Switcher Label (Priority: P1)

A Persian-speaking admin visits the Django Admin interface with Farsi language active.
Every visible label in the header—including the theme switcher—must appear in Persian.
Currently, the theme `<label>` reads "Theme" in English even when the UI is set to Farsi.

**Why this priority**: Constitution Principle IV mandates zero hardcoded English strings in the Admin
UI for Persian users. This is a visible, first-impression UI defect that breaks bilingual compliance.

**Independent Test**: Can be fully tested by switching the Admin to Farsi (`/fa/`), visiting any Admin
page, and verifying the theme switcher label shows "تم" (or the agreed Persian translation) rather
than the English word "Theme". Delivers complete bilingual header compliance.

**Acceptance Scenarios**:

1. **Given** the Django Admin UI with language set to `fa`, **When** the page renders,
   **Then** the theme switcher `<label>` reads "تم" (or the configured Persian string), not "Theme".
2. **Given** the Django Admin UI with language set to `en`, **When** the page renders,
   **Then** the theme switcher `<label>` still reads "Theme" (English catalog unchanged).
3. **Given** `python manage.py compilemessages` has been run, **When** `gettext('Theme')` is invoked
   with active language `fa`, **Then** the return value is "تم", not "Theme".

---

### User Story 2 - Automated i18n Tests Catch Missing Translations (Priority: P2)

A developer adds a new translatable string to a template but forgets to add it to the FA catalog.
The test suite should detect this omission before it reaches production.

**Why this priority**: Prevents regressions of this exact class of bug. Currently no automated check
verifies that every `{% trans %}` / `gettext` call in templates has a corresponding FA translation.

**Independent Test**: Run `pytest` and confirm the i18n test for "Theme" translation passes.
Can be tested independently of the fix by first verifying the test fails before the fix, then passes after.

**Acceptance Scenarios**:

1. **Given** the FA `.po` file lacks a `msgid "Theme"` entry, **When** the i18n test runs,
   **Then** the test fails with a clear message identifying the missing string.
2. **Given** the FA `.po` file has a correct `msgid "Theme"` / `msgstr "تم"` entry,
   **When** the i18n test runs, **Then** the test passes.

---

### Edge Cases

- What happens if the Persian translation string itself is empty (`msgstr ""`)?
  → Django falls back to `msgid` ("Theme"), so an empty `msgstr` must be treated as a failure.
- What happens if `compilemessages` has not been run after editing the `.po` file?
  → The `.mo` file will be stale and the fix will have no effect; the fix process must include
  running `compilemessages` and committing the resulting `.mo` file.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The FA translation catalog (`locale/fa/LC_MESSAGES/django.po`) MUST contain a
  `msgid "Theme"` entry with a non-empty `msgstr` in Persian.
- **FR-002**: The compiled message file (`locale/fa/LC_MESSAGES/django.mo`) MUST be regenerated
  and committed alongside the `.po` change.
- **FR-003**: The runtime call `gettext('Theme')` with active language `fa` MUST return the
  Persian string, not the English fallback.
- **FR-004**: An automated test MUST verify at minimum that `gettext('Theme')` resolves correctly
  in the `fa` locale using Django's translation test utilities.
- **FR-005**: All existing EN translations MUST remain unaffected (no regressions in `en` catalog).

### Key Entities

- **`locale/fa/LC_MESSAGES/django.po`**: The gettext PO catalog for Persian translations.
  Must gain one `msgid "Theme"` / `msgstr "تم"` block.
- **`locale/fa/LC_MESSAGES/django.mo`**: Compiled binary catalog; must be rebuilt from updated `.po`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: `python -c "import django; django.setup(); from django.utils.translation import activate, gettext; activate('fa'); print(gettext('Theme'))"` prints "تم" (not "Theme").
- **SC-002**: `pytest` suite passes 100% with the new i18n test included.
- **SC-003**: The Django Admin theme `<label>` renders "تم" in the browser when the session language is `fa`.
- **SC-004**: Zero new untranslated strings introduced — `msgfmt --statistics` on the FA `.po` reports 0 fuzzy and 0 untranslated entries.

## Assumptions

- The agreed Persian term for "Theme" in this context is "تم" (transliteration of the English word), consistent with other Persian software UIs.
- The fix is applied to `locale/fa/LC_MESSAGES/django.po` by adding a single new `msgid`/`msgstr` block; no template changes are required.
- `django.contrib.admin` base template is overridden at `templates/admin/base_site.html`; the `{% trans "Theme" %}` tag on line ~67 is the only occurrence needing a translation entry.
- Running `python manage.py compilemessages` is a standard step in the CI/deployment workflow (`entrypoint.sh` already calls it).
