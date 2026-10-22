---
title: GMI Project Period Payroll Policy Form Checkpoint
document_type: evidence
status: EVIDENCE
module: payroll
concern: gmi-project-period-policy-form
owner: payroll
last_verified: 2026-10-22
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/payroll_setup_configuration.py
  - static/js/payroll_project_policy.js
  - static/js/payroll_setup_configuration.js
  - templates/dashboard/_payroll_design.html
  - tests/test_payroll_setup_configuration.py
  - tests/test_payroll_design_browser.py
---

# GMI Payroll — checkpoint form policy per Project/periode

Catatan ini adalah evidence implementasi lokal, bukan pengesahan policy bisnis atau
instruksi untuk menulis ke VPS. Di UI gunakan satu istilah **Project** untuk lokasi
operasional; identitas persistence tetap `sites.id`. Fokus UAT adalah lima Project
GMI berskema `MID_MONTH`, periode 16 April–15 Mei 2026.

## Yang selesai

- **Payroll → Setup Payroll → Policy efektif per Project & Periode** menyediakan form
  nyata untuk Project terpilih, walau extract tarif employee private belum tersedia.
- `GET/POST /api/payroll/setup/policy` menggunakan guard tenant/Project dan izin
  Payroll. Simpan menambah versi immutable berstatus `DRAFT` untuk periode 16–15;
  versi lama dan tautan tarif employee dipertahankan.
- Form mencatat Project Schedule terpisah dari Employee Schedule, status formula
  Corp Rate, treatment Daily/lembur eksternal, bukti sumber, tanggal bayar,
  masa pajak/BPJS, pembulatan, absen, metode/referensi PPh21, parameter lima
  program BPJS, serta penggunaan/referensi komponen. Status awal tetap open;
  tidak ada nominal atau formula Project lain yang disalin otomatis dari Excel.
- Register riwayat di bawah form menampilkan versi terbaru dan hitungan policy
  Project yang masih terbuka. Istilah UI memakai Project.
- Dokumentasi kanonis Payroll dan checklist roadmap aktif diperbarui. Blueprint
  dan dua workbook tetap menjadi referensi, tanpa mengubah sumber Excel.

## Verifikasi pada checkpoint implementasi

- `tests/test_payroll_setup_configuration.py`: **27 PASS, 0 FAIL, 0 SKIP**.
  Cakupan termasuk izin, status, versi usang, idempotensi, validasi BPJS,
  persistence dan pelestarian tautan Compensation.
- `tests/test_payroll_design_browser.py`: **5 PASS, 0 FAIL, 0 SKIP**.
  Form berhasil simpan, reload, dan memperbarui register pada browser fixture.
- `tests/test_payroll_project_scope.py` dan
  `tests/test_payroll_setup_identity.py`: **40 PASS, 0 FAIL, 0 SKIP**.
- `node --check` untuk dua berkas JavaScript Setup dan `git diff --check`: PASS.
  Semua tes di atas menggunakan fixture/database disposable; checkpoint ini tidak
  menyimpan nilai policy kelima Project ke database operasional lokal.

## Batas yang masih terbuka

- Status workbook `USER_CONFIRMED`, `OBSERVED_PATTERN`, `MIXED/OPEN`, dan
  `OPEN/VERIFY` adalah evidence sumber, bukan approval revision di aplikasi.
  Field yang observed/open harus tetap menunggu verifikasi owner sesuai
  [register keputusan](../08-REFERENCE/attendance-payroll/payroll-decision-signoff-register.md).
- Form hanya menyimpan draft. Tidak ada pengesahan formula/tarif, kalkulasi net,
  final Payroll run, perubahan VPS, atau deployment dalam checkpoint ini.
- Form saat ini dibatasi ke Project `MID_MONTH`; periodisasi skema lain perlu
  jalur yang benar sebelum dipakai di sini.
- Source-to-engine reconciliation dan binding revision policy yang terverifikasi
  ke snapshot kalkulasi belum selesai.

## Cara melanjutkan setelah rehat

1. Jalankan aplikasi lokal dengan `npm run dev`, masuk tenant GMI, buka
   **Payroll → Setup Payroll**, pilih satu dari lima Project, lalu periode **Mei 2026**.
2. Cocokkan tiap field dengan [blueprint](../06-EXECUTION/blueprint_finalisasi_modul_payroll_engine_hris_saas.md),
   [audit lima Project](../08-REFERENCE/attendance-payroll/sources/Payroll_5_Project_Audit_Codex_Reference.xlsx),
   dan extract private yang telah disiapkan. Simpan bukti/locator dan alasan revisi;
   jangan menyalin data personal ke dokumentasi repository.
3. Ulangi untuk kelima Project. Catat status per Project, field dan periode;
   biarkan formula/tarif/statutory yang belum terbukti sebagai
   `OBSERVED_PATTERN` atau `UNRESOLVED`.
4. Setelah review dan keputusan owner tersedia, lanjutkan binding policy revision
   ke reference snapshot dan rekonsiliasi source-to-engine. Ini **prioritas berikutnya**
   karena engine tidak boleh menganggap draft atau pola Excel sebagai policy final.

Pekerjaan implementasi berada di worktree lokal saat checkpoint ini dicatat;
tidak ada klaim commit, push, promosi `main`, ataupun deploy.
