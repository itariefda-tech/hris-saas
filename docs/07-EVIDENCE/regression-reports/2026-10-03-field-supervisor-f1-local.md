---
title: Field Supervisor F1 Local Verification
document_type: evidence
status: HISTORICAL
module: saas-platform
concern: field-supervisor-employee-android
owner: approval-routing
last_verified: 2026-10-03
verified_against_commit: f4fc15e
supersedes: []
code_references:
  - services/field_supervisor_diagnostic.py
  - app.py
  - templates/dashboard/admin_approval_routing.html
  - static/js/field_supervisor_diagnostic.js
  - tests/test_field_supervisor_diagnostic_f1.py
---

# F1 — Resolver hubungan efektif, verifikasi lokal

Snapshot historical sebelum klarifikasi pengguna tentang DANRU saja. Perilaku
Chief di bawah ini sudah digantikan; bukan rancangan aktif. Evidence terbaru:
[F1 DANRU dan fallback pusat](2026-10-03-field-supervisor-danru-only.md).

F1 menambah GET Admin `/dashboard/admin/approval-routing/api/field-supervisor/options`
dan `/preview` di bawah guard `approval.routing.manage` existing. Resolver memakai
`PRAGMA query_only` pada koneksi preview dan hanya membaca tenant, Site, Position
`Reports To`, Employment, Assignment bertanggal, Roster Group Crew/membership,
akun DANRU, dan `acknowledged_user_id` pengesahan roster bulanan sebagai kandidat
Chief. Chief yang hanya berupa nama manual dilaporkan `MISSING`. Tidak ada schema,
mandat, permission baru, atau task yang dibuat.

Panel Admin menampilkan ID sumber dan periode Assignment, Crew, membership,
pengesahan, serta daftar alasan `READY`, `MISSING`, `AMBIGUOUS`, `OUT_OF_SCOPE`,
atau `CONFLICT`. `READY` hanya berarti sumber saat itu konsisten; F2 masih harus
menetapkan mandat dan policy.

Contoh ringkas dari fixture disposable: Site `#1`, Employee `#1`, tanggal
`2026-08-20` → `READY`; Assignment `#1`, Crew `#1`/membership `#1`, DANRU dari
membership `#2`, Chief dari pengesahan `#1`, rantai Position `#3 → #2 → #1`.
Saat membership Employee kedua dibuat efektif pada tanggal yang sama, preview
menjadi `AMBIGUOUS` dengan sumber `crew`.

## Pemeriksaan

- SQLite disposable: `pytest tests/test_field_supervisor_diagnostic_f1.py tests/test_duty_coverage_layered_dc_l4.py -q` — 7 PASS, 0 FAIL, 0 SKIP.
- Browser Chromium pada server lokal: pilih Site/tanggal/Employee di panel Admin;
  hasil READY dan ID membership tampil, tanpa page error. Termasuk dalam 7 PASS.
- `node --check static/js/field_supervisor_diagnostic.js`, `python -m py_compile`
  pada service, app, dan test, serta `git diff --check` — PASS.
- Kasus test: tenant lain, akses Employee biasa 403, input invalid 422,
  membership tumpang tindih, batas tanggal membership, Chief manual, Assignment
  berakhir/ENDED, Reports To konflik, dan banyak pemegang Position. Banyak
  pemegang Position tetap membutuhkan Crew efektif untuk identitas DANRU.
- Jumlah row policy, instance, dan responsibility dibandingkan sebelum/sesudah
  GET Admin; tetap sama.
- `scripts/validate_docs.py` masih melaporkan 20 pelanggaran pada dokumen lain
  yang sudah ada sebelum F1; tidak ada pelanggaran pada roadmap/evidence F1.

Batas: hasil pada snapshot sumber lokal, bukan validasi mandat masa depan.
UAT aplikasi Android, policy approval per jenis, dan pilot Site adalah fase F2–F7.
