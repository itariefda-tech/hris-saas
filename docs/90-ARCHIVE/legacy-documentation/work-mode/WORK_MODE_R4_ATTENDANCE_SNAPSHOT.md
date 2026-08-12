---
title: "WORKMODE-R4 — Attendance Work-Instance Snapshot"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/attendance.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# WORKMODE-R4 — Attendance Work-Instance Snapshot

Status: selesai

## Tujuan

Setiap instance kerja Attendance memakai Work Mode policy version dan behavioral
flags yang sama sejak check-in sampai checkout. Perubahan master policy setelah
check-in tidak boleh mengubah aturan instance yang sedang berjalan.

## Kontrak

- Employee Roster tetap menjadi sumber Daily Work Plan.
- Attendance menyimpan `work_mode_policy_id`,
  `work_mode_policy_version_id`, dan `work_mode_policy_snapshot`.
- `work_plan_snapshot` membawa snapshot yang sama bagi Attendance Event,
  correction, calculation, dan consumer berikutnya.
- Checkout membaca immutable Attendance snapshot milik check-in, bukan master
  Work Mode terbaru.
- Overnight checkout memakai business date check-in dan snapshot instance awal.
- Manual Attendance harus memiliki Roster atau immutable Attendance snapshot
  yang valid.
- Correction mempertahankan snapshot historis.
- Attendance historis tanpa snapshot tetap dapat dibaca, tetapi tidak boleh
  disintesis dari master terbaru atau menjadi sumber authoritative write baru.

## Perubahan data

Kolom additive pada `attendance`:

- `work_mode_policy_version_id INTEGER`
- `work_mode_policy_snapshot TEXT`

Kolom lama dipertahankan untuk kompatibilitas dan rollback.

## Operational readiness

```bash
.venv/bin/flask --app app:create_app \
  work-mode-attendance-readiness-report --json-output
```

Exit code `0` berarti instance canonical konsisten dan siap menuju R5. Data
historis tanpa `work_plan_snapshot` dilaporkan sebagai warning, bukan diisi
ulang secara spekulatif.

## Bukti regresi

- R0–R4 dan kompatibilitas Shift/Attendance: 63 test lulus.
- Cakupan R4: persistence version/flags, master mutation setelah check-in,
  checkout snapshot replay, overnight, manual approval, correction, invalid
  legacy snapshot, dan readiness CLI.

## Batas R4

R4 hanya membekukan dan menyebarkan keputusan Work Mode. Enforcement geofence,
selfie, task context, client context, dan approval di semua endpoint merupakan
lingkup WORKMODE-R5.
