---
title: Project Workspace F05-F09 implementation and audit closure register
document_type: evidence
status: IN_REVIEW
module: cross-domain
last_verified: 2026-09-28
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - project_workspace/queries.py
  - templates/dashboard/projects/workspace.html
  - templates/dashboard/projects/_nav.html
  - templates/dashboard/projects/_attendance_pagination.html
  - templates/dashboard/projects/_attendance_exports.html
  - templates/dashboard/projects/_operational_header.html
  - tests/test_project_workspace_audit_completion.py
  - tests/test_project_workspace_priority_fixes.py
  - tests/test_project_workspace.py
  - tests/test_project_presence.py
  - tests/project_presence.test.cjs
  - tests/project_rule_panels.test.cjs
---

# Project Workspace: penyelesaian source F05–F09

## Scope, keputusan, dan batas acceptance

Pengguna mengotorisasi F05–F09 sekaligus dan meminta semua temuan audit ditangani.
Batch ini melengkapi perbaikan F01–F04 yang sudah berada pada dirty worktree dev;
tidak membuang atau menimpa pekerjaan sebelumnya. Baseline HEAD tetap
`2448f94a0567a928f94b62e9e2e04cbcc3b0b925`; tidak ada commit/push, promotion,
deployment, migration, atau penggunaan data operasional.

Keputusan tidak mengubah kebijakan bisnis:

- Belum check-in disebut **Belum Hadir**, bukan Alpa final. Tidak membuat kebijakan
  absence, pemotongan gaji, atau authority Payroll baru.
- Overview memakai tanggal aktual zona Site; Reports memiliki filter historis
  tersendiri. Bukan implementasi baru analytics/Advanced Reports.
- Batas 5.000 baris per CSV dipertahankan. Hasil besar dibagi secara eksplisit
  dengan metadata kelengkapan, bukan menaikkan batas diam-diam.
- Kegagalan query berarti unavailable, bukan nol atau keadaan sehat.

Status source seluruh F01–F09 sudah memiliki implementasi dan regression coverage.
**Belum DONE end-to-end / belum production-ready:** browser UAT masih terblokir.
Tidak ada pengesahan business policy baru yang dibutuhkan untuk keputusan di atas.
Fitur lain yang berstatus partial pada audit baseline tidak otomatis menjadi lengkap
karena sembilan defect ini diperbaiki.

## Register perbaikan

- **F01 — permission Overview/Reports:** guard query dan tampilan per-domain tetap
  aktif; export memerlukan Reports + Attendance. Batch ini juga menyembunyikan
  tautan export pada Attendance ketika permission Reports tidak tersedia.
  Detail awal: [log prioritas tinggi](20260928-project-workspace-priority-fixes.md).
- **F02 — containment Break/Holiday:** exact tenant/Site adapter tetap memakai
  writer canonical; sibling/Tenant-wide mutation ditolak. Regression CRUD,
  persistence/reload, CSRF, dan panel JS dijalankan ulang.
- **F03 — Payroll readiness:** cohort dan kelengkapan per employee, period,
  Timesheet/OT lock/version tetap diperiksa; bukan sekadar jumlah record.
  Downstream authority Attendance → Timesheet → Overtime → Payroll tidak berubah.
- **F04 — refresh:** polling, timeout, retry, missing optional node, duplicate init,
  pagehide/pageshow dan stale-response guard dipertahankan.
  Detail awal: [log F04](20260928-project-workspace-f04-live-refresh.md).
- **F05 — arti metrik:** internal key menjadi `not_arrived_today`, label
  Belum Hadir beserta keterangan bukan keputusan Alpa. Roster tanpa check-in dan
  tanpa approved Leave menghasilkan Belum Hadir=1 tanpa menghasilkan keputusan Alpa.
- **F06 — Reports:** cabang Reports terpisah dari Overview; tab Reports mengikuti
  permission dan memberi penanda halaman aktif. Overview menyediakan
  Buka Reports; Reports berisi filter, tabel/projection, pagination dan export,
  tanpa tombol Advanced Reports yang kembali ke halaman sendiri.
- **F07 — kelengkapan:** 100 row/halaman, jumlah total/rentang/nomor halaman,
  prev/next mempertahankan Site, tanggal, periode, dan batas ID. Export tanpa
  pemilihan bagian di atas 5.000 row menghasilkan HTTP 400 dengan tautan Reports.
  Bagian bernomor dapat diunduh seluruhnya; bagian kedua dan seterusnya wajib
  memakai cutoff yang sama. Filename, CSV title, HTTP headers, dan audit metadata
  memuat kelengkapan. Event ID ditambahkan untuk rekonsiliasi, formula guard tetap.
- **F08 — kegagalan query:** setiap kelompok query Overview mengeluarkan status
  unavailable; angka gagal = null/—, trend/feed/alerts menampilkan error yang
  berbeda dari hasil kosong. Retry tersedia. Kegagalan Workforce juga tidak
  menjadi headcount nol/posisi kosong sehat. Header presence gagal = unavailable
  dan API HTTP 503 agar poller retry. Logging hanya metric code + exception type.
- **F09 — tanggal:** Overview dan header memakai tanggal Site aktual; default
  tanggal/periode Reports juga memakai zona Site. Filter historis tidak
  mengubah KPI "Hari Ini". Detail Attendance dari Overview menuju hari aktual.
  Reports menampilkan rentang aktual (maksimal 31 hari), Workforce efektif pada
  akhir rentang, dan bulan Work Time/Payroll secara eksplisit.

## Trace dan model data

Overview GET → exact Project resolver + permission → Site-local clock →
read-only per-domain projection → nilai atau unavailable → Jinja → retry GET.
Header GET/API memakai live presence canonical; API error 503 → poller existing
menampilkan — → retry otomatis. Reload tidak mengubah facts.

Reports/Attendance GET → resolver + domain guard → normalized date filter →
maximum event ID (atau cutoff tautan) → scoped count + ordered page →
tabel + next/previous + tautan bagian CSV.
CSV GET → dua permission → scoped count/page maksimum 5.000 → completeness gate →
formula-safe CSV + identity + part metadata + audit event.

Pagination/export mengurutkan event ID descending dan membatasi ID maksimum.
Event yang masuk sesudah cutoff tidak menggeser bagian berikutnya. Ini **bukan
snapshot historis immutable**: koreksi pada record lama tetap berasal dari domain
canonical. UI dan [kontrak Reporting](../../05-MODULES/reporting.md) menjelaskan
batas ini; tidak membuat tabel snapshot/export job/owner baru.

## Log verifikasi

Semua tes memakai Python venv HRIS, `ENABLE_SEED_DATA=0`, bootstrap DB baru dan
fixture disposable di `.tmp-project-completion-20260928`. Tidak ada database nyata.

1. Regresi Project existing + priority fixes + presence:
   **52 PASS, 0 FAIL, 0 SKIP**, 338.30 detik.
2. Suite F05–F09 awal: **7 PASS, 1 FAIL, 0 SKIP**, 61.40 detik.
   Failure berada pada fixture bulk event: field wajib `raw_payload_json` belum
   diisi. Fixture diperbaiki dengan payload sintetis kosong; constraint dan
   assertion aplikasi tidak diubah.
3. Rerun suite F05–F09: **8 PASS, 0 FAIL, 0 SKIP**, 85.56 detik.
   Bukti mesin: `.tmp-project-completion-20260928/completion.xml`.
   Mencakup 5.002 event own-Site, sibling/foreign exclusion, event baru setelah
   cutoff, 51 halaman tanpa gap/duplikasi, CSV 5.000 + 2 row, invalid parameter,
   permission, empty export, formula guard, six-source fault injection, safe log,
   unavailable/recovery, label, navigasi, historical filter vs Site date.
4. JavaScript asli presence + Break/Holiday panel:
   **12 PASS, 0 FAIL, 0 SKIP**. Header retry/lifecycle dan scoped/global panel
   compatibility tetap terjaga.
5. Downstream Break/Holiday CRUD + Timesheet DS3 + Overtime DS4 + Payroll DS5 +
   Report Export Portal DS6: **23 PASS, 0 FAIL, 0 SKIP**, 151.82 detik.
   Bukti mesin: `.tmp-project-completion-20260928/downstream.xml`.
6. Final combined Project suite: **61 PASS, 0 FAIL, 0 SKIP**, 475.36 detik.
   Bukti mesin: `.tmp-project-completion-20260928/project-final.xml`.
   Mencakup regression batas bulan Jakarta/Jayapura, current-day detail link,
   dan Workforce unavailable HTTP 503.
   Setelah penambahan tab Reports beserta guard/active state, suite completion
   diuji ulang: **9 PASS, 0 FAIL, 0 SKIP**, 101.62 detik.
   Bukti: `.tmp-project-completion-20260928/completion-final.xml`.
7. `git diff --check` lulus. Validator dokumentasi tetap menemukan **14
   pelanggaran pre-existing di luar scope** (metadata/status dan duplicate
   authority Android), sesuai baseline audit; tidak ada pelanggaran yang menunjuk
   dokumen baru/diubah pada batch ini. Tidak dilakukan cleanup lintas modul.

Total cakupan unik yang lulus pada checkpoint ini: **96 PASS, 0 FAIL, 0 SKIP**
(61 Project + 23 downstream + 12 JavaScript). Rerun completion 9 kasus mengulang
subset Project sehingga tidak dijumlahkan dua kali. Tidak ada failure otomatis
yang belum dijelaskan; satu failure fixture awal tercatat beserta perbaikan/rerun.
Jumlah ini bukan full-repository test suite dan tidak memasukkan browser UAT
yang belum dapat dijalankan.

## Browser / acceptance blocker

Skill computer-use digunakan untuk menginisialisasi runtime resmi. Inisialisasi
gagal dengan `failed to write kernel assets: The system cannot find the path
specified. (os error 3)`. Reset kernel berhasil, tetapi percobaan inisialisasi
ulang menghasilkan error yang sama. Tidak ada browser yang dapat dikendalikan
melalui runtime tersebut; tidak dilakukan bypass atau perubahan host.

Karena itu belum ada bukti visual desktop/mobile, klik/download browser nyata,
multi-actor UAT atau acceptance operasional. HTTP render, fixture database, dan
runtime harness Node **tidak dihitung sebagai browser UAT**.

Gate berikutnya (P2 / sebelum acceptance atau release): jalankan UAT browser dengan
fixture disposable setelah runtime tersedia. Aman tanpa mengubah business policy;
deployment/promotion dan penggunaan data nyata memerlukan otorisasi terpisah.

- Aktor restricted: Overview/Reports tidak menampilkan domain yang ditolak.
- Dua Project: Break/Holiday create/edit/archive/reset tetap pada Project asal.
- Payroll cohort mismatch tidak READY; cohort lengkap mengikuti authority existing.
- Refresh sukses/gagal/recovery dua siklus; navigation/back/forward tidak menggandakan timer.
- Overview hari aktual vs Reports historis; error bukan nol/empty-success.
- Pagination dan dua download CSV lengkap, hard refresh, layout desktop/mobile.

## Reproduksi lokal

- `python -m pytest tests/test_project_workspace_audit_completion.py tests/test_project_workspace_priority_fixes.py tests/test_project_workspace.py tests/test_project_presence.py -q --basetemp=<direktori-disposable-baru>`
- `python -m pytest tests/test_break_management_crud.py tests/test_holiday_calendar_crud.py tests/test_canonical_timesheet_ds3.py tests/test_overtime_engine_ds4.py tests/test_payroll_source_ds5.py tests/test_report_export_portal_ds6.py -q --basetemp=<direktori-disposable-baru>`
- `node --test tests/project_presence.test.cjs tests/project_rule_panels.test.cjs`
- `python scripts/validate_docs.py`
- `git diff --check`

Set `PRESENSI_DB_PATH` ke bootstrap DB disposable sebelum import aplikasi, bukan
ke database operasional. Direktori temp evidence tidak dihapus atau di-stage.
