---
title: "WORKMODE-R7 — Legacy Assignment/Site Retirement"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/shift-work-mode.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# WORKMODE-R7 — Legacy Assignment/Site Retirement

Status: selesai

## Tujuan

Employee Roster menjadi satu-satunya authority Work Mode operasional.
Assignment, Pending Assignment, dan Site tetap menjadi owner organization dan
placement, tetapi tidak boleh membaca, menulis, atau menentukan Work Mode.

## Runtime contract

- Assignment writer mengabaikan `work_mode_policy_id` dan
  `default_work_mode`.
- Pending Assignment tidak menyimpan atau meneruskan Work Mode.
- Site create/update tidak menyimpan `work_mode`.
- Assignment/Site listing tidak memproyeksikan nilai Work Mode legacy.
- Attendance context memakai Assignment untuk placement saja.
- Daily Work Plan hanya membaca immutable Employee Roster snapshot.
- Payroll readiness memeriksa snapshot Work Mode Roster, bukan default
  Assignment.

Kolom lama belum dihapus secara fisik. Kolom dipertahankan dalam keadaan kosong
untuk rollback terkontrol dan kompatibilitas schema.

## Archive dan provenance

Sebelum nilai legacy dikosongkan, payload sumber lengkap disalin ke
`work_mode_legacy_archives` dengan:

- `source_table`;
- `source_id`;
- tenant;
- policy ID dan Work Mode lama;
- source payload JSON;
- provenance `WORKMODE-R7`;
- waktu archive.

Adapter `_work_mode_legacy_archive_rows()` hanya tersedia untuk audit/rollback
dan tidak dipanggil resolver runtime.

## Operational command

Read-only:

```bash
.venv/bin/flask --app app:create_app \
  work-mode-legacy-readiness-report --json-output
```

Archive dan retirement:

```bash
.venv/bin/flask --app app:create_app \
  work-mode-legacy-readiness-report --apply-retirement --json-output
```

Database aktual saat cutover:

- 2 Assignment diarsipkan;
- 0 Pending Assignment;
- 3 Site diarsipkan;
- total archive 5;
- legacy row tersisa 0;
- blocker 0;
- `ready_for_r8=true`.

## Bukti regresi

- Assignment/Site writer tidak menyimpan Work Mode;
- ketiga sumber legacy diarsipkan dengan provenance;
- mutation Assignment/Site tidak mengubah resolved Roster;
- compatibility adapter membaca archive tanpa menjadi fallback;
- readiness CLI;
- scoped regression Work Mode, Shift, Attendance, Movement, dan Rehire:
  92 test lulus.

Suite `test_workforce_saas_phase2_3_baseline.py` masih memuat kontrak fase lama
yang mengharuskan Assignment/Site/legacy Shift menjadi authority. Suite tersebut
tidak dipakai sebagai acceptance R7 karena bertentangan dengan cutover
WORKMODE-R3 sampai R7; modernisasi fixture/suite legacy perlu dilakukan sebagai
pekerjaan test-debt terpisah tanpa menghidupkan kembali dual authority.

## Rollback

Rollback tidak boleh mengaktifkan fallback secara diam-diam. Operator dapat
membaca archive berdasarkan source table/ID, kemudian menjalankan prosedur
restore eksplisit setelah capability flag dan regression lama disiapkan.
