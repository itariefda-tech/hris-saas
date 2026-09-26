---
title: "Flow Penutupan Absensi dan Payroll Cutoff"
document_type: reference
status: ACTIVE
module: attendance
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Dokumen ini menjelaskan cutoff runtime existing
> (`_payroll_cycle_cutoff_config`, `_canonical_payroll_authority` di `app.py`).
> Arah pay-cycle GMI per Site dan tanggal settlement mengikuti
> [roadmap GMI](../../06-EXECUTION/active-roadmaps/real-gmi-payroll.md); persetujuan
> desain tersebut belum mengubah konfigurasi tenant-wide existing.

# Flow Penutupan Absensi dan Payroll Cutoff

## Tujuan

Payroll Cutoff menentukan batas akhir data Attendance yang boleh masuk ke suatu periode penggajian. Konfigurasi ini merupakan bagian dari domain Payroll, bukan Attendance Policy atau Shift.

Shift tetap menjadi sumber jam kerja dan minimum durasi. Attendance Policy tetap mengatur metode dan kontrol presensi. Skema gaji menentukan rentang periode serta cutoff yang digunakan Payroll.

## Lokasi Konfigurasi

```text
Payroll
└── Skema Gaji & Cutoff
```

Konfigurasi disimpan per tenant agar seluruh employee dalam tenant memakai definisi periode Payroll yang konsisten.

## Konfigurasi

| Field | Fungsi |
|---|---|
| Skema Gaji | Menentukan periode akhir bulan atau tengah bulan |
| Tanggal Cutoff | Menentukan tanggal batas Attendance |
| Jam Cutoff | Menentukan waktu tepat periode masuk tahap review |
| Masa Review | Waktu untuk koreksi sebelum penutupan final oleh HR |
| Berlaku Mulai | Tanggal efektif konfigurasi |
| Saat Cutoff Tercapai | Saat ini selalu masuk `REVIEW`, tidak langsung ditutup otomatis |

Nilai `cutoff_day = 0` berarti hari terakhir pada bulan tersebut.

## Skema Akhir Bulan

```text
Periode Attendance : tanggal 1 sampai akhir bulan
Cutoff default      : hari terakhir bulan pukul 23:59
```

Contoh:

```text
Periode             : 1–31 Agustus 2026
Cutoff               : 31 Agustus 2026 23:59
Mulai review         : setelah cutoff tercapai
```

## Skema Tengah Bulan

```text
Periode Attendance : tanggal 16 bulan sebelumnya sampai tanggal 15
Cutoff default      : tanggal 15 pukul 23:59
```

Contoh:

```text
Periode             : 16 Juli–15 Agustus 2026
Cutoff               : 15 Agustus 2026 23:59
Mulai review         : setelah cutoff tercapai
```

## Status dan Transisi

```text
OPEN
  ↓ cutoff tercapai
REVIEW
  ↓ koreksi Attendance selesai
ATTENDANCE_LOCKED
  ↓ Timesheet dihasilkan dan disetujui
TIMESHEET_LOCKED
  ↓ seluruh Overtime diselesaikan
OVERTIME_LOCKED
  ↓ seluruh sumber canonical valid
READY_FOR_PAYROLL
  ↓ Payroll dibuat dan disetujui
PAYROLL_PROCESSED
  ↓ periode ditutup
CLOSED
```

Implementasi saat ini menghitung status waktu sebagai berikut:

```text
business_datetime < cutoff_at  → OPEN
business_datetime >= cutoff_at → REVIEW
```

## Flow Operasional

```text
Skema Gaji & Cutoff aktif
        ↓
Attendance berjalan selama periode OPEN
        ↓
Tanggal dan jam cutoff tercapai
        ↓
Periode masuk REVIEW
        ↓
HR memeriksa missing punch, keterlambatan, izin, dan koreksi
        ↓
Attendance Calculation dibuat final/locked
        ↓
Timesheet dibuat, direview, dan approved/locked
        ↓
Overtime request diselesaikan
        ↓
Overtime Period dikunci
        ↓
Payroll memperoleh canonical authority
        ↓
Generate dan approve Payroll
```

## Aturan Pengaman

1. Payroll tidak boleh diproses ketika status cutoff masih `OPEN`.
2. Cutoff tidak langsung menghapus atau mengubah record Attendance.
3. Cutoff tidak langsung menutup periode secara final.
4. Setelah cutoff, periode masuk `REVIEW` agar HR masih dapat menyelesaikan koreksi.
5. Payroll hanya memakai Timesheet yang `approved` dan `locked`.
6. Payroll hanya memakai Overtime Period yang `locked`.
7. Jika sumber canonical berubah atau lock tidak valid, approval Payroll harus ditolak.
8. Semua perubahan konfigurasi Skema Gaji & Cutoff dicatat dalam audit log.

## Relasi dengan Modul Lain

```text
Shift Setup
  └── jam kerja, grace, minimum durasi

Attendance Policy
  └── GPS, QR, selfie, durasi override, dan kontrol presensi

Payroll Skema & Cutoff
  └── periode penggajian, tanggal cutoff, jam cutoff, masa review

Timesheet
  └── ringkasan canonical Attendance yang disetujui dan dikunci

Overtime
  └── request dan calculation yang diselesaikan sebelum period lock

Payroll
  └── hanya memproses Timesheet dan Overtime yang sudah locked
```

## Kondisi Implementasi Saat Ini

Sudah tersedia:

- konfigurasi tenant-wide Skema Gaji & Cutoff pada halaman Payroll;
- periode akhir bulan dan tengah bulan;
- evaluasi waktu `OPEN` menjadi `REVIEW`;
- pemblokiran proses Payroll sebelum cutoff;
- syarat Timesheet approved/locked;
- syarat Overtime Period locked;
- audit perubahan konfigurasi.

Tahap lanjutan:

- UI daftar periode Payroll beserta status lifecycle lengkap;
- tombol eksplisit `Close Attendance Period` setelah masa review;
- scheduler untuk mengevaluasi cutoff tanpa menunggu request aplikasi;
- notifikasi HR menjelang dan saat cutoff;
- mekanisme reopen dengan alasan dan audit trail;
- override cutoff terbatas per client/site jika kebutuhan bisnis mengharuskan.

## Non-Goals

Cutoff tidak boleh secara otomatis:

- menghapus Attendance;
- menonaktifkan Employee atau User;
- mengakhiri Assignment;
- menyetujui koreksi Attendance;
- menyetujui Timesheet atau Overtime;
- membayar Payroll tanpa approval.
