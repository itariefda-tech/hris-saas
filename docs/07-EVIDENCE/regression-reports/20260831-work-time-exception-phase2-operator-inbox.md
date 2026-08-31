---
title: Work Time Exception Phase 2 Operator Inbox Regression
document_type: evidence
status: ACTIVE
module: cross-module
concern: work-time-exception-reconciliation
environment: disposable-local-sqlite-chromium
verified_at: 2026-08-31
verified_against_commit: worktree
canonical_references:
  - ../../06-EXECUTION/active-roadmaps/work-time-exception-reconciliation.md
  - ../../05-MODULES/timesheet-overtime.md
code_references:
  - ../../../app.py
  - ../../../templates/dashboard/admin_timesheet_overtime.html
  - ../../../static/js/work_time_exception_phase2.js
  - ../../../services/work_time_exceptions.py
  - ../../../tests/test_work_time_exception_phase2.py
---

# Work Time Exception Phase 2 Operator Inbox Regression

## Result

Phase 2 menambahkan operator inbox/detail read-only sebagai tab ketiga binder Work
Time. UI hanya memakai `GET /api/work-time/exceptions`; tidak ada schema, mutation,
resolve, dismiss, auto-correction, atau auto-approval baru.

Focused UI/API/browser gate:

```text
.venv/bin/python -m pytest -q \
  tests/test_admin_timesheet_overtime_ui.py \
  tests/test_work_time_exception_phase1.py \
  tests/test_work_time_exception_phase2.py
9 PASS, 0 FAIL, 0 SKIP dalam 70,40 detik
```

Combined owner regression:

```text
.venv/bin/python -m pytest -q \
  tests/test_work_time_exception_phase1.py \
  tests/test_work_time_exception_phase2.py \
  tests/test_admin_timesheet_overtime_ui.py \
  tests/test_canonical_timesheet_ds3.py \
  tests/test_overtime_engine_ds4.py \
  tests/test_payroll_source_ds5.py \
  tests/test_approval_routing_phase7_timesheet.py \
  tests/test_approval_routing_phase7_overtime.py
28 PASS, 0 FAIL, 0 SKIP dalam 148,59 detik
```

## Proven browser behavior

- tab `Perlu Ditangani` dan HR Management sidebar active state benar;
- current-state exception tampil dan membuka detail source/revision/next owner;
- deep-link hanya menerima internal `/dashboard/` owner path;
- selection PII-free bertahan setelah hard reload;
- filter period/scope/owner/severity ikut bertahan melalui URL pada hard reload;
- `Escape` mengembalikan focus dari detail ke selected row;
- loading, empty, synthetic `503`, retry, dan success state tersedia;
- viewport 390x844 tidak menimbulkan horizontal overflow pada workspace;
- Chromium tidak menghasilkan page error;
- existing Timesheet/Overtime script tidak diinisialisasi pada mode exception.

Final browser/static rerun setelah URL filter persistence: **2 PASS, 0 FAIL,
0 SKIP dalam 36,20 detik**.

## Deliberate boundary

`Siap Payroll` dan `Riwayat resolved/dismissed` belum dibuat. Phase 0 menetapkan
on-read current-state projection tanpa persisted resolution. Menampilkan kedua view
sekarang akan menghasilkan state yang tidak dapat dibuktikan atau membutuhkan owner
baru. Authority readiness, history contract, reconciliation, dan export tetap Phase
4. Audit detail tetap dimiliki dan dibuka melalui deep-link canonical.

Tidak ada production data, policy, schema, atau external environment yang diubah.
