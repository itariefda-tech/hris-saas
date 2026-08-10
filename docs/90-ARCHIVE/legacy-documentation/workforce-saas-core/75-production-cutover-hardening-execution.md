---
title: "75 - Production Cutover Hardening Execution"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# 75 - Production Cutover Hardening Execution

Tanggal: 2026-06-27

## Scope

Eksekusi lanjutan dari rekomendasi 74:

- Playwright smoke untuk outsource enterprise group shell back/forward.
- Audit log assertions untuk onboarding, assignment, attendance proof/check-in, payroll approval, dan export.
- Rehearsal backup/restore dengan seed production-like.
- Readiness gates menjadi operator checklist/command, bukan hanya dokumentasi.
- Regression dan production-like smoke sebelum cutover.

## Implemented

### Playwright Smoke

Ditambahkan:

- `tests/test_outsource_enterprise_playwright_smoke.py`

Behavior:

- Seed tenant outsourcing HRIS Enterprise.
- Enable Employee V2, Patrol Ops, dan Guard Tour add-ons.
- Login employee melalui browser context.
- Buka Employee V2 attendance group shell.
- Klik panel permission.
- Verifikasi browser back/forward kembali ke panel group yang benar.

Status lokal:

- Test otomatis `skip` karena Playwright belum terinstall di environment ini.
- File tetap collected dengan exit code 0, sehingga CI bisa mengaktifkan test cukup dengan memasang Playwright.

### Audit Log Assertions

Ditambahkan/dikunci:

- Onboarding approval/provisioning:
  - `tenant_provision_started`
  - `tenant_provision_completed`
- Assignment create:
  - `entity_type = assignment`
  - `action = CREATE`
- Attendance proof:
  - `entity_type = attendance`
  - `action = PROOF_ISSUED`
- Attendance check-in:
  - `entity_type = attendance`
  - `action = CHECKIN`
- Payroll approval:
  - `entity_type = payroll`
  - `action = APPROVE`
  - `entity_type = payroll`
  - `action = payroll_update`
- Attendance CSV export:
  - `entity_type = attendance_export`
  - `action = EXPORT_CSV`
  - includes site id, date range, filename, and row count.

Runtime changes:

- `/api/attendance/proof` now logs `PROOF_ISSUED`.
- `/dashboard/admin/attendance/csv` now logs `EXPORT_CSV`.

Regression coverage:

- `tests/test_operational_workflow_continuity.py`

### Operator Readiness Checklist

Ditambahkan:

- `_operator_readiness_checklist(tenant_id)`
- Flask CLI command:

```text
flask --app app:create_app readiness-checklist --tenant-id <id>
flask --app app:create_app readiness-checklist --tenant-id <id> --json-output
```

Gates:

- tenant onboarding
- client scope
- employee assignment
- attendance proof
- payroll/report export
- audit logging

Regression coverage:

- `tests/test_production_readiness_gates.py`

### Backup/Restore Rehearsal

Ditambahkan:

- `scripts/production_rehearsal.py`

Modes:

- `--mode sqlite`
- `--mode postgres`
- `--mode all`

Local rehearsal result:

```text
python scripts/production_rehearsal.py --mode all --workdir .pytest_cache\production_rehearsal
```

Result:

```text
sqlite: ok
postgres: skipped, POSTGRES_REHEARSAL_URL is not set
```

Current PostgreSQL status:

- Repo masih SQLite-first.
- `requirements.txt` belum punya PostgreSQL driver.
- `POSTGRES_REHEARSAL_URL` belum tersedia di environment.
- Script sudah menyiapkan gate untuk PostgreSQL tooling (`psql`, `pg_dump`, env URL), tetapi migration rehearsal penuh perlu DB URL dan driver/adapter keputusan terpisah.

## Verification

Commands run:

```text
python -m pytest tests/test_operational_workflow_continuity.py::test_single_branch_registration_to_report_operational_workflow tests/test_operational_workflow_continuity.py::test_outsource_client_site_employee_workflow_reaches_report -q
python -m pytest tests/test_production_readiness_gates.py -q
python -m pytest tests/test_jinja_template_integrity.py -q
python -m pytest tests/test_outsource_enterprise_playwright_smoke.py -q
python scripts/production_rehearsal.py --mode all --workdir .pytest_cache\production_rehearsal
```

Results:

```text
2 passed
3 passed
4 passed
1 skipped
sqlite rehearsal ok; postgres rehearsal skipped because POSTGRES_REHEARSAL_URL is not set
```

Additional regression run:

```text
python -m pytest tests/test_operational_workflow_continuity.py -q
12 passed in 302.71s

python -m pytest tests/test_production_readiness_gates.py tests/test_jinja_template_integrity.py tests/test_outsource_enterprise_playwright_smoke.py -q
7 passed, 1 skipped in 86.32s

python -m pytest tests/test_client_subscription_portal.py tests/test_theme_owner_settings.py -q
14 passed in 125.33s

python -m pytest tests/test_employee_dashboard_v2.py -q
32 passed in 962.08s
```

Full-suite note:

```text
python -m pytest -q
timed out after 30 minutes before completion
```

The timeout is a runtime budget issue in this local environment; the critical production-hardening suites above completed successfully.

## Remaining Production Blockers

1. Install Playwright and run the browser smoke without skip.
2. Decide PostgreSQL adapter/migration approach for this SQLite-first app.
3. Provide `POSTGRES_REHEARSAL_URL` and run PostgreSQL rehearsal against a disposable database.
4. Add a real production-like seed pack if anonymized production data is not yet available.
5. Run full regression once PostgreSQL/browser dependencies are available.

## Recommended Next Steps

1. Add optional dev/test dependencies:
   - Playwright for browser smoke.
   - PostgreSQL driver/tooling after DB migration strategy is selected.
2. Run:

```text
python -m pytest -q
python scripts/production_rehearsal.py --mode all --workdir .pytest_cache\production_rehearsal
```

3. With Playwright installed, run:

```text
python -m pytest tests/test_outsource_enterprise_playwright_smoke.py -q
```

4. With PostgreSQL env ready, run:

```text
set POSTGRES_REHEARSAL_URL=<disposable-postgres-url>
python scripts/production_rehearsal.py --mode postgres
```

5. Convert rehearsal output into a deployment checklist artifact for final cutover approval.
