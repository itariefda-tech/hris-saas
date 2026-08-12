---
title: Employee Import XLSX Phase 1 Draft Create Coordinator
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-12
verified_against_commit: e9929cb
supersedes: []
code_references:
  - services/employee/create_service.py
  - tests/test_employee_import_phase1_create_coordinator.py
---

# Employee Import XLSX — Phase 1 Canonical Draft Create Coordinator

Tanggal: 2026-08-12
Roadmap: `docs/06-EXECUTION/active-roadmaps/import_data_emplyee.md`
Predecessor: `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE0_AUDIT.md`
Status: **COMPLETE**

## 1. Hasil Implementasi

Phase 1 menambahkan satu owner create Employee draft pada
`services/employee/create_service.py` tanpa menambahkan route, UI, parser XLSX,
template, dependency, atau schema baru.

Flow canonical:

```text
caller resolves actor + tenant
-> caller opens BEGIN IMMEDIATE transaction
-> EmployeeCreateCoordinator.create_draft(...)
-> strict command validation dan normalization
-> tenant/permission/schema/conflict checks
-> root compatibility INSERT
-> PersonalProfileService
-> AddressService (registered + primary)
-> EmploymentService (server-forced draft)
-> allow-list audit dalam connection yang sama
-> caller commit atau rollback
```

Coordinator tidak membuka connection dan tidak memanggil `commit()`, `rollback()`,
atau `close()`. Caller wajib sudah memiliki transaksi aktif. Untuk SQLite, batch
caller berikutnya wajib menggunakan `BEGIN IMMEDIATE` agar conflict revalidation dan
write lock berada dalam boundary transaksi yang sama.

## 2. Public Contract

Export baru dari package `services.employee`:

- `DraftEmployeeCreateCommand`
- `DraftEmployeeCreateResult`
- `EmployeeCreateCoordinator`
- `validate_draft_employee_create_command`
- `normalize_employee_phone`
- `EmployeeCreateConflict`
- `EmployeeCreateInvariantError`

Contoh pemakaian internal:

```python
conn.execute("BEGIN IMMEDIATE")
try:
    result = EmployeeCreateCoordinator(conn).create_draft(
        actor,
        tenant_id=resolved_tenant_id,
        payload=normalized_payload,
    )
    conn.commit()
except Exception:
    conn.rollback()
    raise
```

`tenant_id` adalah argumen service yang sudah di-resolve dari actor/session. Field
tersebut tidak termasuk payload command dan akan ditolak sebagai unknown/system
field bila disisipkan ke payload.

## 3. Input Phase 1

Required:

- `employee_number`
- `full_name`
- `work_email`
- `primary_phone`
- `gender`
- `marital_status`
- `registered_address.address_line`

Optional Personal:

- `birth_place`
- `birth_date`
- `religion`
- `blood_type`
- `nationality`
- `personal_email`
- `secondary_phone`

Optional Employment draft:

- `employment_type`
- `join_date`
- `probation_start_date`
- `probation_end_date`
- `permanent_date`
- `work_phone`
- `project_or_division_name`

Optional registered address components:

- `province`
- `city`
- `district`
- `subdistrict`
- `postal_code`

`address_type=registered`, `is_primary=true`, dan
`is_same_as_registered=false` divalidasi sebagai invariant. Unknown header/field,
`tenant_id`, `is_active`, `employment_status`, reference ID/code, restricted field,
dan downstream operational field ditolak.

Typed `DraftEmployeeCreateCommand` tetap direvalidasi ketika masuk coordinator.
Caller tidak dapat membentuk dataclass dengan employment `active` untuk melewati
server-forced draft policy.

## 4. Compatibility Mapping

| Canonical source | Root compatibility | Child canonical |
| --- | --- | --- |
| `employee_number` | `nik`, `employee_number` | `employee_employments.employee_number` |
| `full_name` | `name`, `full_name` | summary melalui root |
| `work_email` | `email` | `employee_employments.work_email` |
| normalized `primary_phone` | `no_hp` | `employee_personal_profiles.primary_phone` |
| `gender` | `gender` | personal `gender` |
| `marital_status` | `status_nikah` | personal `marital_status` |
| registered `address_line` | `address` | `employee_addresses.address_line` |
| Personal birth/religion/blood/nationality | legacy mirror bila kolom tersedia | personal profile |
| Address province/city/district/subdistrict/postal | root address mirrors | registered address |
| `join_date` | `first_join_date` bila kolom tersedia | employment `join_date` |

Root selalu `is_active=0`. Employment selalu `draft`. `site_id`, `client_id`, dan
`branch_id` tetap null. Coordinator tidak memanggil NIP assignment, readiness,
provisioning, movement, rehire, payroll, atau notification owner.

## 5. Permission dan Tenant

- Core create menerima `manage_employees`, `manage_employees_add`, atau
  `employee.manage`.
- Hak `manage_employees_add` hanya dielevasi melalui private permission checker
  selama aggregate baru ini dibuat; permission tersebut tidak ditambahkan ke
  `EMPLOYEE_MANAGE_PERMISSIONS`, sehingga tidak memberi hak edit employee existing.
- Actor non-global harus mempunyai tenant yang persis sama dengan target.
- Hanya `owner` dan `hr_superadmin` dapat memilih target tenant eksplisit ketika
  actor tidak sedang tenant-bound.
- Actor global yang sudah tenant-bound tidak dapat mengganti target tenant.
- Tenant harus ada dan berstatus `active`.

## 6. Conflict dan Soft Delete

Preflight conflict dilakukan dalam connection caller dan mencakup:

- email global pada Employee, termasuk soft-deleted;
- email global pada auth `users`;
- root `nik` global dan employee number tenant-scoped;
- employee number pada Employment;
- NIP yang sudah berada pada reservation table;
- telepon hasil normalisasi global, termasuk soft-deleted.

Conflict menghasilkan HTTP-compatible domain error `409` tanpa mengembalikan raw
email, telepon, employee number, existing row ID, atau data tenant lain. Unique race
yang sampai ke SQLite diterjemahkan ke error yang sama. Error database non-identity
diterjemahkan menjadi invariant error aman dengan nama tahap saja.

Tidak ada purge, delete, restore, revive, update, merge, atau upsert terhadap root
Employee existing.

## 7. Audit Atomic

Satu event `EMPLOYEE_DRAFT_CREATE` ditulis ke `audit_logs` dan compatibility `logs`
dalam connection/transaksi yang sama. Payload audit memakai allow-list:

- source coordinator;
- tenant ID;
- status draft/inactive;
- nama section yang dibuat;
- nama action service canonical.

Audit tidak menyimpan nama Employee, work/personal email, nomor telepon, alamat, atau
nilai Personal. Kegagalan audit menggagalkan aggregate dan caller dapat melakukan
rollback penuh.

## 8. Transaction dan Failure Evidence

Failure hook test-only menyuntikkan kegagalan setelah setiap mutation step:

1. root;
2. Personal;
3. Address;
4. Employment;
5. audit.

Pada setiap failure, row masih terlihat dalam transaksi caller, membuktikan
coordinator tidak melakukan rollback tersembunyi. Setelah caller menjalankan
rollback, root, seluruh child, employment history, dan audit kembali berjumlah nol.

Test juga membuktikan jumlah berikut tidak berubah:

- `users`;
- `assignments` dan `pending_employee_assignments`;
- `attendance`, `attendance_events`, dan manual attendance request;
- `payroll`, payroll employee profile, dan Employee payroll-finance profile;
- `notifications`.

## 9. File Berubah

- `services/employee/create_service.py` — command, validator, conflict guard,
  compatibility root writer, coordinator, dan atomic audit.
- `services/employee/errors.py` — structured conflict/invariant errors.
- `services/employee/__init__.py` — public service exports.
- `tests/test_employee_import_phase1_create_coordinator.py` — Phase 1 regression.
- roadmap dan documentation map — status/evidence Phase 1.

Tidak ada migration dan tidak ada perubahan pada `app.py`, route create individual,
template, CSS, JavaScript, atau database development live.

## 10. Verification

```text
.venv/bin/python -m pytest \
  tests/test_employee_import_phase1_create_coordinator.py -q
Result: 25 passed in 7.21s

.venv/bin/python -m pytest \
  tests/test_employee_import_phase1_create_coordinator.py \
  tests/test_employee_core7_phase2.py \
  tests/test_employee_core7_phase3.py -q
Result: 35 passed in 67.49s

.venv/bin/python -m pytest \
  tests/test_employee_import_phase1_create_coordinator.py \
  tests/test_employee_core7_phase*.py \
  tests/test_employee_field_mapping.py -q
Result: 74 passed, 4 failed in 418.85s
```

Empat failure terakhir identik dengan baseline Phase 0:

1. label `Export CSV` Phase 12 tidak ada pada UI sekarang;
2. `aria-label="Filter pegawai"` Phase 13 tidak ada;
3. binder create tabs Phase 13 tidak ada pada list page;
4. create individual menghasilkan employment `inactive`, sementara test lama
   mengharapkan `active`.

Phase 1 tidak mengubah surface tersebut. Targeted Phase 1 dan service regression
Phase 2/3 hijau tanpa failure.

## 11. Risiko Tersisa

- Caller Phase 5 wajib memakai `BEGIN IMMEDIATE`, commit/rollback eksplisit, dan
  tidak menelan domain error per row.
- Unique root email/NIK/phone masih global sementara employee number tenant-scoped;
  coordinator mengikuti constraint paling ketat sesuai Phase 0.
- Coordinator belum dipakai route apa pun. Ini disengaja sampai parser, template,
  preview, dan batch commit dibangun pada phase berikutnya.
- Reference, repeatable, payroll/legal/medical, dan field restricted tetap mengikuti
  status deferred pada audit Phase 0.
- Empat baseline failure Employee Core existing tetap bukan scope Phase 1.

Reviewer: Codex self-review; Phase 1 dijalankan atas instruksi pengguna.
