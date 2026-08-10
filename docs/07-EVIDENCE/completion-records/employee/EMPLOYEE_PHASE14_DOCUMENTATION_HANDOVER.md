---
title: "Employee Data Tab 6 - Phase 14 Documentation and Handover"
document_type: evidence
status: HISTORICAL
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
authority: evidence-only
---

> Evidence only. Verify current behavior against canonical documentation, code, schema, migrations, and tests.

# Employee Data Tab 6 - Phase 14 Documentation and Handover

Date: 2026-07-11  
Status: Complete with known limitations

## Architecture and Database Design

Employee Data Tab 6 keeps `employees` as the compatibility identity record and stores each classification in additive child tables. Runtime access flows through `services/employee/core_service.py`, with tenant-scoped queries in `repositories/employee/core_repository.py`. Assignment and Deployment fields remain compatibility references and are not part of Employee Data Tab 6.

Schema creation is idempotent through `_ensure_employee_core7_phase10_schema(conn)`. The baseline SQL and rollback notes begin at `migrations/20260710_employee_core7_phase2.sql`; later phase tables are created additively by the application initializer. Legacy employee IDs and columns are preserved.

## API Summary

Admin routes under `/dashboard/admin/employees` provide all six classification detail/mutation APIs, `GET /<employee_id>/summary`, server-side directory filters and pagination, and permission-protected `export.csv`/`export.xlsx`. Detailed endpoint lists are recorded in the Phase 4-12 documents in this directory.

## Security and Permission Contract

- Every Employee Data Tab 6 service operation validates tenant scope and view/manage permission.
- Identity, finance, medical, internal HR, and confidential document data are masked or restricted by default.
- Files use private storage, authenticated download, generated keys, validation, traversal rejection, audit events, and soft deletion.
- Export masks phone data and emits a high-severity audit event.
- CSRF remains required for state-changing browser requests.

## Migration Setup

1. Back up the active database and private employee document directory.
2. Deploy without dropping or renaming legacy employee columns.
3. Run normal application initialization (`_init_db()`); Employee Data Tab 6 schema helpers are idempotent.
4. Run `python3 -m py_compile app.py services/employee/core_service.py services/employee/validation.py`.
5. Run `.venv/bin/python -m pytest tests/test_employee_core7_phase*.py -q`.
6. Smoke-test login, Employee list/detail, one masked read, and one authorized private document download.

## Backup and Rollback

Before migration, copy the SQLite database while writes are stopped or use SQLite's online backup mechanism. Back up `PRESENSI_EMPLOYEE_DOCUMENT_ROOT` separately. Application rollback restores the prior application version while retaining additive tables. Do not drop child tables during emergency rollback. For data restoration, stop writes, restore database and private-document backups as one consistent pair, then rerun integrity and smoke tests. Destructive schema rollback requires a separately approved maintenance window.

## Changelog

- Phase 0-1: audit, dependency map, field dictionary, mapping, and validation contract.
- Phase 2-3: additive database foundation, repository, services, permissions, validation, and audit hooks.
- Phase 4-10: all six Employee Data Tab 6 classifications delivered through admin UI/API.
- Phase 11-13: completeness summary, directory/export, security, index, and regression hardening.
- Phase 14: operational handover and documentation map.

## Known Limitations

- Antivirus scanning remains an asynchronous integration placeholder.
- Signature validation does not replace malware scanning or full file decoding.
- Accessibility verification is a markup smoke test, not a full assistive-technology audit.
- Employee V2 has pre-existing frontend budget and dashboard failures documented in `EMPLOYEE_PHASE13_TESTING_HARDENING.md`.
- SQLite is the current runtime; production scaling to PostgreSQL remains separate.

## Recommended Next Step

Close Employee Data Tab 6 feature scope and start a separate Assignment & Deployment discovery/audit. Reuse employee identity by ID, but model assignment history independently for tenant/client/branch/project/site placement, effective dates, work location, and shift linkage. Do not add deployment history columns back into Employee Data Tab 6 profile tables.
