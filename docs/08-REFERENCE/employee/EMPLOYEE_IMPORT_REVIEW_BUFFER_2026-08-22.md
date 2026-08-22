---
title: Employee Import Review Buffer Implementation
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-22
verified_against_commit: worktree
supersedes: []
code_references:
  - services/employee/import_buffer.py
  - services/employee/import_approval.py
  - services/employee/import_validation.py
  - services/employee/import_commit.py
  - migrations/20260822_employee_import_review_buffer.sql
  - templates/dashboard/admin_employee_import.html
  - static/js/employee_import_phase10.js
  - tests/test_employee_import_review_buffer_phase1.py
  - tests/test_employee_import_phase10_playwright_e2e.py
---

# Employee Import Review Buffer

## Current flow

```text
Signed XLSX upload
-> secure parse and validation
-> tenant-scoped candidate and child staging
-> manual filter/select/reject or discard whole unpromoted batch
-> bulk approval request
-> revalidation and atomic promotion per candidate
-> Employee Draft/inactive
```

The workspace uses two parent binder tabs: `01 Upload & Validasi` and `02 Review
Buffer`. Upload, validation steps, preview, and issue panels remain within the first
panel; candidate filtering, bulk actions, and discard remain within the second.

Upload never mutates Employee. Candidate payloads have a 30-day retention boundary;
restricted values are omitted from list projections and remain permission-gated during
promotion. The existing `employee-import-cleanup` command purges expired root/child
payloads while preserving candidate metadata and audit events. Reject is an auditable
lifecycle state, not immediate physical deletion.

When a reviewer decides to repair and re-upload the workbook, `Hapus Buffer Batch Ini`
physically removes all candidates, child payloads, candidate events, validation issues,
masked preview, and the private XLSX for that one batch. It retains the batch row plus
a safe `REVIEW_BUFFER_DISCARDED` tombstone containing counts only. The operation is
tenant-scoped, idempotent, and denied if an approval is processing, a candidate is
`IMPORTED`, or the batch has created any Employee. It never deletes Employee data.
When the Review Buffer tab is opened without `batch_id`, the UI may bind the discard
action automatically only if exactly one candidate batch exists. Multiple batches are
never collapsed into one destructive action; an explicit batch context remains required.

A structurally valid template generated for another tenant or application-secret may
enter Review Buffer. Tenant, signature, and reference snapshot differences become
explicit warnings; every reference and domain value is revalidated against the active
tenant, and all staged rows remain bound to the active tenant. Unsupported contracts,
malformed sheets, invalid cell types, and resource-limit violations remain blockers.

## Lifecycle

- `NEEDS_REVIEW`: selectable and approvable.
- `BLOCKED`: has validation errors; not approvable.
- `SUPERSEDED`: an exact normalized duplicate name with an older join date.
- `APPROVING`: internal compare-and-set claim during promotion.
- `IMPORTED`: linked to the created Employee Draft.
- `FAILED`: promotion rolled back and stored with a safe failure message.
- `REJECTED`: soft-rejected by an authorized reviewer.

Batch `review_status=DISCARDED` means its unpromoted staging payload has been removed
and a corrected workbook must be uploaded as a new batch.

Only `NEEDS_REVIEW` may transition to `APPROVING`. Each candidate owns one database
transaction for root and child creation. A failed candidate rolls back without undoing
successful candidates in the same bulk request. Idempotency is enforced per tenant and
approval key. Candidate and approval events contain identifiers/counts only, not raw
restricted values.

## Duplicate-name decision

Exact names are normalized with whitespace collapse and case folding. The latest
`join_date` remains `NEEDS_REVIEW`; equal dates use the later source row. Older rows and
their child payloads remain visible as `SUPERSEDED`. Fuzzy matching is intentionally
excluded because it could merge distinct people.

## Verified boundaries

- tenant-scoped composite foreign keys and cross-tenant denial;
- additive disposable SQLite migration rehearsal;
- upload and preview produce zero Employee mutations;
- direct legacy commit is blocked when Review Buffer is active;
- bulk rejection is atomic and audited;
- whole-batch discard removes only unpromoted staging, keeps a safe tombstone, and
  survives reload without deleting Employee;
- bulk approval is per-candidate atomic and idempotent;
- selected supervisor/manager dependencies are promoted before their dependants;
- one invalid candidate does not roll back a valid candidate;
- successful promotion creates only Employee Draft/inactive records;
- Chrome UI flow covers upload, selection, approval, reload, and database persistence.

Existing committed Employee rows are outside this migration and remain unchanged.
