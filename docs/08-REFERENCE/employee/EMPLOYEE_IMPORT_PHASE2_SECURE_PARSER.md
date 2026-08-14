---
title: Employee Import XLSX Phase 2 Secure Parser
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-14
verified_against_commit: 837c33f
supersedes: []
code_references:
  - services/employee/import_parser.py
  - tests/test_employee_import_phase2_secure_parser.py
  - requirements.txt
---

# Employee Import XLSX — Phase 2 Secure Parser Foundation

Tanggal: 2026-08-14
Roadmap: `docs/06-EXECUTION/active-roadmaps/import_data_emplyee.md`
Predecessor: `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE1_DRAFT_CREATE.md`
Status: **COMPLETE**

## 1. Hasil Implementasi

Phase 2 menambahkan boundary file XLSX yang deterministic, typed, dan tidak memiliki
akses database. Scope berhenti pada:

```text
untrusted XLSX bytes
-> filename/MIME/container preflight
-> ZIP dan OOXML security inspection
-> exact workbook contract
-> typed cell normalization
-> manifest HMAC verification
-> immutable neutral payload
```

Phase ini tidak menambahkan route, UI, template generator, staging, schema, database
query, persistence batch, ataupun mutation Employee. Hasil parser belum boleh
langsung diberikan kepada `EmployeeCreateCoordinator`; domain validation dan preview
tetap milik Phase 4.

## 2. Dependency Decision

Dependency runtime baru dipin eksplisit:

- `openpyxl==3.1.5` untuk read-only parse dan generator XLSX pada fase berikutnya;
- `defusedxml==0.7.1` agar XML parser yang digunakan `openpyxl` menolak entity dan
  construct XML berbahaya.

Parser memanggil `load_workbook(read_only=True, data_only=False, keep_links=False)`.
Formula tetap terlihat dan ditolak; parser tidak mengevaluasi formula atau mengikuti
external link.

`msoffcrypto-tool` tidak ditambahkan. File OOXML yang dilindungi password memakai
container OLE/CFBF, bukan ZIP XLSX biasa, sehingga boundary menolaknya sebelum
parsing dengan `XLSX_ENCRYPTED`. Phase ini tidak mempunyai kebutuhan bisnis untuk
decrypt. Keputusan ini juga menghindari dependency kriptografi tambahan yang tidak
diperlukan.

Audit hanya dependency baru:

```text
.venv/bin/python -m pip_audit -r <(printf 'openpyxl==3.1.5\ndefusedxml==0.7.1\n')
No known vulnerabilities found
```

Audit seluruh `requirements.txt` masih melaporkan advisory yang sudah ada pada
`Flask==3.0.3`, `pytest==8.4.2`, `click==8.1.8`, dan `Pillow==11.3.0`. Temuan itu
tidak berasal dari dependency Phase 2 dan tidak diubah dalam scope ini. Upgrade
harus menjadi pekerjaan dependency terpisah dengan regression penuh.

## 3. Contract Workbook Aktif

`EMPLOYEE_IMPORT_V1_CONTRACT` mengunci urutan dan header 16 sheet:

1. `Instructions`
2. `Employees`
3. `Addresses`
4. `Family_Members`
5. `Emergency_Contacts`
6. `Contracts`
7. `Educations`
8. `Work_Experiences`
9. `Certifications`
10. `Payroll_Finance`
11. `Legal_Compliance`
12. `Additional_Profile`
13. `Skills`
14. `Languages`
15. `References`
16. `__Manifest`

`Bank_Accounts`, `Medical_Notes`, department/organization unit, family NIK,
internal HR notes, dan field deferred lain pada matrix Phase 0 tidak diaktifkan.
Unknown, missing, reordered, renamed, duplicate, shifted, atau merged header/sheet
ditolak. Row `example_only=yes` diabaikan secara deterministic.

## 4. Security Boundary

Preflight memeriksa:

- ekstensi `.xlsx`, filename tanpa path, MIME, ZIP magic, dan struktur minimum OOXML;
- OLE/CFBF encrypted container dan encrypted ZIP entry;
- path traversal, backslash/NUL/absolute path, symlink, dan duplicate case-folded
  entry;
- macro/VBA, ActiveX, OLE/embedded package, external link, data connection,
  query/custom XML, image/drawing, signature, dan relationship yang tidak didukung;
- malformed XML dan XML entity melalui `defusedxml`;
- ukuran file/entry/uncompressed total, entry count, compression ratio, sheet, row,
  column, cell, text, employee, child row, serta elapsed time;
- formula dan error cell sebelum domain validation.

Error memakai stable code, lokasi sheet/row/column bila aman, dan metadata batas.
Raw cell value—termasuk field legal/compliance—tidak dimasukkan ke message atau
details.

## 5. Batas Resource Final

| Resource | Batas |
| --- | ---: |
| Upload | 10 MiB |
| ZIP entry | 256 |
| Total uncompressed | 50 MiB |
| Satu uncompressed entry | 20 MiB |
| Compression ratio | 100x untuk entry minimal 4 KiB |
| Sheet | 18 |
| Physical row per sheet | 3.001 |
| Total physical row | 4.000 |
| Column per sheet | 64 |
| Non-empty cell | 100.000 |
| Text per cell | 10.000 karakter |
| Employee row | 500 |
| Child row | 2.500 |
| Parse/preflight wall time | 30 detik |

Limit dapat diinjeksi lewat immutable `EmployeeImportParserLimits` untuk test, tetapi
menaikkan production limit memerlukan load-test dan persetujuan sesuai roadmap.

## 6. Manifest dan Neutral Payload

Manifest wajib `veryHidden` dan mempunyai exact key contract. Signature adalah
HMAC-SHA256 atas canonical JSON dari seluruh metadata selain signature. Secret
minimal 32 byte dan dibandingkan constant-time. Verifier menolak:

- signature invalid;
- template kind/version/schema yang tidak didukung;
- tenant yang berbeda;
- hash snapshot atau nonce invalid;
- expiry sebelum generated time;
- masa berlaku lebih dari 30 hari;
- generated time lebih dari lima menit di masa depan;
- template expired.

Parser mengembalikan frozen dataclass dengan text, integer, `Decimal`, boolean,
`date`, atau `None`. Identity/phone/postal/credential field wajib text sehingga
leading zero tidak hilang. Payload juga membawa SHA-256 file dan statistik preflight,
tetapi tidak membawa object workbook yang mutable.

## 7. Corpus dan Benchmark

Corpus otomatis mencakup valid, corrupt/random, OLE encrypted, manifest tampered,
formula, macro, ActiveX, embedded OLE, external/unsupported relationship, data
connection, image/signature, traversal, duplicate entry, zip-bomb-like ratio,
malformed/entity XML, oversized file/entry, deadline, missing/shifted/merged
contract, Unicode, leading zero, dan 64 input fuzz deterministic.

Maximum fixture pada perangkat development:

| Ukuran | Hasil |
| --- | ---: |
| File | 100.901 byte |
| Employee | 500 |
| Child row | 2.500 |
| Non-empty cell | 20.169 |
| ZIP entry | 24 |
| Uncompressed | 1.119.806 byte |
| Parse time | 5,6027 detik |
| Peak memory (`tracemalloc`) | 5,94 MiB |

Hasil berada di bawah gate 30 detik dan 128 MiB. Angka ini adalah evidence lokal,
bukan jaminan kapasitas production.

## 8. Verification

```text
.venv/bin/python -m py_compile services/employee/import_parser.py tests/test_employee_import_phase2_secure_parser.py
.venv/bin/python -m pytest -q tests/test_employee_import_phase2_secure_parser.py
32 passed in 14.27s

.venv/bin/python -m pytest -q \
  tests/test_employee_import_phase1_create_coordinator.py \
  tests/test_employee_import_phase2_secure_parser.py \
  tests/test_employee_core7_phase2.py tests/test_employee_core7_phase3.py \
  tests/test_employee_field_mapping.py tests/test_pkwt_domain.py
79 passed in 102.30s
```

AST regression membuktikan parser tidak mengimpor `sqlite3`, app, repository,
service mutation, atau `EmployeeCreateCoordinator`, serta tidak memanggil
`.execute()`/`.commit()`. Tidak ada browser/E2E atau persistence proof pada Phase 2
karena fase ini sengaja tidak mempunyai UI, route, maupun database side effect.

## 9. Risiko Residual dan Gate Berikutnya

- Encrypted OOXML dan legacy OLE spreadsheet sama-sama ditolak sebagai
  `XLSX_ENCRYPTED`; klasifikasi ini sengaja konservatif karena keduanya tidak boleh
  masuk parser.
- `reference_snapshot_hash` baru diverifikasi bentuk dan signature-nya. Perbandingan
  terhadap reference master terkini adalah tanggung jawab validation Phase 4.
- Compatibility manual terhadap Excel/LibreOffice belum berlaku sebelum template
  generator Phase 3 tersedia.
- Advisory dependency repository yang sudah ada perlu remediation terpisah.

Phase 3 aman dimulai setelah persetujuan pengguna. Scope berikutnya hanya template
generator dan download boundary; upload, preview, persistence, dan commit tetap
belum boleh dimulai.
