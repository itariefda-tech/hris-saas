---
title: Employee Import Phase 14 Generator Engineering and Workbook UX
document_type: evidence
status: HISTORICAL
module: employee
owner: employee
last_verified: 2026-08-24
verified_against_commit: worktree
supersedes: []
code_references:
  - services/employee/import_template.py
  - services/employee/import_parser.py
  - services/employee/import_validation.py
  - tests/test_employee_import_phase3_template_generator.py
  - tests/test_employee_import_phase13_contract.py
  - tests/test_employee_import_phase14_generator_ux.py
---

# Employee Import Phase 14 — Generator Engineering and Workbook UX

> Historical v4 generator evidence. The current template download is v5; this document
> must not be used as the active workbook contract.

## Status and boundary

Phase 14 automated/local generator gate selesai dan berstatus **IN_REVIEW**. Workbook
v4 sekarang lebih jelas untuk operator dan tetap memakai header, sheet order,
manifest, HMAC, tenant binding, expiry, reference snapshot, create-only, dan
draft-only contract yang sama. Contract hash tetap:
`ed01503ec81e1ff95bbfbbe11fb510e394e8f1498ed6d9e2058dc6827df17cd9`.

Product/HR wording sign-off Phase 13 belum tersedia. Pada 2026-08-24 pengguna
mengonfirmasi template dapat diunduh dan dibuka dengan nyaman, tetapi memilih menunda
validasi manual. Editor/version, screenshot, dropdown/error validation, protection,
leading-zero save/reopen, dan LibreOffice belum dilaporkan. Karena itu Phase 14 belum
ditandai COMPLETE dan external rollout tetap HOLD. Parser tolerance untuk missing
dimension/blank styled rows kemudian diselesaikan terpisah pada Phase 15; generator
tidak memperbaiki atau menulis ulang uploaded workbook.

## Generator changes

- `Instructions` menampilkan template version/schema contract dan changelog v4 tanpa
  meminta operator membuka `__Manifest`.
- Header comment sekarang berisi label manusia, sheet purpose, type, required/system
  status, sensitivity, format, dan corrective action.
- Tab color membedakan Employees, child sheet, restricted sheet, dan metadata; zoom,
  freeze pane, width, wrap, contrast, protection, serta filter tetap tersedia.
- Auto-filter mencakup area input resmi sampai row 3001 tanpa membuat row/cell kosong
  menjadi physical data.
- Identifier seperti NIP, telepon, postal code, rekening, legal number, certificate,
  dan reference key tetap berformat Text serta mendapat leading-zero guidance.
- Reference dropdown tetap membaca exact tenant-scoped code dari `References` dan
  memakai stop-style correction message.
- V4 employee number, full name, email, dan phone memakai custom validation yang
  mengizinkan row sepenuhnya kosong, tetapi memeriksa value ketika row dipakai.
  Gender/marital/reference rules tetap exact-code dropdown; backend validation tetap
  authority akhir.
- Setiap sheet tetap memiliki satu example row. Example values diperbaiki menjadi
  domain-valid, synthetic, dan menghasilkan `READY` tanpa warning/error bila marker
  diubah menjadi row data untuk automated self-check.

Tidak ada macro, cell formula, external link, embedded object, database ID, document
binary, Assignment, Deployment, Shift, Roster, Attendance, atau Payroll run yang
ditambahkan.

## Structural evidence

Fresh v4 generated workbook menggunakan fixture tenant sintetis:

| Metric | Observed value |
| --- | ---: |
| File size | 62,751 bytes |
| ZIP entries | 80 |
| ZIP uncompressed bytes | 276,723 |
| Worksheet XML bytes | 82,818 |
| Generation time | 1.268419 seconds |
| Peak Python memory (`tracemalloc`) | 1,639,937 bytes |
| Data validation rules | 40 |
| Tenant reference rows | 60 |
| Data-sheet physical rows | 2 each: header + example |
| Maximum physical data row in fresh workbook | 2 |
| Official editable validation/filter range | row 2–3001 |

Duration, compressed byte size, and peak memory are observations, not production SLA;
allocator and ZIP compression can vary slightly. Raw worksheet XML proves validation,
column style, protection, and filter ranges do not create `<row>` or `<c>` nodes at
row 3001. Fresh data-sheet dimensions remain `A1:<last-column>2`.

The 32-Employee synthetic round-trip measured:

| Metric | Observed value |
| --- | ---: |
| File size | 65,541 bytes |
| ZIP uncompressed bytes | 305,655 |
| Worksheet XML bytes | 111,750 |
| Parsed Employees | 32 |
| Parsed registered Addresses | 32 |
| Validation result | `READY`, 0 error |
| Employee persistence during validation | 0 mutation |

Leading zeroes survive for `employee_number`, `phone`, and `postal_code`. Blank
template, 32-Employee fixture, and a workbook containing all fourteen optional child
example rows round-trip through parser/domain validation successfully.

## Security and semantic invariants

- Sheet/header order matches `EMPLOYEE_IMPORT_V4_CONTRACT` exactly before and after
  openpyxl save/reopen.
- Manifest values and signature input remain identical after visual round-trip.
- `__Manifest` remains `veryHidden`; Instructions/References/Manifest remain protected.
- Data sheets remain protected with editable input columns; example/system marker
  contract is unchanged.
- Endpoint no-store, safe filename, tenant scope, permission/module guard, audit event,
  and existing Employee Export separation remain covered by Phase 3 regression.
- Existing v1–v3 signed workbook compatibility remains covered by the Phase 1–14
  regression gate.

## Verification

```text
Phase 14 targeted generator/UX gate: 5 passed, 0 failed, 0 skipped
Generator/contract/forensic focused gate: 27 passed, 0 failed, 0 skipped
Import Phase 1–14 regression gate: 165 passed, 0 failed, 0 skipped
```

Targeted command:
`PYTHONPATH=. .venv/bin/pytest -q -p no:cacheprovider tests/test_employee_import_phase14_generator_ux.py`

The full gate covers create coordinator, secure parser, v1–v4 generator, validation,
commit, repeatable/restricted/add-on sheets, Review Buffer, UI operations, controlled
rollout, forensic cases, Phase 13 contract, and Phase 14 workbook UX. All mutation
tests use disposable SQLite/tmp storage.

## Manual and external gaps

Evidence manual yang tersedia:

- download template: `PASS` menurut konfirmasi pengguna 2026-08-24;
- kenyamanan membuka workbook: `PASS` menurut konfirmasi pengguna 2026-08-24;
- validasi manual: `SKIPPED` atas keputusan pengguna sebelum melanjutkan Phase 15.

The following claims are intentionally not made:

- no editor/version-specific Microsoft Excel save/reopen proof;
- no manual dropdown/error-validation or leading-zero save/reopen proof;
- no LibreOffice save/reopen proof because LibreOffice is not installed in this
  environment;
- no screenshot/video or physical keyboard/screen-reader walkthrough;
- no staging/production template download or real employee workbook;
- no cross-editor compatibility sign-off; this remains mandatory in Phase 17.

Phase 15 parser/validator resilience telah selesai atas instruksi pengguna tanpa
menganggap gap manual di atas sebagai release sign-off. Recommended release gate tetap
Product/HR wording serta Excel/LibreOffice validation/save/reopen inspection.
