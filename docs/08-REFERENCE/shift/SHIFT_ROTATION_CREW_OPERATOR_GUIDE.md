---
title: "Rotation & Crew Operator Guide"
document_type: reference
status: ACTIVE
module: shift-work-mode
last_verified: 2026-08-29
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Rotation & Crew Operator Guide

## Purpose

Panduan ini digunakan admin operasional untuk membuat roster berulang melalui **Rotasi &
Regu** tanpa memasukkan Shift per Employee/tanggal. Hasil akhirnya selalu roster individual
di `employee_rosters`; template dan Crew bukan schedule authority Attendance.

## Access

- HR admin berizin dapat mengelola Rotation dalam tenant.
- Client Admin berizin hanya dapat membuka Rotasi & Regu untuk Client miliknya.
- Client Admin tidak mendapat akses ke halaman admin lain atau tool roster daily/bulk/import.
- Permission yang diperlukan adalah `manage_schedule`.

Jika Client Admin tidak mempunyai `client_id`, jangan mencoba memakai akun Client lain.
Eskalasi ke HR/platform administrator untuk memperbaiki scope akun.

## Before Starting

Pastikan:

1. migration Rotation sudah berstatus applied;
2. Shift Master yang dibutuhkan aktif, termasuk Shift Off Day eksplisit;
3. Work Mode Policy aktif;
4. Client dan Site benar;
5. setiap Employee mempunyai tepat satu Assignment aktif pada tanggal yang dijadwalkan;
6. periode Assignment, Crew, dan Membership saling berpotongan;
7. roster existing/locked sudah ditinjau;
8. satu batch tidak melebihi 31 hari atau 3.100 Employee/tanggal.

## Standard Operating Flow

### 1. Create Rotation Template

Buka:

```text
HR Management -> Work Schedule -> Rotasi & Regu -> Template Rotasi
```

Isi nama, kode, panjang siklus, tanggal efektif, Client/Site bila diperlukan, dan Work Mode.
Template Client Admin otomatis dibatasi pada Client akun.

### 2. Fill Day Slots

Isi seluruh day slot sesuai urutan pola. Shift ID boleh berulang. Gunakan Shift Master
`is_off_day=true` untuk libur; slot kosong tidak berarti Off Day.

Periksa khusus:

- Shift overnight mempunyai waktu mulai lebih besar dari waktu selesai;
- Off Day ditandai eksplisit;
- jumlah slot sama dengan panjang siklus.

Setelah benar, aktifkan template. Template aktif immutable; perubahan berikutnya memakai versi
baru.

### 3. Create Crews

Buka tab **Crew & Membership**. Untuk setiap Crew isi:

- Client dan Site;
- template aktif;
- phase offset;
- tanggal efektif mulai/selesai;
- nama dan kode operasional.

Untuk transfer Site, buat Crew baru pada Site tujuan. Jangan mengubah Crew historis menjadi
Site baru.

### 4. Add Memberships

Pilih Crew dan Assignment Employee. Periode Membership wajib berada di dalam periode Crew dan
Assignment.

Kontrak transfer:

```text
hari terakhir Site lama -> membership lama + Assignment lama berakhir
hari pertama Site baru  -> membership baru + Assignment baru mulai
```

Jika ada gap atau overlap, perbaiki Assignment/Membership lebih dahulu. Rotation tidak boleh
menebak penempatan Employee.

### 5. Generate Preview

Buka **Generate Roster**, pilih template, Crew, periode, dan Work Mode, lalu buat preview.

Preview bersifat zero-write terhadap roster. Periksa summary:

- `would_create`: roster baru yang akan dibuat;
- `unchanged`: roster existing sudah sama;
- `existing_preserved`: roster existing berbeda tetapi tidak ditimpa;
- `locked_preserved`: roster locked tidak ditimpa;
- `error`: konflik yang memblokir Apply.

Jangan Apply bila status `blocked`. Perbaiki source data, lalu buat preview baru; jangan mengubah
evidence batch lama.

### 6. Apply

Apply hanya tersedia untuk persisted preview `dry_run_completed` dengan checksum yang masih
cocok. Konfirmasi jumlah candidate dan periode sebelum menekan Apply.

Apply bersifat:

- atomic: satu kegagalan membatalkan seluruh insert batch;
- idempotent: retry batch applied tidak membuat roster duplikat;
- non-overwrite: roster existing dan locked dipertahankan;
- traceable: setiap roster menyimpan `source=rotation_template` dan batch reference.

### 7. Verify and Lock

Setelah Apply:

1. buka kembali preview dari Batch History;
2. pastikan status `applied` dan tombol Apply tidak muncul;
3. periksa roster Employee/Site/tanggal pada surface roster existing;
4. lakukan proses review operasional;
5. gunakan lock roster existing setelah jadwal dinyatakan final.

Generate Roster biasa tidak membuat approval workflow; approval terpisah hanya
berlaku pada Perubahan Terjadwal di bawah ini.

## Perubahan Terjadwal untuk Tukar/Refresh Regu

Gunakan `Rotasi & Regu -> Perubahan Terjadwal` ketika perubahan membership berlaku
rutin ke depan, bukan hanya menggantikan Employee yang absen pada satu kejadian.

1. Pilih sumber permintaan Client, SO, atau refresh operasional dan tulis referensinya.
2. Tentukan tanggal efektif setelah hari ini dan horizon roster yang perlu direvisi
   (maksimal 31 hari).
3. Tambahkan satu atau banyak pasangan Anggota Sumber -> Regu Tujuan. Untuk tukar
   dua arah, masukkan kedua Employee sebagai dua baris.
4. Buat preview dan selesaikan semua blocker. Preview tidak mengubah data.
5. Actor lain berizin `manage_schedule` menyetujui request.
6. Approver yang sama menjalankan Apply. Retry aman dan tidak menggandakan membership
   atau roster.

Workflow ini tidak boleh dipakai untuk transfer Site/Client; ubah Assignment efektif
lebih dahulu. Roster manual, import, bulk, Penggantian, Final/published, atau yang
sudah dipakai Attendance dipertahankan dan memblokir apply atomik. Perubahan pola
atau fase seluruh Crew tetap memakai versi Template/Crew yang sesuai, bukan mutation
historis.

## Batch History and Audit Evidence

Batch History adalah evidence operator utama. Catat saat eskalasi:

- batch key;
- actor;
- waktu preview/apply;
- Client/Site dan periode;
- candidate/would-create/preserved/error count;
- source checksum;
- status akhir.

Audit yang diharapkan:

```text
shift_rotation_batch / DRY_RUN
employee_roster / CREATE (satu per roster baru)
shift_rotation_batch / APPLY
```

Batch applied harus mempunyai result persisted. Retry tidak menambah roster atau audit Apply
baru.

## Common Blockers

| Message/condition | Meaning | Operator action |
| --- | --- | --- |
| Assignment efektif tidak ditemukan | Assignment tidak aktif pada tanggal candidate | Perbaiki tanggal/status Assignment |
| Assignment overlap/ambigu | Lebih dari satu Assignment valid | Tutup overlap sebelum preview ulang |
| Assignment membership tidak sama | Membership masih menunjuk Assignment lama | Akhiri dan buat Membership baru |
| Employee memiliki lebih dari satu Crew | Membership overlap | Perbaiki effective range Crew/Membership |
| Source berubah setelah dry-run | Assignment, Crew, Shift, policy, atau roster berubah | Buat preview baru |
| Roster locked dipertahankan | Jadwal final tidak boleh ditimpa | Review manual; jangan membuka lock tanpa otorisasi |
| Melebihi 3.100 | Batch melampaui safety bound | Pecah berdasarkan periode/Site/Crew |
| Schema belum di-apply | Migration Rotation belum tersedia | Ikuti migration runbook |

## Safety Boundaries

- Jangan mengedit database langsung untuk memperbaiki preview.
- Jangan menghapus batch history sebagai cara retry.
- Jangan menafsirkan missing roster sebagai Off Day.
- Jangan mengubah Attendance resolver agar membaca template/Crew.
- Jangan melakukan schema rollback setelah data Rotation digunakan.
- Local automated evidence bukan bukti staging, production, atau physical device.

## Escalation Package

Saat melapor ke engineering, sertakan batch key, actor role, Client/Site, periode, screenshot
summary bila tersedia, pesan error lengkap, serta apakah source data berubah setelah preview.
Jangan menyertakan password, token, atau data pribadi yang tidak diperlukan.
