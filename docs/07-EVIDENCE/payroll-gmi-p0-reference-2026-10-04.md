---
title: Evidence Payroll GMI P0 — Formula Draft dan Independent Reference
document_type: evidence
status: HISTORICAL
module: payroll
owner: payroll
last_verified: 2026-10-04
verified_against_commit: worktree
supersedes: []
code_references:
  - scripts/payroll/gmi_p0_contract.json
  - scripts/payroll/gmi_p0_reference.py
  - tests/test_payroll_gmi_p0_reference.py
  - tests/test_payroll_batch3_reference.py
  - tests/test_payroll_batch1_safety.py
  - tests/test_payroll_batch2.py
  - tests/test_payroll_compensation_batch2.py
  - tests/test_payroll_batch3.py
  - tests/test_payroll_source_ds5.py
---

# Evidence Payroll GMI P0 — 4 Oktober 2026

Instruksi pengguna: **“lanjut bantu jalankan P0”** pada proposal rancangan GMI.
Checkpoint ini melanjutkan H/I lokal pada
[roadmap existing](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md). Hasil desain
berada pada [spesifikasi P0](../08-REFERENCE/attendance-payroll/gmi-payroll-p0-formula-specification.md),
bukan pada evidence ini sebagai canonical architecture baru.

## Hasil yang tersedia

- Kamus JSON versioned `gmi.p0.reference.v0.1` untuk 27 komponen existing, dengan
  source/locator/category/policy ID preserved, proposed method/metadata dan
  activation flag false. WAGELY settlement treatment adalah design difference
  eksplisit; runtime category tetap DEDUCTION.
- Draft H: kalender dua skema, prorata MONTHLY/DAILY, allowance unit, approved OT
  consumption contract, absence/THR/adjustment/ledger/statutory boundaries, cash/net/
  settlement formula, precision, source/version/effective-date dan edge cases.
- Requirements source manifest per kelompok komponen, bukan data operational.
- Independent reference runner tanpa DB/network/production imports; 10 case IDs
  existing, explicit synthetic inputs dan hand-derived expected results.
- 49 tests P0 baru dan regresi targeted existing. Tidak ada engine J, UI, schema,
  migration, production activation atau payment instruction yang ditambahkan.

## Verification otomatis

| Check | PASS | FAIL | SKIP | Batas |
|---|---:|---:|---:|---|
| Final `test_payroll_gmi_p0_reference.py` + existing `test_payroll_batch3_reference.py` | 63 | 0 | 0 | 49 tests P0 +14 existing; setelah final money/source/reversal/metadata changes. |
| Existing Batch1 safety, Batch2 readiness/catalog, compensation, Batch3 Matrix dan DS5 source regression | 31 | 0 | 0 | Disposable SQLite fixtures; domain/service/API/database/downstream contracts; production rules tidak berubah. |
| Runner 10 cases | 8 reference checks | 0 unexpected errors | 0 | REC-07/08 intentionally BLOCKED; bukan dua test SKIP atau statutory PASS. |
| Python syntax/JSON parse | Lulus | 0 | 0 | Reference dan test modules compile; contract loads. |
| Runtime isolation/source check | Lulus | 0 | 0 | No app/service/SQLite imports in runner, no production consumer for P0 pack. |
| Focused documentation metadata/internal links/structure | Lulus | 0 baru | 0 | Semua changed/new documentation dan code references. |
| Repository-wide docs validator | Baseline preserved | 23 existing | 0 | Same errors as HEAD; zero introduced errors. Bukan klaim validator global green. |
| `git diff --check` | Lulus | 0 | 0 | Whitespace check seluruh perubahan scoped. |

**Total test cases final scope: 94 PASS, 0 FAIL, 0 SKIP.** Count ini adalah
63 final reference tests +31 unchanged-runtime regression tests, bukan penjumlahan
semua rerun. Tidak ditemukan test failure; tidak ada assertion yang dilemahkan.

Combined run pertama menjalankan tujuh file berikut dengan **93 PASS /0 FAIL /0
SKIP**, sebelum penambahan satu negative test untuk missing employment. Setelah
perbaikan guard dan policy-ID preservation, reference suite diulang: **63 PASS /0
FAIL /0 SKIP**. Existing 31 regression cases tidak terdampak karena production
implementation tidak diubah.

```bash
.venv/bin/python -m pytest -q \
  tests/test_payroll_gmi_p0_reference.py \
  tests/test_payroll_batch3_reference.py \
  tests/test_payroll_batch1_safety.py \
  tests/test_payroll_batch2.py \
  tests/test_payroll_compensation_batch2.py \
  tests/test_payroll_batch3.py \
  tests/test_payroll_source_ds5.py

.venv/bin/python -m pytest -q \
  tests/test_payroll_gmi_p0_reference.py tests/test_payroll_batch3_reference.py

.venv/bin/python scripts/payroll/gmi_p0_reference.py
```

Regression run memasang `PRESENSI_DB_PATH` ke import-guard path dalam temporary
directory repository dan `ENABLE_SEED_DATA=0`. Guard DB tidak tercipta. Mutating
tests memakai `tmp_path` fixtures yang mem-patch DB target sebelum initialization,
atau membuka disposable routing SQLite secara langsung. Tidak ada operational
database yang dibaca/dimodifikasi.

Tidak menjalankan browser/E2E atau migration rehearsal karena checkpoint ini tidak
mengubah UI/route/schema/migration. API/permission/source integration diperiksa
dengan existing disposable regression fixtures, bukan akses layanan operational.

## Coverage dan gap yang terbukti

PASS reference membuktikan contoh arithmetic dan penolakan invalid input:
calendar leap/cross-year/explicit holidays; joiner/leaver/rehire/mid-rate change;
one denominator/round-once; missing/overlapping rate/episodes; DAILY payable units;
typed reversal; exact Decimal input; noncash employer cost; duplicate/over-allocation
THR/Wagely; installment balance/cumulative reversal bound; unknown tax and negative
net guards. Source-lock, stale-source, tenant/permission, compensation precedence/
approval/immutability dan read-only readiness tetap diperiksa existing regressions.

Runner output tetap:

```json
{
  "mode": "OFFLINE_SYNTHETIC_REFERENCE",
  "production_authorized": false,
  "formula_gate": "BLOCKED",
  "real_reconciliation_complete": false,
  "final_net_pay": null
}
```

REC-07 BPJS dan REC-08 PPh21 masih BLOCKED dengan daftar missing sources. Semua
kasus memiliki workbook/corrected-statutory/difference null dan reason UNKNOWN.
Delapan PASS reference bukan delapan MATCH workbook. THR entitlement, actual tax,
unpaid pricing, medical balance, cumulative authoritative ledger/payment history,
actual bank holiday calendar serta actual source mapping belum dibuktikan.

Instruksi melanjutkan P0 tidak diperlakukan sebagai blanket policy acceptance:
register statuses tetap, component production catalog PROPOSED, effective dates
draft null, compensation feature default-off dan Formula Gate tidak dibuka. Tidak
menaikkan progress full phases dari 1/15 atau mengklaim P0 menyeluruh selesai.

## Documentation governance dan data boundary

Specification/reference navigation ditambahkan ke proposal, register, Payroll
canonical, reference index dan active roadmap. Tidak membuat canonical Payroll atau
execution roadmap kedua. Repository-wide validator dibandingkan terhadap HEAD
dengan baseline texts read-only tanpa reset/overwrite user work; 23 pre-existing
violations tetap sama. Perbaikan governance unrelated tidak masuk scope P0.

Fixtures menggunakan angka/tanggal dan references sintetis. Tidak membaca ulang
workbook, mengambil operational balances, memakai account/credentials, menyalin PII
atau upload sumber payroll. Workbook audit sebelumnya tetap pada
[evidence 4 Oktober](gmi-payroll-workbook-review-2026-10-04.md).

## Prioritas berikutnya

**P0 — source/statutory acceptance dan real reconciliation sebelum formula freeze.**
Review scoped defaults v0.1, tentukan explicit target period/cohort, lengkapi approved
source manifest, lalu validasi statutory treatment dan independent expected cases.
Perlu karena reference arithmetic tidak mengotorisasi kewajiban atau pembayaran
nyata. Draft lokal/official synthetic examples aman dilanjutkan; penggunaan sumber
operational, pengesahan kebijakan, migration dan production activation mengikuti
otorisasi target yang sesuai.
