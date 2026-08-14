---
title: Employee Import XLSX Phase 3 Template Generator
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-14
verified_against_commit: c4c8929
supersedes: []
code_references:
  - services/employee/import_template.py
  - services/employee/import_parser.py
  - app.py
  - tests/test_employee_import_phase3_template_generator.py
---

# Employee Import XLSX — Phase 3 Template Generator v1

Tanggal: 2026-08-14
Roadmap: `docs/06-EXECUTION/active-roadmaps/import_data_emplyee.md`
Predecessor: `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE2_SECURE_PARSER.md`
Status: **COMPLETE**

## 1. Hasil Implementasi

Phase 3 menambahkan satu generator template resmi dan satu download boundary:

```text
GET /dashboard/admin/employees/import/template.xlsx
-> login/admin + subscription + Employee module + create/manage permission
-> tenant hanya dari actor/session
-> active exact-tenant reference resolver
-> canonical 16-sheet workbook generator
-> manifest HMAC-SHA256
-> high-severity allow-list audit
-> private/no-store XLSX response
```

Route tidak menerima target tenant dari query/body. Parameter seperti
`?tenant_id=...` diabaikan; manifest selalu memakai tenant actor yang sudah di-resolve
server. Phase ini tidak menambahkan upload, preview, staging, schema, migration,
batch persistence, Employee mutation, atau tombol UI import. Tombol dan workflow UI
tetap milik Phase 10 setelah backend Phase 4–9 tersedia.

## 2. Service dan Contract

`EmployeeImportTemplateGenerator` memakai langsung
`EMPLOYEE_IMPORT_V1_CONTRACT` milik parser Phase 2. Header dan sheet tidak disalin ke
kontrak kedua. Golden contract hash v1:

```text
b40edc5074d9c76e468724dd1286e59c84e512227c6d1e214ed7ad7b632d1817
```

Template berisi 16 sheet aktif hasil matrix Phase 0. `Bank_Accounts`,
`Medical_Notes`, department/organization-unit, family NIK, internal HR notes, dan
field deferred lain tidak diterbitkan.

`Instructions`, `References`, dan `__Manifest` protected. Manifest berstatus
`veryHidden`. Seluruh data sheet mempunyai:

- exact snake-case header;
- freeze pane `A2` dan autofilter;
- header comment berisi type, required/optional, dan sensitivity;
- warna berbeda untuk required, optional, restricted, dan marker system;
- sheet protection dengan input column unlocked;
- format text/date/integer/decimal untuk menjaga leading zero;
- dropdown canonical yang menunjuk sheet `References`;
- satu baris contoh `example_only=yes` yang selalu diabaikan parser.

Cell kosong tidak dipre-create sampai row maksimum. Dropdown dan column format tetap
mencakup row 2–3.001 tanpa membuat physical row kosong yang akan melampaui limit
parser Phase 2.

## 3. Reference Resolver

`EmployeeImportReferenceResolver` hanya membaca:

- enum canonical dari validator Employee;
- position aktif dengan `tenant_id` exact;
- job level aktif dengan `tenant_id` exact;
- grade aktif dengan `tenant_id` exact;
- Employee aktif dengan `tenant_id` exact untuk supervisor/manager key.

Row inactive, soft-deleted, tenant lain, dan row tanpa stable code tidak masuk.
Reference Employee hanya membawa `employee_number` dan display name. Email, phone,
salary range, compliance number, payroll value, database ID, dan restricted value
lain tidak pernah dipilih.

Kode reference yang tidak aman atau duplicate menjadi blocker. Label selalu ditulis
sebagai explicit string sehingga nama yang diawali `=`, `+`, `-`, atau `@` tidak
menjadi formula Excel. Snapshot hash adalah SHA-256 atas canonical sorted
`reference_type/code/label` JSON.

## 4. Manifest dan Secret

Manifest memuat tenant ID, actor user ID, generated/expiry time, contract versions,
reference snapshot hash, random URL-safe nonce, dan HMAC signature. Masa berlaku
default tujuh hari dan tetap di bawah hard limit 30 hari parser.

`employee_import_manifest_secret()` menghasilkan key 32 byte melalui HMAC domain
separation `employee-import-manifest-v1` dari Flask application secret. Raw app
secret, derived secret, nonce, dan signature tidak dimasukkan ke audit atau response
metadata di luar workbook.

## 5. Download dan Audit

Response memakai:

- MIME `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`;
- filename ASCII aman
  `employee_import_template_<tenant-slug>_v1_<YYYYMMDD>.xlsx`;
- quoted `Content-Disposition`;
- `Cache-Control: no-store, private`;
- `Pragma: no-cache`;
- global `X-Content-Type-Options: nosniff`.

Audit action `employee_import_template_download` ber-severity `high` dan hanya
menyimpan tenant, template/schema version, contract hash, reference snapshot hash,
reference count, serta file SHA-256. Audit tidak menyimpan signature, nonce, secret,
atau restricted Employee value.

Export Employee existing tetap route dan contract terpisah:
`/dashboard/admin/employees/export.xlsx` masih mengembalikan
`attachment; filename=employees.xlsx` dengan satu sheet `Employees`.

## 6. Golden Round-Trip dan Security Evidence

Test membuktikan:

- output generator diterima parser Phase 2 secara deterministic;
- seluruh example row hilang dari neutral data payload;
- template tenant lain, expired, unsupported version, dan tampered ditolak;
- missing/renamed sheet dan renamed header ditolak;
- exact-tenant active References dan absence restricted values;
- leading-zero field tetap text;
- formula-like reference label tetap string;
- permission, module, inactive tenant, cross-tenant, dan query tenant override ditolak
  atau diabaikan sesuai boundary;
- route menghasilkan no-store response dan allow-list audit;
- source generator tidak mempunyai SQL INSERT/UPDATE/DELETE dan tidak mengimpor
  Employee mutation coordinator.

Sample disposable yang dibuka pada Microsoft Excel:

```text
file bytes: 49.213
file SHA-256: 45ba5e19bff7e1919b6ca5c96fb072d7d97a66c07dc82209ec61f251d53440da
Excel worksheet count: 16
Excel headers: Instructions=section, Employees=employee_number,
               References=reference_type, __Manifest=key
Excel manifest visibility: sheet very hidden
```

Microsoft Excel for macOS membuka file tanpa repair prompt. AppleScript membaca
workbook/sheet/cell secara langsung lalu menutup hanya workbook disposable tanpa
menyimpan. Excel Windows dan LibreOffice tetap merupakan environment-specific
manual check saat controlled rollout, bukan klaim dari mesin ini.

## 7. Performance

Lima generate run pada fixture 46 reference:

```text
seconds: 0.7381, 0.7498, 0.6869, 0.6713, 0.6816
maximum observed: 0.7498s
mean: 0.7056s
maximum peak memory: 1.42 MiB
file size: 49.215–49.217 byte
```

Hasil berada di bawah target awal 5 detik. ZIP metadata timestamp membuat file hash
instance dapat berbeda walau neutral workbook contract deterministic; golden
authority adalah contract hash dan parser round-trip, bukan binary hash tunggal.

## 8. Verification

```text
.venv/bin/python -m pytest -q \
  tests/test_employee_import_phase3_template_generator.py
12 passed in 26.24s

.venv/bin/python -m pytest -q \
  tests/test_employee_import_phase3_template_generator.py \
  tests/test_employee_import_phase2_secure_parser.py
44 passed in 42.28s

.venv/bin/python -m pytest -q \
  tests/test_employee_import_phase1_create_coordinator.py \
  tests/test_employee_import_phase2_secure_parser.py \
  tests/test_employee_import_phase3_template_generator.py \
  tests/test_employee_core7_phase2.py tests/test_employee_core7_phase3.py \
  tests/test_employee_field_mapping.py tests/test_pkwt_domain.py
91 passed in 109.78s
```

`py_compile`, `compileall`, `pip check`, diff check, documentation validation, dan
test-group assignment juga menjadi final gate commit Phase 3.

## 9. Risiko Residual dan Gate Berikutnya

- Reference snapshot baru dibekukan di template; perbandingan dengan state database
  saat upload adalah tanggung jawab Phase 4.
- Beberapa field free-text belum mempunyai enum bisnis canonical dan sengaja tidak
  diberi dropdown palsu.
- Excel Windows/LibreOffice belum diuji di mesin ini.
- Advisory dependency repository yang sudah dicatat Phase 2 tetap membutuhkan task
  upgrade terpisah.

Phase 4 aman dimulai setelah instruksi pengguna. Scope berikutnya adalah upload,
staging, validation, dan preview tanpa Employee commit.
