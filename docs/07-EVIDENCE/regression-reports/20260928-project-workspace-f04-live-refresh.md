---
title: Project Workspace F04 live refresh fix log
document_type: evidence
status: HISTORICAL
module: cross-domain
last_verified: 2026-09-28
verified_against_commit: worktree
supersedes: []
code_references:
  - static/js/project_presence.js
  - templates/dashboard/projects/_operational_header.html
  - templates/dashboard/projects/_style.html
  - tests/project_presence.test.cjs
  - tests/test_project_presence.py
  - tests/test_project_workspace.py
  - tests/test_project_workspace_priority_fixes.py
---

# F04 — Live refresh Project Workspace

## Scope dan temuan awal

Pengguna mengotorisasi batch F04 setelah perbaikan F01/F02/F03.
Baseline dev: `2448f94a0567a928f94b62e9e2e04cbcc3b0b925` beserta perubahan
prioritas tinggi yang belum di-commit. Semua perubahan batch sebelumnya dipertahankan.
Tidak ada perubahan schema, business rule, permission, endpoint, data operasional,
Android, Git promotion, atau deployment.

[Audit awal F04](20260928-project-workspace-readiness-audit.md#f04--medium--ux-runtime-hadir-live-gagal-pada-refresh-pertama)
menemukan header aktif kehilangan `data-project-presence-updated`. Handler sukses
dan catch sama-sama menulis ke null, sehingga refresh pertama mengosongkan angka
menjadi em dash lalu berhenti tanpa memasang timer berikutnya. Tes template lama
hanya memeriksa `_header.html`, bukan `_operational_header.html` yang aktif.

## Perbaikan

- Header aktif kembali menyediakan status waktu update dan retry dengan
  `role=status` / `aria-live=polite`, hanya saat presence diizinkan.
  Status memakai token warna/typography existing dan boleh wrap pada layar sempit.
- JavaScript memperlakukan status sebagai optional; elemen status yang hilang tidak
  memutus pembaruan angka atau retry. Counter wajib divalidasi sebelum binding.
- Reschedule berada pada finally; HTTP error, redirect login, JSON invalid,
  invalid counter, network failure, dan timeout menampilkan unavailable, bukan nol.
  Interval 60 detik dan timeout 15 detik tetap.
- Request lama setelah pagehide/back-forward tidak boleh menimpa data terbaru atau
  memasang timer ganda. Lifecycle generation, local AbortController, dan in-flight
  guard menjaga satu polling loop per header.
- Tab hidden menunda fetch, header detached menghentikan polling, dan inisialisasi
  script berulang tidak menggandakan handler/timer.
- Exact URL Site, same-origin credentials, no-store, API permission, timezone,
  makna present/not_arrived, serta owner data Attendance tidak berubah.

## Log pengujian

1. Sebelum fix, `node --test tests/project_presence.test.cjs`:
   **5 PASS, 3 FAIL, 0 SKIP**. Failure membuktikan null status, polling tanpa counter,
   serta late response sebelum pagehide menimpa hasil baru.
2. Sesudah fix, command yang sama: **8 PASS, 0 FAIL, 0 SKIP**.
   Dua siklus sukses, gagal lalu pulih, timeout, hidden/detached, duplicate init,
   optional/missing DOM, dan back-forward/race dieksekusi dengan real source JS,
   synthetic DOM dan deterministic timers. Bukan browser E2E.
3. `node --check static/js/project_presence.js`: lulus.
4. Python regression: **52 PASS, 0 FAIL, 0 SKIP**, 320.52 detik, untuk
   `tests/test_project_presence.py`, `tests/test_project_workspace.py`, dan
   `tests/test_project_workspace_priority_fixes.py`.
   DB bootstrap/fixture disposable di `.tmp-project-f04-20260928`, seed disabled,
   tanpa menyentuh database operasional. JUnit: `results.xml` di folder tersebut.
5. Browser inventory kosong; upaya membuka IAB mengembalikan
   `Browser is not available: iab`. Visual desktop/mobile dan real browser
   background/bfcache tetap acceptance gap, tidak dinyatakan lulus.
6. Probe reproduksi audit asli dijalankan ulang: target status tersedia,
   counter menjadi present=3 / not_arrived=4, uncaught_error=null, dan dua
   callback 60 detik tercatat (timer awal + timer siklus berikutnya).
7. `git diff --check` lulus. Validator dokumen: 0 pelanggaran pada dokumen yang
   berubah; 14 pelanggaran pre-existing repository di luar scope tetap dicatat.

## Status dan tindak lanjut

**F04: IMPLEMENTED_LOCAL / AUTOMATED_VERIFIED / BROWSER_UAT_PENDING.**
Total batch: **60 test case PASS** (52 Python + 8 JavaScript), tanpa failure atau
skip tersisa setelah perbaikan. Hasil ini bukan full-repository certification
atau production acceptance. Tidak ada commit, push, ataupun deploy.
UAT manual minimal: dua refresh 60 detik sukses, satu kegagalan jaringan, pemulihan,
back-forward, perpindahan Project, dan user tanpa permission Attendance.

Command reproduksi Python: gunakan venv HRIS, bootstrap DB disposable,
`ENABLE_SEED_DATA=0`, lalu
`python -m pytest tests/test_project_presence.py tests/test_project_workspace.py tests/test_project_workspace_priority_fixes.py -q --basetemp=<direktori-test-baru>`.
Jangan menunjuk basetemp ke evidence yang harus dipertahankan atau data operasional.

F05/F09 (makna Alpa dan tanggal KPI), F06 (Advanced Reports), F07 (batas ekspor),
dan F08 (query error disamarkan normal) tetap backlog. Rekomendasi setelah acceptance
F04 adalah batch F05/F09 agar ringkasan operasional tidak salah diinterpretasikan;
perubahan definisi bisnis perlu konfirmasi bila canonical rule belum membuktikannya.
