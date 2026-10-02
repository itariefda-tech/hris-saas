---
title: Field Supervisor F1 DANRU Only and Central Fallback
document_type: evidence
status: ACTIVE
module: saas-platform
concern: field-supervisor-employee-android
owner: approval-routing
last_verified: 2026-10-03
verified_against_commit: worktree
supersedes:
  - docs/07-EVIDENCE/regression-reports/2026-10-03-field-supervisor-f1-local.md
code_references:
  - services/field_supervisor_diagnostic.py
  - static/js/field_supervisor_diagnostic.js
  - templates/dashboard/admin_approval_routing.html
  - tests/test_field_supervisor_diagnostic_f1.py
  - docs/06-EXECUTION/active-roadmaps/field-supervisor-employee-android.md
---

# Koreksi F1 sesuai keputusan pengguna 2026-10-03

Branch `feat/field-supervisor-android-roadmap`, baseline `95ec564`. Implementasi
oleh Codex atas koreksi pengguna: DANRU memegang delegasi approval ketidakhadiran
dan pemilihan pengganti; pusat mengambil tanggung jawab jika DANRU tidak tersedia.

Resolver tidak lagi membaca pengesahan roster atau mencari Chief. Rantai Reports To
berhenti pada Position DANRU; Position di atasnya tidak menjadi syarat. Signature
dan master Organization existing tetap utuh. Tidak ada schema/migration atau
perubahan permission/flag; API memakai guard Admin dan query-only existing.

Hasil source diagnostic:

- Employee → Crew → DANRU sah: `READY`, `candidate_route=DANRU`.
- Tanpa Crew/DANRU efektif, akun/Assignment DANRU tidak tersedia, atau pengajuan
  DANRU sendiri: `READY`, `candidate_route=ADMIN_FALLBACK` dengan reason yang tepat.
- Sumber ambigu/konflik, tenant lain, atau Assignment pemohon tidak sah:
  status issue dan `candidate_route=ADMIN_REVIEW`; tidak menunjuk orang secara acak.
- Semua hasil `read_only=true`, `authorization_verified=false`. Usulan fallback
  belum memilih user pusat, memvalidasi mandat, atau membuat task; itu gate F2.

UI menunjukkan usulan jalur dan alasan, tanpa kolom kandidat Chief. Hasil request
lama diabaikan jika selector telah berubah sehingga tidak menampilkan hasil untuk
Employee/tanggal sebelumnya.

## Evidence lokal

Perintah:

```powershell
C:\Users\Administrator\.venv-presensi\Scripts\python.exe -m pytest tests/test_field_supervisor_diagnostic_f1.py tests/test_duty_coverage_layered_dc_l4.py -q --basetemp D:\Github\hris-saas-1\.pytest-field-supervisor-danru-only
```

Hasil: **14 PASS, 0 FAIL, 0 SKIP**, 73.30 detik; tidak ada failure/rerun pada revisi
ini. Seluruh fixture menggunakan SQLite disposable di direktori test tersebut.

Coverage: happy path tanpa Chief, larangan membaca roster signatures, sumber tenant
lain, Employee API 403, malformed request 422, overlap membership, tanggal efektif,
Assignment ENDED, Reports To konflik, banyak holder Position, sumber di atas DANRU
tidak wajib, no Crew/no DANRU, akun tidak aktif, Assignment DANRU berakhir,
self-request, dan konflik membership. Jumlah instance/policy/responsibility tetap
sama setelah GET. Tiga test Approval Routing Control Plane existing tetap lulus.

Browser Chromium lokal menjalankan login Admin → pilih Site/tanggal/Employee →
preview DANRU → leader tidak efektif pada fixture → preview fallback pusat. Panel
tidak menampilkan Chief dan tidak memiliki page error.

`node --check`, `python -m py_compile` pada service/test, dan `git diff --check`
lulus. Validasi seluruh dokumentasi masih mempunyai 20 temuan lama di luar file
concern ini; hasil dicatat terpisah dari gate fitur.

## Batas dan kelanjutan

Tidak ada source Android, domain Leave/Attendance/Payroll, production policy, atau
data Employee nyata yang dimutasi. Mandat DANRU, final Leave via adapter, pilihan
penerima pusat, unavailable berdasarkan kehadiran, serta task routing belum
diimplementasikan oleh koreksi F1 ini. Wewenang bisnis sudah dicatat untuk F2.
Emergency Apply dan SLA/sanksi rinci belum otomatis aktif. Fase F5/F6 masih perlu
detail cutoff dan scope pertukaran ketika concern itu dikerjakan.

Recovery source berupa revert commit scoped; tidak memerlukan rollback database.
Evidence awal tetap disimpan sebagai HISTORICAL. Tidak ada push, promote, deploy,
atau aktivasi tenant dalam pekerjaan ini.
