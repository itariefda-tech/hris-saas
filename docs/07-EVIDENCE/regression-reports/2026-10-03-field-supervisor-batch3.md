---
title: Field Supervisor Batch 3 Shift Swap Evidence
document_type: evidence
status: COMPLETE_LOCAL
module: roster-mobile-approval
last_verified: 2026-10-03
---

# Field Supervisor Batch 3 — Tukar Tugas

## Hasil

F6 menyediakan pengajuan tukar tugas oleh Employee Android, consent Employee pasangan,
keputusan DANRU pada dashboard Employee, dan fallback Superadmin/Manager Ops pada
control plane. `employee_rosters` tetap owner jadwal. Request dan event hanya menyimpan
lifecycle, snapshot, checksum, actor, serta hasil sebelum/sesudah.

Kontrak D6-01–D6-10 diterapkan: cut-off 12 jam, satu Site, lintas Crew bila eligible,
fallback konflik mandat, guard Assignment/overlap/istirahat/lock/publication/Attendance,
Apply semua baris dalam satu transaksi, emergency melalui Duty Coverage, no-show dinilai
terhadap roster baru, reversal sebagai request baru, dan Leave tetap workflow terpisah.

Untuk pertukaran beda tanggal, kedua Employee harus memiliki roster pada masing-masing
tanggal. Dengan demikian satu operasi dapat mengubah empat baris secara atomik: roster
A dan B pada tanggal pertama serta roster A dan B pada tanggal kedua.

## Verification lokal

- `python -m pytest tests/test_shift_swap_f6.py -q`: 6 PASS, 0 FAIL, 0 SKIP.
- Forced failure pada update kedua membuktikan keempat roster kembali ke snapshot awal.
- Mobile HTTP membuktikan options, create, history, dan status `PENDING_PARTNER`.
- Combined Approval Routing, Batch 2, mobile integration, dan F6: 29 PASS,
  0 FAIL, 0 SKIP. Focused F6 sesudah penambahan HTTP fallback pusat: 6 PASS.
- Android `compileDebugKotlin` dan `testDebugUnitTest`: BUILD SUCCESSFUL.
- Android `assembleDebug` dan `lintDebug`: BUILD SUCCESSFUL.
- `py_compile` dan `git diff --check`: PASS.

## Batas bukti

Belum ada instrumentation dua perangkat atau UAT perangkat fisik. Aktivasi feature flag,
policy tenant, dan mandat Site bukan bagian migration otomatis. Deployment dan migration
live dicatat terpisah karena membutuhkan backup, preflight, integrity, dan health evidence.

## Recovery

Migration hanya additive. Sebelum policy aktif, tabel baru tidak mengubah roster. Sesudah
Apply, jadwal tidak dikembalikan dengan overwrite histori; operator membuat pengajuan baru.
Rollback aplikasi memakai image sebelumnya, sedangkan database dipulihkan hanya melalui
backup yang dipilih secara eksplisit bila terjadi insiden data.
