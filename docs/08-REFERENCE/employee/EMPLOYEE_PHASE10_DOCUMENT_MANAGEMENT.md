---
title: "Employee Data Tab 6 - Phase 10 Document Management"
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Employee Data Tab 6 - Phase 10 Document Management

Date: 2026-07-11

## Scope

Phase 10 implements secure employee document management.

Implemented:

- document metadata;
- private upload;
- authenticated download;
- UUID storage key;
- MIME, extension, and size validation;
- verification status;
- expiry date metadata;
- confidential flag;
- audit hooks for upload, download, verify, archive;
- soft delete/archive;
- antivirus scan placeholder.

Files are not served through predictable public static URLs. Downloads go through authenticated employee document endpoints.

## Runtime Changes

- `_ensure_employee_core7_phase10_schema(conn)` now runs during `_init_db()`.
- New tables:
  - `employee_document_types`
  - `employee_documents`
- New service:
  - `DocumentService`
- New admin endpoints:
  - `GET /dashboard/admin/employees/<employee_id>/documents`
  - `POST /dashboard/admin/employees/<employee_id>/documents/upload`
  - `GET /dashboard/admin/employees/<employee_id>/documents/<document_id>/download`
  - `POST /dashboard/admin/employees/<employee_id>/documents/<document_id>/verify`
  - `POST /dashboard/admin/employees/<employee_id>/documents/<document_id>/archive`
- Admin Employee Data Tab 6 modal now has a `Documents` tab.

## Storage

- Files are stored under `PRESENSI_EMPLOYEE_DOCUMENT_ROOT` when configured.
- Default storage root is a private subfolder under upload storage.
- Physical filenames use generated storage keys.
- Original filenames are stored only as metadata.

## Validation

Allowed MIME types:

- `application/pdf`
- `image/jpeg`
- `image/png`
- `image/webp`

Allowed extensions:

- `.pdf`
- `.jpg`
- `.jpeg`
- `.png`
- `.webp`

Maximum file size: 10MB.

## Confidential Documents

Default document list excludes confidential documents.

`include_confidential=1` requires restricted employee permission checks.

## Antivirus Placeholder

Uploaded documents receive:

- `antivirus_status = pending`

The service emits an audit-hook placeholder event:

- `employee_document_antivirus_placeholder`

No antivirus scanning or scheduler is implemented in this phase.

## Tests

- `tests/test_employee_core7_phase10.py`

Covered:

- additive schema;
- document type seed/reference;
- admin UI tab exposure;
- private upload;
- metadata response without `storage_key`;
- authenticated download;
- verification;
- archive/soft delete;
- confidential filtering;
- file extension/MIME validation.

## Next Step

Proceed to Phase 11 - Employee Completeness and Summary after reviewing Phase 10. Keep Phase 11 focused on summary/completeness rules and avoid merging all raw fields into one view.
