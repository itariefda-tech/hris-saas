---
title: Project Workspace
document_type: canonical
status: ACTIVE
module: project-workspace
owner: application-navigation
last_verified: 2026-09-07
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - project_workspace/context.py
  - project_workspace/queries.py
  - templates/dashboard/projects/
  - tests/test_project_workspace.py
---

# Project Workspace

Project Workspace adalah application context dan multi-entrypoint UI untuk operasi
berdasarkan satu lokasi. Pada konteks outsourcing, label Project memakai identity
canonical `sites.id`; Client tetap owner customer/komersial yang terpisah.

## Boundary

- URL `/dashboard/admin/projects/<site_id>/...` adalah source context bookmarkable.
- Resolver server-side wajib memvalidasi tenant, Site, Client scope, Supervisor Site
  mapping, role, dan permission sebelum projection atau deep-link diberikan.
- Cross-tenant Site diperlakukan sebagai not found; resource-scope denial menghasilkan
  forbidden tanpa membocorkan data Project lain.
- Workspace tidak memiliki schema bisnis, migration, canonical writer, atau persistence
  context sendiri.
- Assignment, PKWT, Position, Roster, Attendance, Work Time, Payroll, dan report tetap
  dimiliki module canonical masing-masing.

## Runtime tersedia

Batch 1 menyediakan directory authorized Sites, header context Client + Site, Overview
readiness computed, Workforce read projection, Position summary, Project Setup read view,
serta scoped deep-link ke Assignment dan PKWT canonical. Batch 2 menambahkan Scheduling
projection per bulan, Roster/publication readiness, Attendance event/calculation projection
per tanggal, serta scoped canonical entrypoint untuk Shift, Work Rules, Roster/Rotation,
Attendance correction, dan Leave approval. Batch 3 menambahkan Work Time projection per
periode untuk Timesheet/Overtime version, approval, dan lock state; Exceptions serta
Reconciliation tetap scoped deep-link. Payroll readiness menjelaskan blocker dari Roster,
Attendance Calculation, approved/locked Timesheet, locked Overtime period, dan official
Payroll source sebelum entrypoint ke Payroll canonical tersedia. Global module tetap
tersedia.

Workforce projection hanya membaca Assignment efektif pada exact tenant + `site_id`,
memakai `employees.id` sebagai identity Employee, dan tidak membuat relation Project baru.

## Current limitation

Batch 4 menambahkan Project Reports read projection untuk Workforce/Assignment/PKWT,
Attendance, Work Time, dan Payroll authority, plus Attendance CSV exact Site. Advanced
report yang belum mempunyai reusable boundary tetap scoped deep-link. Acceptance visual
desktop/mobile, Switch Project, hard reload, serta parity operator berstatus
`PENDING MANUAL`; belum ada deployment production.

Versi pertama ini masih mempunyai scoped deep-link dan belum merupakan multi-entrypoint
mutation penuh. Concern lanjutan adalah reusable canonical form/action agar setiap Project
memiliki Workforce experience sendiri tanpa membuat schema atau business writer kedua.

Execution progress dan evidence berada di
[project-workspace.md](../06-EXECUTION/active-roadmaps/project-workspace.md).
