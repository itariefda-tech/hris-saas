---
title: Project Workspace high-priority fix log 2026-09-28
document_type: evidence
status: HISTORICAL
module: cross-domain
last_verified: 2026-09-28
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - project_workspace/queries.py
  - templates/dashboard/projects/workspace.html
  - templates/dashboard/_break_management_panel.html
  - templates/dashboard/_holiday_calendar_panel.html
  - tests/test_project_workspace_priority_fixes.py
---

# Log perbaikan Project Workspace — F01/F02/F03

## Hasil akhir checkpoint lokal

**F01/F02/F03: perbaikan kode diimplementasikan dan regresi otomatis lulus.**
Total **75 test case unik PASS**, tanpa failure atau skip yang tersisa pada scope
automated verification setelah rerun. Angka ini menggabungkan suite di bawah tanpa
menghitung ulang test yang direrun. Status acceptance tetap
**IMPLEMENTED_LOCAL / BROWSER_UAT_PENDING**, bukan DONE production.

## Scope dan baseline

Otorisasi: permintaan pengguna 2026-09-28 untuk merekam temuan, memperbaiki tiga
prioritas tinggi, merekam hasil, dan memberi rekomendasi berikutnya.
Baseline: dev `2448f94a0567a928f94b62e9e2e04cbcc3b0b925`.
[Audit awal](20260928-project-workspace-readiness-audit.md) dipertahankan sebagai
evidence sebelum perbaikan. F04–F09 tetap backlog; tidak dinyatakan selesai.

Tidak ada migration, seed operasional, akses database nyata, perubahan Android,
commit/push/promote, atau deployment pada batch ini. Seluruh mutation pengujian
menggunakan fixture sintetis di `.tmp-project-fixes-20260928`.

## F01 — Permission Overview bocor antar-domain

- Sebelum: role dengan `manage_assignments` saja ditolak 403 oleh Attendance,
  tetapi Overview membaca/render attendance, aktivitas employee, dan Work Time.
- Perubahan: projection workforce, attendance, dan work_time mengikuti
  `context.allowed_modules`; query per-domain pada overview juga digate.
  KPI, chart, feed, tabel, alert, dan link mengikuti izin domain.
  Export Attendance membutuhkan Reports **dan** Attendance.
- Guard diuji pada HTTP dan pemanggilan projection; SQL trace membuktikan tabel
  Attendance/Leave/Overtime/Roster tidak dibaca oleh overview workforce-only.
- Ringkasan tanpa alert hanya menjelaskan domain yang dapat diakses, bukan
  sertifikasi bahwa seluruh operasional normal.

## F02 — Break/Holiday belum terkunci ke Project

- Sebelum: list Break tanpa query Site menampilkan scope tenant; edit record Project
  lain melalui flow tersebut berhasil. Holiday menawarkan scope seluruh tenant.
- Perubahan: adapter `/api/projects/<site_id>/break-schedules` dan
  `/api/projects/<site_id>/holidays`, termasuk detail/update/archive, memakai
  resolver Project dan writer canonical yang sama.
- Exact tenant/Site difilter sebelum LIMIT; mutation memeriksa ownership resource
  serta menolak pemindahan Site/Client/tenant atau pelebaran scope.
  Break mengizinkan SITE/EMPLOYEE dalam Project yang sama; Shift harus SITE-owned.
  Scoped PATCH juga mewajibkan CSRF token karena hook legacy global hanya
  mencakup POST/PUT/DELETE; permission model global tidak diubah.
- Form membawa Site dari path, bukan query browser, mengunci opsi scope/lokasi,
  dan menggunakan adapter scoped untuk load/create/update/archive.
  Reset mengembalikan Site Project. Aturan inherited Client/Tenant tidak menjadi
  editable record Project; precedence runtime tidak diubah.
- Editor global tetap bekerja dengan authority lamanya. Ini containment flow Project,
  bukan pencabutan hak admin untuk membuka editor global secara eksplisit.

## F03 — Payroll READY keliru dari jumlah record

- Sebelum: jumlah Timesheet milik employee lain dapat memenuhi jumlah workforce;
  Assignment ENDED yang efektif pada periode tidak termasuk cohort.
- Perubahan: cohort employee canonical dari Assignment ACTIVE/ENDED yang overlap
  periode. Setiap employee harus punya roster, calculation final untuk tanggal
  roster, tepat satu Timesheet aktif approved+locked, dan tepat satu Overtime lock
  yang sesuai tenant/employee/Timesheet/periode.
- Missing, duplicate, unexpected employee, inactive Timesheet, lock salah employee/
  tanggal, atau lock tanpa timestamp tidak dapat ditutupi jumlah agregat.
  Work Time menggunakan cohort yang sama untuk status READY_FOR_PAYROLL.
- Count lama tetap untuk display compatibility; `employee_coverage` menjelaskan
  employee yang belum lengkap. Ini projection operasional, bukan otorisasi payroll
  GMI real, policy acceptance, atau pengganti guard Payroll canonical.

## Log verifikasi

1. Preflight: dev sudah up to date; artefak audit sebelumnya dipertahankan.
2. Run awal suite baru: **11 PASS, 4 FAIL, 0 SKIP**, 62.98 detik.
   - Dua failure setup: nama helper permission salah pada monkeypatch; diperbaiki
     ke `_effective_permissions_for`.
   - Satu defect wiring: scoped Holiday GET belum didekorasi; ditambahkan.
   - Satu failure fixture archive: request tanpa JSON ditolak CSRF sebelum scope;
     request diubah agar sama dengan UI (`json={}`, token tetap diwajibkan).
   - Review diff juga menangkap context yang tersisip pada endpoint Timesheet
     di batas patch; dihapus sebelum rerun downstream. Assertion tidak dilemahkan.
3. Run kedua Project + Presence + global Break/Holiday: **47 PASS, 4 FAIL,
   0 SKIP**, 318.77 detik. Seluruh 32 tes Project/Presence lulus.
   - Dua false positive suite baru membaca komentar CSS "Live Activity Feed",
     bukan panel/data yang dirender; pemeriksaan dipisahkan dari stylesheet,
     assertion larangan membaca projection/data tetap dipertahankan.
     Focused debug mengonfirmasi hal ini (1 FAIL, 13 deselected, 18.39 detik).
   - Dua tes global menemukan urutan atribut root HTML berubah. Urutan kontrak
     lama dipulihkan; tes existing tidak diubah/dilemahkan.
4. Downstream Timesheet DS3 + Overtime DS4 + Payroll DS5: **16 PASS, 0 FAIL,
   0 SKIP**, 90.80 detik. Mencakup generate/approval/reopen, source stale,
   tenant isolation, Overtime settlement/lock, dan authority Payroll.
5. JavaScript panel runtime harness: awal **0 PASS, 4 FAIL** karena synthetic DOM
   belum menyediakan `root.addEventListener`; fixture dilengkapi. Rerun
   **4 PASS, 0 FAIL, 0 SKIP**. Kode inline asli dieksekusi untuk kedua panel:
   Project path mengalahkan query/filter sibling, reset/scope tampering/submit/
   archive tetap scoped, global API tetap global, dan error ditampilkan.
6. Run ketiga scope prioritas + global CRUD: **21 PASS, 1 FAIL, 0 SKIP**,
   121.36 detik. Satu fixture employee tambahan melanggar unique phone;
   nomor sintetis kedua dibuat unik tanpa mengubah constraint.
   Run keempat: **22 PASS, 0 FAIL, 0 SKIP**, 129.61 detik, pada
   `tests/test_project_workspace_priority_fixes.py`,
   `tests/test_break_management_crud.py`, dan
   `tests/test_holiday_calendar_crud.py`.
   Evidence mesin: `.tmp-project-fixes-20260928/priority-run4.xml`.
   Setelah review guard versi lock, ditambahkan satu tes lock_version=0 dan
   rerun seluruh kasus Payroll pada suite prioritas + Project:
   **13 PASS, 0 FAIL, 0 SKIP, 36 deselected**, 60.25 detik.
   Evidence mesin: `.tmp-project-fixes-20260928/readiness-final.xml`.
   Rerun terakhir ini mencakup positive READY, blocking period, mismatched employee/
   period/lock, duplicate sheets/locks, historical leaver, serta versi lock kosong.
7. Browser UAT: inventory automation kosong; pembukaan IAB mengembalikan
   `Browser is not available: iab`. HTTP/render/JS checks bukan bukti visual E2E.
8. `git diff --check`: lulus. Validator dokumentasi repository masih **14
   pelanggaran pre-existing** pada metadata/status/double authority Android dan
   evidence modul lain; tidak ada pelanggaran pada dokumen batch ini.

## Cara menjalankan ulang

Gunakan Python venv HRIS. Sebelum import/test, set `PRESENSI_DB_PATH` ke bootstrap DB
baru di direktori disposable repository, `ENABLE_SEED_DATA=0`, dan
`PYTHONDONTWRITEBYTECODE=1`. `--basetemp` harus menunjuk direktori test baru, bukan
data operasional atau direktori evidence yang hendak dipertahankan.

- `python -m pytest tests/test_project_workspace_priority_fixes.py tests/test_project_workspace.py tests/test_project_presence.py tests/test_break_management_crud.py tests/test_holiday_calendar_crud.py tests/test_canonical_timesheet_ds3.py tests/test_overtime_engine_ds4.py tests/test_payroll_source_ds5.py -q --basetemp=<direktori-disposable-baru>`
- `node --test tests/project_rule_panels.test.cjs`
- `python scripts/validate_docs.py` (14 baseline violations di luar scope).
- `git diff --check`.

Suite gabungan seluruh file di atas dapat dipakai untuk reproduksi; pada checkpoint
ini eksekusi dilakukan bertahap seperti log, bukan satu full-repository test run.
Resource test dan audit sementara masih dipertahankan di worktree, tidak di-stage.

## Batas acceptance dan tindak lanjut

Follow-up terotorisasi setelah checkpoint ini:
[P2 F04 live refresh](20260928-project-workspace-f04-live-refresh.md).
Angka pengujian di dokumen ini tetap milik batch F01/F02/F03, tidak digabungkan
dengan hasil batch lanjutan.

Status batch belum boleh disebut production-ready hanya dari automated checks.
UAT browser untuk permission, create/edit/archive/reset/reload pada dua Project,
serta historical-period readiness tetap diperlukan sebelum acceptance/release.

Setelah gate ini, prioritas berikutnya adalah F04 (live refresh putus), kemudian
F05/F09 (arti Alpa dan tanggal KPI), F07/F08 (kelengkapan ekspor dan error state),
serta F06 (tujuan Advanced Reports). Perbaikan backlog ini memerlukan scope batch
lanjutan; tidak dikerjakan diam-diam pada batch tiga prioritas tinggi.
