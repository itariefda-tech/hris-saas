---
title: "WORKMODE-R5 — Enforcement Decision Table"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/shift-work-mode.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# WORKMODE-R5 — Enforcement Decision Table

Status: selesai

## Tujuan

Readiness UI, check-in, dan checkout memakai satu decision table backend untuk
menentukan metode yang diizinkan serta requirement Work Mode. Tidak ada lagi
interpretasi behavioral flag yang berbeda antar-endpoint.

## Decision table

| Rule | Keputusan |
| --- | --- |
| `requires_site_geofence` | GPS wajib valid dan berada di radius Site. Konfigurasi koordinat/radius Site yang kosong menjadi blocker. |
| `allows_mobile_gps` | GPS di luar geofence hanya tersedia bila flag ini aktif. |
| `requires_selfie` | Requirement efektif adalah Work Mode **OR** Attendance Policy. Metode harus `gps_selfie`. |
| `requires_task_context` | `mobile_task_context` atau `work_context` wajib terisi. |
| `requires_client_context` | `client_visit_context` wajib terisi. |
| QR + geofence | QR yang valid dan site-scoped menjadi pengganti bukti GPS/radius. |
| QR + selfie wajib | Ditolak karena flow QR saat ini tidak menyediakan bukti selfie canonical. |
| `requires_approval` | Belum dienforce pada R5; keputusan capability tetap milik WORKMODE-R6. |

## Kontrak rejection

Semua rejection dari decision table menghasilkan:

- HTTP response dengan `data.code`;
- payload `work_mode_decision`;
- audit log action `WORK_MODE_REJECTED`;
- policy ID/version, Work Mode, method, action, dan reason code pada detail audit.

Reason code utama:

- `gps_not_allowed`
- `mobile_gps_not_allowed`
- `gps_required`
- `gps_invalid`
- `outside_site_geofence`
- `site_geofence_missing`
- `qr_not_allowed`
- `qr_selfie_unsupported`
- `selfie_method_required`
- `selfie_required`
- `task_context_required`
- `client_context_required`

## Operational readiness

```bash
.venv/bin/flask --app app:create_app \
  work-mode-enforcement-readiness-report --json-output
```

Database aktual saat penyelesaian R5:

- 5 policy version aktif diperiksa;
- 0 blocker;
- 0 warning;
- `ready_for_r6=true`.

## Bukti regresi

- Matriks positif ONSITE, REMOTE, dan CLIENT_VISIT.
- Matriks negatif mobile GPS, geofence, QR+selfie, task context, dan client context.
- Reason code dan audit rejection.
- Readiness CLI.
- Regresi gabungan R0–R5, Shift resolver/cutover, dan Attendance Calculation:
  73 test lulus.

## Batas R5

Approval workflow tidak diaktifkan diam-diam. WORKMODE-R6 harus memutuskan untuk
menyediakan capability approval lengkap atau me-retire flag
`requires_approval`.
