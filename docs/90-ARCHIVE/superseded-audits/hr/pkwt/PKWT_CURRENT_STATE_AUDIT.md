---
title: "PKWT Current-State Audit"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/pkwt.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# PKWT Current-State Audit

## Ringkasan

Struktur kontrak parsial sudah ada pada `employee_contracts`: nomor, tipe, status, periode, dokumen, dan single-active flag. Struktur lama belum memiliki Assignment canonical, urutan PKWT, tanggal perjanjian, keputusan, H-98, snapshot dokumen, atau audit PKWT.

- NIK/nama canonical: `employees` (`nik`, `full_name`/`name`).
- KTP canonical: `employee_personal_profiles.national_id_number`, fallback `employees.ktp_number`.
- Alamat canonical: primary `employee_addresses`, fallback `employees.address`.
- Assignment canonical: `assignments.employee_id` (fallback identity email melalui `employee_user_id`), status `ACTIVE`.
- Project/client: `assignments.client_id -> clients`; penempatan: `assignments.site_id -> sites`; jabatan: `assignments.job_title`.
- Audit dan notification infrastructure tersedia, tetapi tidak ada lifecycle PKWT.
- Generator dokumen khusus PKWT sebelumnya belum tersedia.

## Keputusan

`employee_contracts` diperluas secara additive agar tidak membuat sumber kontrak kedua. Legacy rows tidak dihapus atau diubah. Assignment hanya direferensikan dan tidak dimutasi. Backfill otomatis tidak dilakukan karena relasi kontrak lama ke Assignment dapat ambigu.

## Risiko

Data lama tanpa `assignment_id` tetap valid sebagai legacy history tetapi bukan PKWT baru yang dapat diaktivasi. Isi klausul legal template perlu review legal.
