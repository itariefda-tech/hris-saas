---
title: "Audit 2 - Karena Lemot Employee V2"
document_type: archive
status: ARCHIVED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Audit 2 - Karena Lemot Employee V2

Tanggal: 2026-05-24

## Tujuan

Employee V2 sedang disiapkan untuk transisi swap antar halaman child/sub di dalam group. Karena efek swap sangat sensitif terhadap loading yang berat, perbaikan tahap ini fokus mengurangi beban render, mengurangi CSS/JS yang tidak perlu, dan menjaga navigasi tetap terasa seperti mobile app.

## Masalah yang Ditemukan

- Background berubah-ubah per group sehingga browser melakukan style recalculation dan repaint visual yang tidak perlu.
- Dekorasi background sebelumnya tersebar di beberapa group, membuat halaman terasa tidak konsisten dan lebih berat.
- CSS Employee V2 terlalu besar dan banyak rule group spesifik ikut terbawa ke semua halaman.
- Beberapa listener/prefetch berjalan terlalu agresif, terutama saat sentuhan awal, sehingga bisa terasa berat di perangkat mobile.
- Navigasi child/sub perlu dibatasi hanya di dalam group. Pindah group tetap harus lewat floating bottom nav.
- Beberapa group, terutama Attendance dan HRD Archive & Setting, punya potensi perang CSS antara rule parent, rule mobile, dan rule hasil split CSS.
- Attendance sempat punya rule mobile yang mengubah menu child/sub kembali menjadi 1 kolom dan tinggi besar.
- HRD Archive & Setting punya selector compact khusus yang bergantung pada class tertentu, sehingga mudah kalah oleh rule global bila urutan CSS berubah.

## Perbaikan yang Sudah Dilakukan

- Background Employee V2 disatukan menjadi satu sumber warna dan satu layer siluet bersama.
- Siluet tetap dipertahankan agar background tidak polos, tetapi tidak lagi berganti-ganti per group.
- Cache version asset Employee V2 diselaraskan agar browser tidak memuat variasi file yang tidak perlu.
- Prefetch dibuat lebih hemat dengan cache in-flight dan tidak berjalan terlalu agresif saat touch awal.
- Swap navigation dibatasi hanya untuk halaman dalam group yang sama.
- Pending state swap dibuat ringan agar transisi tidak terasa seperti full reload.
- Runtime JS dipilah agar fitur group tertentu tidak aktif di group lain yang tidak membutuhkan.
- CSS Employee V2 dipisah menjadi file group:
  - `employee_v2.css` sebagai shared/core.
  - `employee_v2.attendance.css` untuk Attendance.
  - `employee_v2.patrol.css` untuk Patrol/Guard Tour.
  - `employee_v2.personal.css` untuk HRD Archive & Setting.
- Ukuran CSS utama turun dari sekitar 266 KB menjadi sekitar 135 KB.
- File group hasil split tetap dijaga dengan budget ukuran agar tidak kembali membengkak.

## Perbaikan UI yang Terkait

- Facilities 20 menu di dashboard utama diubah menjadi animated dot launcher.
- Grid facilities disesuaikan menjadi 5 kolom x 4 baris.
- Border radius KPI card besar dan box icon facilities diperhalus.
- Ukuran icon dan lingkaran facilities dibesarkan agar padding tidak terasa terlalu jauh.
- Background group Employee V2 dibuat konsisten dengan dekor siluet yang sama.

## Guardrail Transisi Swap

- Transisi swap hanya untuk perpindahan child/sub page di dalam group.
- Pindah ke group lain tetap melalui floating bottom nav.
- Fix performa diutamakan lewat CSS dan pembatasan runtime, bukan menambah animasi berat.
- Rule baru untuk Attendance dan HRD Archive & Setting harus ringan: fixed dimension, grid kecil, icon mask, tanpa layout thrash.

## Verifikasi yang Sudah Dilakukan

- Test Employee V2 asset dan guardrail CSS/JS sudah dijalankan.
- Test Attendance subpage render sudah dijalankan.
- Test Personal Center payload sudah dijalankan.
- Test field polish, accessibility, offline state, dan asset budget sudah dijalankan.

## Risiko yang Masih Perlu Dipantau

- Perlu cek visual langsung di browser mobile width setelah perubahan CSS child/sub button.
- Group yang punya CSS sangat spesifik masih bisa memunculkan konflik jika selector baru ditambah tanpa batas body/group.
- Animasi swap akan terlihat buruk jika ada fitur baru yang menambah request berat saat klik child/sub.
- Asset gambar atau dekor baru sebaiknya tidak ditambahkan dulu sebelum swap transition benar-benar stabil.

## Saran Tahap Berikutnya

- Audit lagi file JS `employee_v2_pages.js` untuk memecah handler yang hanya dipakai group tertentu.
- Tambahkan visual smoke test untuk mobile width Attendance dan HRD Archive & Setting.
- Setelah layout child/sub stabil, baru implement efek swap gesture/style mobile antar halaman dalam group.
- Ukur ulang waktu render setelah swap aktif, terutama di perangkat mobile nyata.
