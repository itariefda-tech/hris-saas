---
title: "HRIS GMI - Attendance & Leave System"
document_type: archive
status: ARCHIVED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# HRIS GMI - Attendance & Leave System

Dokumen ini menjadi ringkasan singkat untuk template dashboard.

## Roles (Final)

- hr_superadmin
- manager_operational
- supervisor
- admin_asistent
- employee

## Login (Seed)

Seed user nonaktif secara default. Set `ENABLE_SEED_DATA=1` dan isi `SEED_USERS_JSON` secara eksplisit untuk seed lokal/staging.
Reset password admin meminta password baru secara manual (tanpa default password).

## Catatan

- Auth UI tidak diubah.
- Settings hanya untuk HR Superadmin.
