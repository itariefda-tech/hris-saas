---
title: "Employee Data Tab 6 - Current State Audit"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/employee.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Employee Data Tab 6 - Current State Audit

Last updated: 2026-07-10
Source roadmap: `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md`
Phase: 0 - Repository Audit and Safety Baseline
Verdict: READY FOR PHASE 1

## Scope

Audit ini memotret kondisi Employee Master Data saat ini sebelum Employee Data Tab 6 dibuat. Tidak ada schema baru, migration, atau perubahan runtime Employee pada Phase 0.

## Application Shape

- Backend utama berada di `app.py` dengan Flask route tunggal dan banyak helper procedural.
- Admin Employee memakai blueprint admin:
  - `GET /dashboard/admin/employees`
  - `POST /dashboard/admin/employees/create`
  - `POST /dashboard/admin/employees/<employee_id>/update`
  - `POST /dashboard/admin/employees/<employee_id>/delete`
  - `POST /dashboard/admin/employees/<employee_id>/hard-delete`
- Client Employee legacy berada di route:
  - `POST /client/employees/create`
  - `POST /client/employees/<employee_id>/update`
  - `POST /client/employees/delete`
- API internal admin:
  - `GET /api/employees`
- Employee mobile/V2 memiliki jalur terpisah untuk dashboard, personal, attendance, HR, payroll, dan document view. Jalur ini tidak boleh disentuh pada fase fondasi.

## Current Employee Table

Database development memakai SQLite (`presensi.db`). Tabel `employees` saat ini adalah tabel lebar yang mencampur identitas, alamat, legal, bank, keluarga, emergency contact, status aktif, audit, dan scope penempatan.

Kolom yang ditemukan:

| Column | Current role | Employee Data Tab 6 concern |
|---|---|---|
| id | Primary key legacy | Tetap menjadi legacy root id |
| nik | Nomor induk karyawan pada UI saat ini | Perlu dipetakan ke `employee_number`, bukan otomatis NIK KTP |
| name | Nama pegawai | Target `full_name` |
| email | Login/contact email dan banyak dependency transaksi | Perlu dipertahankan sebagai compatibility key |
| no_hp | Nomor HP utama | Target `primary_phone` |
| address | Alamat tunggal | Perlu dipindah bertahap ke `employee_addresses` |
| gender | Enum bebas Bahasa Indonesia | Perlu normalisasi enum |
| status_nikah | Enum bebas Bahasa Indonesia | Perlu normalisasi ke `marital_status` |
| notes | Catatan umum | Target Add On |
| is_active | Status aktif legacy | Tetap compatibility flag, perlu status HR terpisah |
| created_at | Audit timestamp | Tetap audit metadata |
| site_id | Scope penempatan legacy | Bukan Employee Data Tab 6, belongs to Assignment & Deployment |
| client_id | Scope customer legacy | Bukan Employee Data Tab 6, belongs to Assignment & Deployment |
| branch_id | Scope branch legacy | Bukan Employee Data Tab 6, belongs to Assignment & Deployment |
| deleted_at | Soft delete timestamp | Retain |
| deleted_by | Soft delete actor | Retain |
| delete_reason | Soft delete reason | Retain |
| created_by_user_id | Audit actor | Retain |
| updated_by_user_id | Audit actor | Retain |
| updated_at | Audit timestamp | Retain |
| tenant_id | Tenant/company scope | Required scope |
| place_of_birth | Biodata | Target personal profile |
| date_of_birth | Biodata | Target personal profile |
| religion | Biodata enum/reference | Target personal profile |
| blood_type | Biodata enum | Target personal profile |
| nationality | Biodata | Target personal profile |
| province | Address part | Target address child table |
| city | Address part | Target address child table |
| district | Address part | Target address child table |
| village | Address part | Target address child table |
| postal_code | Address part | Target address child table |
| bank_name | Payroll finance | Target finance profile |
| bank_account_number | Sensitive payroll finance | Target finance profile with masking |
| bank_account_name | Payroll finance | Target finance profile |
| ktp_number | Sensitive legal identity | Target identity/legal compliance |
| ktp_photo_path | Document path | Target document record |
| npwp_number | Sensitive tax identity | Target legal compliance |
| bpjs_kesehatan_number | Sensitive legal/payroll | Target legal compliance |
| bpjs_tk_number | Sensitive legal/payroll | Target legal compliance |
| number_of_dependents | Payroll/tax/family summary | Target family/payroll tax profile |
| family_contact_name | Single family contact | Target repeatable family member/contact |
| family_contact_phone | Single family contact | Target repeatable family member/contact |
| family_contact_relation | Single family contact | Target repeatable family member/contact |
| emergency_contact_name | Single emergency contact | Target repeatable emergency contacts |
| emergency_contact_phone | Single emergency contact | Target repeatable emergency contacts |
| emergency_contact_relation | Single emergency contact | Target repeatable emergency contacts |

## Existing Form and UI

- `templates/dashboard/admin_employees.html` contains one large add form, employee table, profile modal, edit modal, soft delete button, and hard delete button.
- Current add/edit form mixes:
  - personal identity;
  - address;
  - bank data;
  - legal numbers;
  - family and emergency contact;
  - workforce scope/site selection.
- `templates/dashboard/client.html` has a separate client-side employee create/edit/profile flow with fewer fields.
- Sensitive fields such as bank account, KTP, NPWP, and BPJS are displayed directly in admin profile modal. This must be masked in implementation phases.

## Employee Related Helpers

Important helpers in `app.py`:

- `_employees`
- `_list_employees_by_site`
- `_create_employee`
- `_parse_employee_form`
- `_resolve_employee_workforce_scope_payload`
- `_update_employee`
- `_delete_employee`
- `_hard_delete_employee`
- `_employee_conflict`
- `_employee_attendance_readiness_map`
- `_ensure_admin_employee_operational_ready`

These helpers currently assume `employees` remains the write surface for create/update.

## Dependencies Found

- Auth/users: `users.email` and `employees.email` are matched in several flows. Employee login is role `employee`.
- Assignment: `assignments.employee_user_id` points to `users.id`, not `employees.id`. Assignment is used to decide client/site scope and active placement.
- Attendance: attendance flows depend on employee email, user, active assignment, site, shift, work mode, and readiness state.
- Payroll: payroll and payroll profiles reference employee id and/or email. Existing salary and BPJS/tax fields overlap with Employee Data Tab 6 finance and compliance.
- Client dashboard: employee list and CRUD depend on site/client scope.
- Reporting and analytics: late/absent reports and operational views use employee identity, email, site, and attendance relationships.

The detailed dependency contract is in `docs/08-REFERENCE/employee/EMPLOYEE_DEPENDENCY_MAP.md`.

## Risks

- Changing `employees.email` without compatibility handling can orphan user login, assignments, attendance rows, payroll rows, pending assignments, and report references.
- Moving columns out of `employees` too early can break existing admin/client forms and `_parse_employee_form`.
- Treating `nik` as national identity would be wrong for the current UI because it is labeled as employee number.
- Hard delete is risky because historical attendance/payroll/report records may still reference employee or user identity.
- Current enums use display labels such as `Laki-laki`, `Perempuan`, `Belum menikah`, and `Menikah`; Employee Data Tab 6 requires normalized enum values.
- Sensitive fields are not consistently masked in current admin UI.
- Assignment & Deployment is mixed into Employee create/update through `site_id`, `client_id`, `branch_id`, and workforce scope, while roadmap 82 states this must become a separate module.

## Backward Compatible Strategy

Recommended strategy for Phase 2 and later:

1. Keep `employees.id`, `employees.email`, `employees.nik`, `tenant_id`, and `is_active` stable during initial rollout.
2. Add child tables additively. Do not drop or rename legacy columns in the first migration.
3. Backfill child tables from current `employees` columns.
4. Read new Employee Data Tab 6 tables where present, with fallback to legacy columns until migration confidence is high.
5. Keep create/update writing to both legacy columns and new child tables during transition.
6. Normalize enum values through mapping tables/functions, not direct destructive updates.
7. Introduce masking and role checks before exposing sensitive Employee Data Tab 6 views.
8. Move assignment/deployment fields out of Employee UI only after Assignment module contract is ready.

## Baseline Backup

Development database backup:

```text
backups/presensi_employee_core7_phase0_20260710.db
```

## Files Not To Change During Initial Employee Data Tab 6 Foundation

- Existing login/session helpers unless a compatibility bug is proven.
- Existing attendance check-in, manual attendance, and proof routes.
- Existing payroll generation/list/detail routes.
- Existing assignment create/update/readiness flows.
- Employee V2 mobile dashboard pages.
- Sidebar/menu files unless the user explicitly requests navigation work.

## Technical Debt

- `employees` is too wide and stores many unrelated concepts.
- Repeatable domains are stored as one set of columns.
- Document handling is limited for employee identity documents.
- Enum values are not normalized.
- Sensitive fields need masking, permission checks, and audit-conscious views.
- Employee status, employment status, and login status are not clearly separated.
- Assignment data leaks into employee master data.

## Phase 0 Acceptance

- Existing app runtime code was not changed for Employee Data Tab 6 Phase 0.
- Dependency map is available.
- Database backup is available.
- Phase 0 verdict: READY FOR PHASE 1.
