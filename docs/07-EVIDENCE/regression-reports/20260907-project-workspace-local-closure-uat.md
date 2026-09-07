---
title: Project Workspace Local Closure and UAT Handoff
document_type: evidence
status: ACTIVE
module: project-workspace
concern: local-closure-uat
last_verified: 2026-09-07
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - project_workspace/context.py
  - project_workspace/queries.py
  - templates/dashboard/projects/workspace.html
  - tests/test_project_workspace.py
---

# Project Workspace Local Closure and UAT Handoff

Dokumen ini merekam penutupan teknis lokal Batch 1–4. Ini bukan bukti acceptance
pengguna, bukan bukti deployment, dan bukan persetujuan commit/push/promotion.

## Scope yang tersedia

- Directory Project berdasarkan canonical `sites.id` dengan resolver tenant, Client,
  Site, Supervisor scope, role, dan permission.
- Overview, Workforce, Scheduling, Attendance, Work Time, Payroll readiness, Reports,
  dan Project Setup sebagai context/read projection.
- Export Attendance Project memakai route GET Project sendiri dan membaca canonical
  `attendance_events` pada exact tenant + Site + rentang tanggal.
- Seluruh business mutation tetap dimiliki endpoint/service domain canonical.

## Automated evidence

- `tests/test_project_workspace.py`: 20 PASS, 0 FAIL, 0 SKIP.
- `tests/test_report_export_portal_ds6.py`: 3 PASS, 0 FAIL, 0 SKIP.
- Canonical Timesheet, Overtime, Payroll source, dan Work Time UI: 19 PASS, 0 FAIL,
  0 SKIP pada checkpoint Batch 3.
- Route-map Project unik dan tidak mempunyai business POST route.
- Authorized Project report/export dan permission denial teruji.
- Python compile dan `git diff --check` lulus; warning CRLF Windows bukan failure.

Known repository-wide debt yang tidak berasal dari Project Workspace:

- template-integrity masih menemukan orphan `dashboard/employees/_list_binder.html`;
- documentation validator masih menemukan tiga status metadata evidence Roster lama.

## Batas implementasi versi pertama

Versi ini belum memenuhi multi-entrypoint mutation penuh. Beberapa operasi masih
berupa scoped deep-link ke UI global. Ini dipertahankan agar owner, validation,
permission, transaction, lock, approval, dan audit canonical tidak diduplikasi.

Roadmap lanjutan harus merancang reusable canonical form/action components sehingga
setiap Project mempunyai Workforce operasionalnya sendiri dan create/edit/update dapat
dijalankan dari Project, halaman module, maupun table tanpa membuat writer kedua.

## UAT manual — PENDING MANUAL

Jalankan pada disposable/non-production data:

- [ ] authorization Projects directory dan cross-tenant opacity;
- [ ] pilih Project satu kali, pindah section, back, hard reload, dan multi-tab;
- [ ] desktop dan mobile layout;
- [ ] parity Workforce, Assignment/PKWT, Roster, Attendance, Work Time, dan Payroll;
- [ ] Payroll blocker vs ready state dan approved-record immutability;
- [ ] Reports row sample dan Attendance CSV tidak membawa Site lain;
- [ ] catat defect, screenshot non-sensitive, browser/device, dan keputusan sign-off.

Keputusan release tetap `BLOCKED_PENDING_MANUAL_UAT` sampai checklist ditandatangani.
