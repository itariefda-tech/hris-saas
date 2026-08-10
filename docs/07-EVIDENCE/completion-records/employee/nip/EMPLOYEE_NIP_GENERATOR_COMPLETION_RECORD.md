---
title: "Employee NIP Generator Completion Record"
document_type: evidence
status: HISTORICAL
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
authority: evidence-only
---

> Evidence only. Verify current behavior against canonical documentation, code, schema, migrations, and tests.

# Employee NIP Generator Completion Record

## Delivered

- Schema additive: metadata NIP employee, global sequence, dan reservation ledger.
- Endpoint `POST /api/employees/nip/generate`.
- Tombol kecil Generate di field NIP create/edit Admin.
- Modal tanggal pertama masuk, kelompok employee, preview, loading/error/success, konfirmasi regenerate, dan responsive layout.
- Manual override tetap tersedia; nilai manual pada field saat Save mengalahkan hasil generator.
- Audit events `EMPLOYEE_NIP_GENERATED`, `EMPLOYEE_NIP_REGENERATED`, dan `EMPLOYEE_NIP_ASSIGNED`.
- Validasi tanggal, kelompok, status konfigurasi, panjang sequence, collision, dan permission.
- Targeted tests untuk format, dua kelompok, sequence lintas tanggal/kelompok, invalid input, concurrency, dan contract UI.

## Database and sequence strategy

Sequence menggunakan reservasi saat Generate dalam `BEGIN IMMEDIATE`. Gap sequence adalah keputusan sadar dan diperbolehkan. Metadata NIP disimpan setelah employee disimpan; `ktp_number` tidak berubah.

## Risks remaining

- `employees.nik` tetap compatibility legacy dan belum di-rename karena cakupan consumer luas.
- Kode kelompok masih config canonical terpusat di aplikasi; belum tersedia CRUD master data.
- Reservasi yang tidak terpakai disimpan sebagai audit ledger dan belum memiliki layar administrasi.

## Non-goals

Recruitment, assignment, PKWT, payroll, attendance, roster, shift, logistics, movement, rehire, resign, import massal, dan perubahan nomor KTP tidak diubah.
