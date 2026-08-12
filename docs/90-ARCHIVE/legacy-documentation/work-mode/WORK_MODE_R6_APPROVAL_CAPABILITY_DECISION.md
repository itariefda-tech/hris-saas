---
title: "WORKMODE-R6 — Approval Capability Decision"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/shift-work-mode.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# WORKMODE-R6 — Approval Capability Decision

Status: selesai  
Keputusan: **retire capability**

## Keputusan

`requires_approval` tidak diaktifkan sebagai capability Work Mode. Audit tidak
menemukan kontrak workflow yang cukup untuk mengaktifkannya dengan aman:

- tidak ada Work Mode approval request entity;
- tidak ada status transition khusus Roster/Attendance;
- tidak ada permission requester dan approver khusus;
- tidak ada SLA/escalation;
- tidak ada linkage approval ID pada Attendance work instance.

Generic Movement approval tidak dipakai ulang karena lifecycle dan domain
transaction-nya berbeda.

## Perilaku setelah R6

- Checkbox `requires_approval` tidak ditampilkan pada Work Mode Setup.
- Form/API internal menolak usaha mengaktifkan flag dengan pesan eksplisit.
- Policy baru dan versi policy baru selalu menyimpan `requires_approval=0`.
- Runtime Attendance tidak membuat status approval palsu.
- Snapshot historis yang pernah berisi `requires_approval=true` tetap disimpan
  apa adanya untuk audit.
- Retirement data lama membuat policy version baru bernilai `0`; versi lama
  di-retire, bukan diubah in-place.

## Migration dan readiness

Pemeriksaan read-only:

```bash
.venv/bin/flask --app app:create_app \
  work-mode-approval-readiness-report --json-output
```

Jika ditemukan policy aktif lama dengan flag approval:

```bash
.venv/bin/flask --app app:create_app \
  work-mode-approval-readiness-report --apply-retirement --json-output
```

Database aktual pada penyelesaian R6:

- decision `retire`;
- capability disabled;
- 0 policy perlu dimigrasikan;
- 0 blocker;
- `ready_for_r7=true`.

## Bukti regresi

- form dan direct writer menolak flag approval;
- UI tidak memiliki checkbox atau status approval semu;
- migration membuat versi baru dan menjaga versi historis;
- readiness CLI;
- regresi gabungan R0–R6 dan Shift/Attendance: 77 test lulus.

## Syarat reaktivasi masa depan

Flag hanya boleh diperkenalkan kembali melalui capability baru yang menyediakan
entity request, requester/approver RBAC, state machine, linkage Roster dan
Attendance, SLA/escalation, audit, serta strategi rollback. Reaktivasi bukan
sekadar menampilkan kembali checkbox.
