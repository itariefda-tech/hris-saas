# Field Supervisor Batch 2 — Local Evidence

Date: 2026-10-03
Scope: F5 fallback pusat, emergency, takeover, dan laporan kasus pada disposable database.

## Implemented

- Route `coordinator_or_admin` memakai DANRU dari responsibility aktif, lalu memilih
  assignment pusat bila mandat tidak ada, kedaluwarsa/direvoke, user nonaktif, atau
  requester adalah DANRU sendiri.
- Admin dapat revoke mandat dengan alasan. Pengajuan baru langsung mengikuti route
  fallback tanpa mengubah task lama secara diam-diam.
- Takeover sesudah SLA hanya dapat dilanjutkan actor pusat yang mempunyai permission
  keputusan Leave. Actor dapat memilih pengganti, approve tanpa coverage yang sah,
  menolak, atau eskalasi melalui owner Leave/Duty Coverage existing.
- Approval fallback pusat mengembalikan deep link ke workspace Duty Coverage sehingga
  pencarian pengganti tetap memakai candidate, consent, freshness, dan roster guard
  canonical.
- Emergency existing tetap memakai explicit confirmation, reason code, roster Apply
  atomik, event immutable, dan review retrospektif 24 jam.
- Laporan tenant-scoped membedakan `NO_PRIOR_REQUEST`, `PENDING_PRIOR_REQUEST`,
  `PRIOR_REQUEST`, `PENDING_LATE_REQUEST`, dan `LATE_REQUEST`; menampilkan pending
  atau completed, merekonstruksi timeline append-only, dan dapat diunduh ulang CSV.
- Tidak ada sanksi, pemotongan, atau mutasi Payroll otomatis.

## Verification

- Latest Batch 2 focused suite: `tests/test_field_supervisor_batch2.py`:
  **5 passed in 16.96s; 0 failed; 0 skipped**.
- Focused backend regression:
  `tests/test_field_supervisor_batch2.py`,
  `tests/test_approval_routing_phase2_foundation.py`,
  `tests/test_approval_routing_phase3_absence_coverage.py`,
  `tests/test_duty_coverage_phase5_emergency.py`, dan
  `tests/test_duty_coverage_layered_dc_l4.py`:
  **39 passed in 165.69s; 0 failed; 0 skipped**.
  Empat test Batch 2 overlap dengan focused suite; totalnya 40 kasus backend unik.
- Admin control plane browser test:
  `tests/test_duty_coverage_layered_dc_l4_playwright_e2e.py`:
  **1 passed in 14.86s; 0 failed; 0 skipped**.
- Python compile, JavaScript syntax, and `git diff --check`: PASS.
- Failure during development: registry expectation masih memakai route lama; test
  diperbarui. Test revoke kemudian menemukan normalizer alasan tidak tersedia pada
  module; validasi lokal required/max 500 ditambahkan dan rerun PASS. Test API awal
  belum mengaktifkan tenant Duty Coverage dan belum membuat routing task; fixture
  diperbaiki agar menyerupai submit nyata, kemudian rerun PASS.
  Fixture self-request awal tidak mempunyai Assignment canonical; fixture diberi
  Assignment aktif yang memang disyaratkan responsibility dan rerun PASS.

## Recovery and boundaries

- Migration route baru bersifat additive melalui rebuild tabel policy dengan primary
  key, index, trigger immutable, foreign key check, dan existing references dipertahankan.
- Policy dan feature flag tetap default-off. Tidak ada policy production yang
  diaktifkan, live migration, penggunaan data Employee nyata, deployment, push, atau
  promosi branch.
- Device UAT Android tetap menjadi F7. Batch 3/F6 membutuhkan keputusan business
  pertukaran tugas dua arah sebelum implementasi.
