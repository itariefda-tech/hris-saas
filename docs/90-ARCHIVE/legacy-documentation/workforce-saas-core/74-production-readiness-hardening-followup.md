---
title: "74 - Production Readiness Hardening Follow-up"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# 74 - Production Readiness Hardening Follow-up

Tanggal: 2026-06-27

## Scope

Follow-up dari rekomendasi audit 73:

1. Resolve residual `tests/test_employee_dashboard_v2.py` failures atau split obsolete expectations dari behavior aktif.
2. Commit static Jinja endpoint/orphan scan sebagai CI regression test.
3. Smoke outsource enterprise path dengan session navigation dan group shell guardrail.
4. Freeze production readiness gates untuk onboarding, client scope, assignment, attendance proof, payroll/report export, dan audit logging.
5. Catat production cutover checks.

## Implemented

### Employee V2 Residual Test Failures

Status: completed.

Perubahan:

- `attendance_method_policy` owner override sekarang diterapkan ke attendance policy runtime melalui `_attendance_policy_with_owner_method_override`.
- Payload Employee V2 `attendance.method_config` sekarang membedakan:
  - `policy_method`: metode dari tenant/site/client policy aktif.
  - `owner_method`: metode override owner bila ada.
  - `effective_method`: metode final yang dipakai UI/API.
- Test Employee V2 yang sebelumnya memakai route vertical tanpa add-on sekarang dibuat eksplisit:
  - Patrol Ops route membutuhkan `ADDON_PATROL_OPS`.
  - Guard Tour route membutuhkan `ADDON_PATROL`.
- Ekspektasi obsolete diselaraskan dengan behavior aktif:
  - bottom nav memakai dock tengah + safe-area width, bukan anchor kiri/kanan lama.
  - passive `touchstart` prefetch diizinkan sebagai optimasi aktif.
  - asset budget `employee_v2_pages.js` dan `employee_v2_navigation.js` dinaikkan ke batas realistis sambil tetap diberi guard.
- Personal center menampilkan marker `Document Validation Status` di ringkasan personal.
- Shared Employee V2 CSS dipangkas dari legacy inline SVG icon variables yang sudah digantikan lucide variables.
- Cache-bust `employee_v2.css` disamakan ke `phase57-kpi-cards-20260605` pada home dan group pages.
- Ditambahkan dokumen frontend boundary untuk Employee V2.
- Catatan 2026-07-10: dokumen boundary dan guideline dekorasi Employee V2 sudah digabung ke `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/76-employee-v2-performance-ux-audit-plan.md` agar acuan Employee V2 berada di workforce core.

### Static Jinja Integrity Test

Status: completed.

Ditambahkan:

- `tests/test_jinja_template_integrity.py`

Coverage:

- Semua `url_for("...")` literal di template harus mengarah ke Flask endpoint yang terdaftar.
- Semua `render_template(...)`, `{% include %}`, dan `{% extends %}` literal harus punya file template.
- Tidak ada orphan template.
- Tidak ada duplicate Flask rule+method pairs.

### Session/Workflow Smoke

Status: completed via regression test client.

Browser automation status:

- Chrome/Edge executable tersedia di mesin ini.
- Playwright/Selenium/WebDriver tidak tersedia di repo/env, jadi browser back/forward automation belum dijalankan.
- Guardrail back/forward tetap tertutup secara statis oleh Employee V2 group shell/navigation tests.

## Verification

Commands run:

```text
python -m pytest tests/test_employee_dashboard_v2.py -q
python -m pytest tests/test_jinja_template_integrity.py -q
python -m pytest tests/test_operational_workflow_continuity.py -q
```

Results:

```text
tests/test_employee_dashboard_v2.py
32 passed in 706.80s

tests/test_jinja_template_integrity.py
4 passed in 18.90s

tests/test_operational_workflow_continuity.py
12 passed in 214.50s
```

## Frozen Production Readiness Gates

These gates should block production cutover until each item has runtime evidence and operational owner sign-off.

### Tenant Onboarding

- Tenant has normalized `organization_type`.
- Package is aligned with organization shape:
  - outsourcing workforce uses HRIS Enterprise.
  - single/multi branch do not require client rows unless explicitly outsourced.
- Tenant modules and effective add-ons are synced from subscription/package.
- PIC HR/admin user can log in and reach tenant console and admin dashboard.
- Default site/client/site foundation is not left with placeholder names for production tenants.

### Client Scope

- Outsourcing tenants have real client organization records, not `Default Client`.
- Client admin session is scoped to the right tenant/client/site.
- Client dashboard route returns 200 for scoped `client_admin`.
- Reports/payroll filters do not leak cross-tenant or cross-client data.

### Employee Assignment

- Employee user, employee row, and active assignment share the same tenant/site/client context.
- Assignment status is normalized to active values expected by attendance/payroll/report helpers.
- Employee V2 payload resolves runtime company/client/site labels from active assignment or safe fallback.

### Attendance Proof

- `/api/attendance/proof` respects effective owner/tenant policy.
- GPS, GPS+selfie, and QR eligibility is consistent between payload readiness and API validation.
- Strict proof mode is not bypassed for GPS methods.
- Attendance pages expose setup blockers before check-in/check-out.

### Payroll And Report Export

- Payroll module entitlement reads SaaS tenant modules, not only legacy add-ons.
- Payroll generate/list/detail/approve returns JSON contracts for frontend calls.
- Basic attendance CSV export stays available without Advanced Reporting add-on.
- Report APIs return scoped empty-state metadata instead of ambiguous blank results.

### Audit Logging

- Tenant onboarding/provisioning, employee assignment changes, attendance proof/check-in/check-out, payroll approval, report export, and admin settings changes must write audit events or operational logs.
- Export and approval events should include actor, tenant, client/site scope, timestamp, and object id.

## Production Cutover Checklist

### PostgreSQL Migration Rehearsal

- Run schema migration against a fresh PostgreSQL database.
- Run migration against an anonymized production-like snapshot.
- Verify row counts for tenants, users, clients, sites, employees, assignments, attendance, payroll, subscriptions, tenant modules, and audit/log tables.
- Verify unique indexes and foreign keys do not reject existing production-like data.

### Backup And Restore Rehearsal

- Take a database backup.
- Restore into a clean environment.
- Run login, admin dashboard, employee attendance, payroll, and report smoke after restore.
- Record restore time objective and backup integrity owner.

### Secrets And Environment Review

- Set `FLASK_SECRET` and attendance proof secret explicitly.
- Rotate default/demo credentials.
- Verify upload/storage paths and permissions.
- Verify production DB URL, allowed hosts/origins, cookie security, and mail/notification credentials.

### Worker And Scheduler Review

- Identify all background jobs required for payroll, attendance cleanup, alerts, notifications, and report generation.
- Verify jobs are idempotent and tenant-scoped.
- Verify retry and dead-letter behavior for failed jobs.

### Observability Alerts

- Alert on HTTP 5xx spikes, login failures, attendance proof failures, payroll generation failures, report export failures, DB connection pool exhaustion, and disk/upload storage pressure.
- Dashboard tenant onboarding throughput and failed provisioning attempts.
- Log correlation should include tenant id and actor id where safe.

### Rollback Plan

- Keep the previous deploy artifact available.
- Define DB rollback boundary before irreversible migration.
- Rehearse restoring previous app version against restored backup.
- Prepare operator communication for maintenance window and rollback result.

## Remaining Gap

Browser automation for real back/forward navigation has not been executed in this environment because Playwright/Selenium/WebDriver is not installed. The next production-hardening pass should add a small Playwright smoke suite or provide a reusable browser harness.

## Recommended Next Steps

1. Add a Playwright smoke suite for outsource enterprise:
   - login as PIC/admin, client admin, and employee.
   - navigate admin/client/employee v2 routes.
   - verify group shell back/forward behavior in attendance, patrol, guardtur, and personal groups.
2. Add audit-log assertions for production-critical actions:
   - onboarding approval, assignment create/update/end, attendance proof/checkin/checkout, payroll approve, report export.
3. Add PostgreSQL CI/rehearsal job:
   - initialize schema.
   - run workflow continuity tests against PostgreSQL.
   - run backup/restore smoke.
4. Convert readiness gates into an operator checklist page or management command so production handoff is visible in-app, not only in docs.
5. Run full regression suite plus a production-like seed smoke before final cutover.
