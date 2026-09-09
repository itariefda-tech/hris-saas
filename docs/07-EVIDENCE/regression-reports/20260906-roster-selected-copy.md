---
title: Selected Roster Copy Local Verification
document_type: evidence
status: HISTORICAL
module: shift-work-mode
last_verified: 2026-09-06
verified_against_commit: e870b7f
supersedes: []
code_references:
  - app.py
  - templates/dashboard/admin_rosters.html
---

# Selected Roster Copy — Local Verification

Canonical contract: [Shift and Work Mode](../../05-MODULES/shift-work-mode.md).

The Daily Roster list now owns selection and copying. Applied Month + Site are
mandatory; Employee is optional. Pilih hides normal row actions and reveals row
checkboxes. The adjacent options menu enables Salin only with a selection, then
opens a target-start-date modal. Filter edits clear selection and require Apply.

Only selected roster IDs are copied. The earliest selected source date maps to the
target start; offsets and gaps remain. Server validates all requested IDs against
tenant, month, Site and optional Employee before writes. Invalid/foreign/missing
rows fail closed. Copy retains source rows, carries source ID provenance, and
rejects existing targets without overwriting them. Existing per-row error reporting
and Copy service ownership remain; legacy API payloads still work. Old Copy tab
URLs now display the list.

## Local checks

Final result: **57 unique PASS, 0 FAIL, 0 SKIP**.
The interrupted downstream process had no retrievable completion result, so its
full gate was rerun successfully before committing.

- UI/legacy Copy/Bulk/navigation regression: 15 PASS, 0 FAIL, 0 SKIP.
- Selected Copy service/API/Chromium: 8 PASS, 0 FAIL, 0 SKIP.
  Includes exact sparse selection, date offsets, existing target preservation,
  missing/wrong Site/month/Employee, foreign-tenant ID rejection before writes,
  CSRF denial, HTTP copy, desktop/mobile selection, menu, target modal,
  persisted list after reload, Escape and stale filter reset.
- Downstream regression: 34 PASS, 0 FAIL, 0 SKIP (Employee R1B,
  publication P0, resolver R1D, Attendance R1E, daily navigation Chromium,
  Import modal Chromium including CSV persistence/reload).
- Python compilation, documentation links and diff whitespace validation: PASS.

All mutation uses disposable pytest SQLite fixtures and synthetic accounts;
Chromium connects only to local disposable Flask servers. No production access,
real employee data, migration, deployment or security-model change.

## Limits

This extends the existing Copy service, which reports per-row failures rather than
promising an all-or-nothing batch. Target conflicts remain unchanged and visible in
the error summary. Local checks do not prove PostgreSQL or external UAT.
Next: P2 manual local UAT of selection and target dates with synthetic data; safe
to perform without additional production authorization.
