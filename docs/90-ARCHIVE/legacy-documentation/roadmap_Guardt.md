---
title: "Roadmap Penyempurnaan Patroli Guard Tour"
document_type: archive
status: ARCHIVED
superseded_by: docs/05-MODULES/patrol-ops.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Roadmap Penyempurnaan Patroli Guard Tour

## Hasil Lacak Orphan / Mock / Logic Belum Nyambung
- **RESOLVED:** `Strict sequence validation` sudah terhubung ke validasi urutan scan.
  - `strict_mode=ON`: scan wajib urut.
  - `strict_mode=OFF`: scan boleh tidak urut, tetapi checkpoint yang sudah tervalidasi tidak boleh di-scan ulang.
- **RESOLVED:** Setup Guard Tour admin sudah dipertegas sebagai master site-level: tambah route wajib membawa checkpoint awal, sedangkan tambah checkpoint wajib memilih route yang sudah ada pada site tersebut.
- **RESOLVED:** Flow tiga dashboard disatukan: admin sebagai master setup, client sebagai kepanjangan tangan monitoring/management site, dan Employee V2 sebagai kepanjangan tangan operasional route, scanner, map, dan report.
- **MOCK:** pesan `Upgrade Pro+` sudah muncul di UI/API limit checkpoint, tetapi belum ada alur upgrade/billing/subscription yang bisa dijalankan pengguna dari modul patroli.
- **RESOLVED:** panel `Data Structure Snapshot` disembunyikan dari UI operasional pengguna.

## Kontrak Setup Site / Route / Checkpoint
- Guard Tour mengikat pada site.
- Dalam satu site dapat ada beberapa route.
- Dalam satu route dapat ada beberapa checkpoint.
- Route baru tidak boleh kosong: admin harus membuat checkpoint awal pada submit route.
- Penambahan checkpoint lanjutan harus memilih route tujuan dari daftar route pada site tersebut.
- Radius checkpoint pada setup admin otomatis dihitung dari akurasi GPS real perangkat dengan default 35m dan batas toleransi wajar 150m.
- Dashboard client dan Employee V2 harus membaca route/checkpoint dari sumber yang sama dengan dashboard admin agar status, scanner, map, dan report tetap sinkron.
- Dashboard client adalah perpanjangan tangan admin: setup client langsung menulis ke master route/checkpoint tanpa approval tambahan.
- Dashboard Employee V2 adalah perpanjangan tangan operasional: setup employee harus menjadi request permission dan baru diterapkan ke master setelah approval admin/client.

## Progress Label di UI (Masih Aktif)
- [x] Client Admin: label `Upgrade Pro+ = MOCK CTA` pada pesan limit checkpoint.
- [x] Dashboard Pegawai: label `Upgrade Pro+ (MOCK CTA)` pada hint batas checkpoint.

## Checkpoint Penyempurnaan Lanjutan
- [x] Sambungkan `strict_mode` ke validasi urutan scan (aturan urutan harus mengikuti nilai toggle).
- [x] Definisikan perilaku non-strict yang jelas (mis. tetap valid bila scan tidak berurutan, dengan konsekuensi status/progress terukur).
- [x] Tambahkan test matrix patroli: `strict on/off` x `selfie on/off` x `gps on/off` (lihat `patrol_test_matrix.md`).
- [ ] Sediakan alur upgrade nyata (route/API + UI action), atau ganti copy agar tidak menjadi CTA palsu.
- [x] Ubah `Data Structure Snapshot` menjadi panel operasional (filter, export, drilldown) atau sembunyikan dari pengguna non-teknis.
