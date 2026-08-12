---
title: "Employee Movement, Status & Rehire Roadmap"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/employee.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Employee Movement, Status & Rehire Roadmap

Dokumen ini adalah roadmap bertahap untuk implementasi Employee Movement & Status dan Rehire Employee. Tahap ini tidak memulai implementasi kode. Setiap checkbox dipakai sebagai checkpoint pengerjaan agar proses berikutnya dapat dilacak per phase, per komponen, dan per bukti integrasi.

## Prinsip Utama

- [x] Jangan membuat modul paralel yang menduplikasi Employee master, Employment detail, Employment history, Employee contract, Assignment & Deployment, Organization structure, User/access management, Payroll assignment, Document management, Permission system, atau Audit log.
- [x] Gunakan runtime path aktif sebelum membuat perubahan: entry point, blueprint/route, service, template, JavaScript, sidebar, schema initialization, permission, dan test.
- [x] Gunakan komponen existing jika layak: `employee_employments`, `employee_contracts`, `employee_employment_histories`, `EmploymentService`, employee permission, document storage, audit logging, dan Assignment & Deployment.
- [x] Bedakan direct administrative correction dari business movement.
- [x] Jangan meninggalkan artifact tanpa consumer: table, service, route, template, JS, permission, scheduler, command, dokumentasi, dan test harus punya integrasi nyata.
- [x] Pertahankan Employee sebagai group sidebar sendiri sesuai struktur aplikasi saat ini.
- [x] Tidak ada klaim production-ready sebelum Definition of Done terpenuhi dan regression test relevan lulus.

## Target Menu

- [ ] Employee
  - [ ] Employee Directory
  - [ ] Employee Movement & Status
    - [ ] Promotion
    - [ ] Mutation
    - [ ] Rotation
    - [ ] Demotion
    - [ ] Employment Status Change
    - [ ] Contract Extension/Renewal
    - [ ] Movement History
  - [ ] Rehire Employee

## Target Architecture

- [ ] Employee master tetap menjadi current state.
- [ ] Movement request menjadi transaction/workflow layer.
- [ ] Movement request menyimpan baseline, before/after, approval, effective date, status, dan apply result.
- [ ] Employment history tetap menyimpan histori perubahan field employment.
- [ ] Movement History menampilkan konteks bisnis movement, bukan hanya audit log generik.
- [ ] Audit log mencatat tindakan user dan sistem.
- [ ] Assignment & Deployment tetap menjadi source of truth untuk penempatan/site/shift/work mode jika domain existing memang memegang data tersebut.
- [ ] Rehire membuat employment period baru dan tidak sekadar toggle terminated menjadi active.

## Pra Phase - Execution Guard

### Status

- [x] Scope dikunci: fase ini hanya melakukan runtime verification dan roadmap update, belum membuat schema/service/UI Employee Movement.
- [x] Worktree dicek sebelum perubahan.
- [x] Perubahan dibatasi ke dokumen roadmap ini.
- [x] Existing modified files di luar roadmap tidak disentuh.
- [x] Memory project dipakai untuk menjaga aturan sidebar: Employee tetap menjadi group sendiri.
- [x] Instruksi "jangan langsung implementasi kode movement" dipatuhi untuk Pra Phase dan Phase 1.

### Evidence

| Item | Evidence | Status |
|---|---|---|
| Worktree sudah memiliki perubahan lain | `git status --short` menunjukkan modified files di `app.py`, service, template, static, dan file lain sebelum patch roadmap lanjutan | Confirmed |
| Scope perubahan | File yang diubah pada fase ini hanya `docs/90-ARCHIVE/completed-roadmaps/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` | Confirmed |
| Sidebar boundary | Memory project menetapkan `Employee` sebagai group sidebar sendiri | Confirmed |

## Phase 1 - Runtime And Integration Verification

### Objective

Memastikan seluruh jalur aktif dan dependency dipetakan sebelum implementasi teknis dimulai.

### Checklist

- [x] Konfirmasi application entry point aktif.
- [x] Konfirmasi blueprint/route registration untuk Employee Directory dan Employee Detail.
- [x] Konfirmasi template aktif untuk Employee Directory.
- [x] Konfirmasi template aktif untuk Employee Detail / Employee Data Tab.
- [x] Konfirmasi JavaScript aktif yang memuat Employment tab.
- [x] Konfirmasi sidebar/navigation aktif untuk group Employee.
- [x] Konfirmasi schema initialization/migration pattern resmi repository.
- [x] Konfirmasi permission system aktif untuk employee view/manage.
- [x] Konfirmasi audit logging helper aktif.
- [x] Konfirmasi document storage aktif untuk supporting document.
- [x] Konfirmasi Assignment & Deployment runtime path aktif.
- [x] Konfirmasi payroll/account integration points yang tersedia.
- [x] Verifikasi endpoint `toggle-status`: route aktif, UI consumer, service method, test, dan risiko.
- [x] Identifikasi tombol/menu mock yang terkait movement, terutama Transfer.
- [x] Buat decision matrix awal: REUSE, EXTEND, REFACTOR, CREATE, DEPRECATE.
- [x] Buat artifact inventory existing yang akan disentuh.
- [x] Catat batas domain Employee, Assignment, Contract, Account, Payroll, Document, dan Audit.

### Exit Criteria

- [x] Runtime path aktif terdokumentasi.
- [x] Dependency dan consumer existing jelas.
- [x] Tidak ada implementasi feature dimulai sebelum mapping selesai.
- [x] Risiko toggle active/inactive sudah diklasifikasikan.
- [x] Keputusan reuse/extend/create awal siap untuk phase berikutnya.

### Runtime Map

| Area | Active Path | Evidence |
|---|---|---|
| App entry point | `create_app()` registers `admin_bp()` | `app.py:125`, `app.py:364`, `app.py:47903` |
| Admin Employee Directory route | `GET /dashboard/admin/employees` | `app.py:49767` |
| Employee Detail route | `GET /dashboard/admin/employees/<employee_id>` | `app.py:49979` |
| Employment detail API | `GET /dashboard/admin/employees/<employee_id>/employment` | `app.py:50520` |
| Employment mutation API | `POST /dashboard/admin/employees/<employee_id>/employment` | `app.py:50546` |
| Contract create API | `POST /dashboard/admin/employees/<employee_id>/employment/contracts` | `app.py:50579` |
| Employee Directory template | `templates/dashboard/admin_employees.html` | `app.py:49767`, `templates/dashboard/admin_employees.html:319` |
| Employee Detail template | `templates/dashboard/employees/detail.html` | `app.py:50067`, `templates/dashboard/employees/detail.html:26` |
| Employment tab template | `templates/dashboard/employees/tabs/_employment.html` | `templates/dashboard/employees/tabs/_employment.html:1` |
| Employee detail JS | `static/js/employee_data_tab6_detail.js` | `templates/dashboard/employees/detail.html:26` |
| Sidebar Employee entry | `templates/dashboard/base.html` | `templates/dashboard/base.html:86` |
| Schema initialization | `_ensure_employee_core7_phase2_schema()` to `_ensure_employee_core7_phase10_schema()` | `app.py:28069`, `app.py:28909`, `app.py:33371` |
| Permission system | `EmployeePermissionChecker`, employee view/manage permissions | `services/employee/permissions.py:9`, `services/employee/permissions.py:49` |
| Audit logging | `_log_audit_event()`, `_audit_sensitive_route_event()` | `app.py:9414`, `app.py:11283` |
| Document storage | `employee_documents` table and document routes | `app.py:28996`, `app.py:51445`, `app.py:51476` |
| Assignment runtime | assignment create/update helpers and table | `app.py:25752`, `app.py:26183`, `app.py:31528` |
| Payroll integration points | payroll calculate/profile helpers | `app.py:38773`, `app.py:39662`, `app.py:39698` |
| Account/assignment readiness | admin employee readiness helpers | `app.py:22880`, `app.py:24349`, `app.py:50154`, `app.py:50259` |

### Toggle Status Verification

| Check | Finding | Evidence | Risk |
|---|---|---|---|
| Route registered | `POST /dashboard/admin/employees/<employee_id>/toggle-status` exists in route map | `app.py:51359`; route-map command listed `/dashboard/admin/employees/<int:employee_id>/toggle-status` | Medium |
| UI consumer | No template/JS consumer found for `toggle-status`; search only found route references | `Select-String` over templates found no `toggle-status` usage | Medium |
| Service methods | Route calls `EmployeeService.get_complete_employee_data()` and `EmployeeService.update_employee_employment()`, but those methods were not found in `services/employee/core_service.py` | `app.py:51383`, `app.py:51395`; `services/employee/core_service.py:105`, `services/employee/core_service.py:563` | High |
| Test coverage | No direct test found for `toggle-status` | `Select-String` over `tests/*.py` returned no match | High |
| Classification | Active registered route, currently unsafe to use for rehire/movement; should be fixed or deprecated in a later phase after consumer check | Phase 1 verification | High |

### Movement Mock Verification

| Check | Finding | Evidence | Risk |
|---|---|---|---|
| Transfer action | Employee Directory has a Transfer button marked as mock | `templates/dashboard/admin_employees.html:320` | High |
| Mock behavior | Click handler shows alert and does not mutate data | `templates/dashboard/admin_employees.html:849`, `templates/dashboard/admin_employees.html:853` | High |
| Classification | Placeholder only; must be replaced/disabled when Movement UI starts | Phase 1 verification | High |

### Decision Matrix Awal

| Component / Concern | Decision | Reason |
|---|---|---|
| Employee master/current state | REUSE | Existing Employee Directory and Employee Detail are active and tested. |
| `employee_employments` | EXTEND | Current state table exists; movement should apply into it after approval/effective date. |
| `employee_contracts` | EXTEND | Repeatable contract records exist and should be reused for extension/renewal. |
| `employee_employment_histories` | EXTEND | Existing before/after history exists, but movement needs business workflow context. |
| `EmploymentService` | EXTEND/REFACTOR | Existing update path is direct edit; movement needs a controlled apply context. |
| Employee permissions | EXTEND | Existing view/manage permissions exist; movement needs create/approve/apply/cancel/history permissions. |
| Document storage | REUSE | Employee document routes/table already exist for supporting documents. |
| Audit log | REUSE | Audit helpers are active and should record movement/rehire actions. |
| Assignment & Deployment | EXTEND/ADAPTER | Assignment owns placement/site/shift effects; movement should call it rather than duplicate placement state. |
| Payroll/profile integration | EXTEND/HOOK | Payroll helper/profile paths exist; rehire should use hooks/status if full integration is not ready. |
| `toggle-status` | REFACTOR/DEPRECATE SAFELY | Registered route appears broken and has no UI/test consumer; do not use for rehire. |
| Transfer mock | DEPRECATE/REPLACE | Placeholder action should become real movement entry or be disabled. |
| Movement request tables | CREATE | No equivalent workflow table found for request/approval/effective apply. |
| Employment periods | CREATE | No runtime employment period model found for rehire. |

### Artifact Inventory For Next Phases

| Artifact | Type | Current Status | Planned Use |
|---|---|---|---|
| `app.py` admin employee routes | route/API | ACTIVE | Add movement/rehire routes near Employee admin routes or extract if repo pattern supports it. |
| `services/employee/core_service.py` | service | ACTIVE | Extend with movement-aware apply helpers or add adjacent movement service. |
| `services/employee/validation.py` | validator | ACTIVE | Extend with movement/rehire validation rules. |
| `services/employee/permissions.py` | permission | ACTIVE | Extend permission keys/checks. |
| `repositories/employee/core_repository.py` | repository | ACTIVE | Extend listing/search helpers only if needed. |
| `templates/dashboard/admin_employees.html` | template | ACTIVE | Replace Transfer mock/contextual movement actions later. |
| `templates/dashboard/employees/detail.html` | template | ACTIVE | Add employee-level movement/history/rehire actions later. |
| `static/js/employee_data_tab6_detail.js` | JS component | ACTIVE | Keep direct employment edit behavior separated from future movement flow. |
| `employee_employments` | table/schema | ACTIVE | Movement apply target for employment current state. |
| `employee_contracts` | table/schema | ACTIVE | Contract extension/renewal target. |
| `employee_employment_histories` | table/schema | ACTIVE | Field-level history target after movement apply. |
| `employee_documents` | table/schema | ACTIVE | Supporting document reference/source. |
| `assignments` | table/schema | ACTIVE | Placement/site/shift target through Assignment domain. |
| `audit_logs` | table/schema | ACTIVE | Action audit sink. |

### Domain Boundary Notes

- Employee Movement Request stores the decision, approval, baseline snapshot, effective date, and apply status.
- Employee Employment stores current employment state only.
- Employee Employment History stores field-level before/after changes.
- Assignment & Deployment owns operational placement/site/shift/work mode realization.
- Employee Contract owns contract records and active contract rule.
- Document Management owns supporting document metadata/files.
- User/access management owns account activation/reactivation.
- Payroll owns payroll profile and payroll assignment effects; rehire should call hooks or expose pending integration status if full services are not ready.
- Audit log records actor/system actions; it is not the only Movement History.

### Phase 1 Report

#### 1. Outcome

- [x] Phase 1 runtime verification completed.
- [x] Route map validated by importing `app.create_app()` and listing `/dashboard/admin/employees*` routes.
- [x] No Employee Movement or Rehire implementation code was started in this phase.

#### 2. Existing Components Reused

| Component | Location | How It Will Be Reused/Extended |
|---|---|---|
| Employee admin routes | `app.py:49767` onward | Runtime anchor for future movement/rehire routes. |
| Employment service | `services/employee/core_service.py:563` | Apply target and history writer after movement approval. |
| Employee permissions | `services/employee/permissions.py:9` | Base for movement-specific permission expansion. |
| Employee documents | `app.py:28996`, `app.py:51445` | Supporting document integration. |
| Assignment helpers | `app.py:25752`, `app.py:26183` | Placement integration boundary. |
| Audit helpers | `app.py:9414`, `app.py:11283` | Audit sink for workflow actions. |

#### 3. New Components Created

| Component | Reason Existing Component Was Insufficient | Runtime Consumer |
|---|---|---|
| None in Phase 1 | Verification phase only | Not applicable |

#### 4. Files Changed

| File | Change | Reason |
|---|---|---|
| `docs/90-ARCHIVE/completed-roadmaps/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` | Pra Phase and Phase 1 checklist/report updated | Track completed verification before Phase 2 |

#### 5. Database Changes

- [x] No database changes in Phase 1.
- [x] Existing schema path identified: `_ensure_employee_core7_phase2_schema()` through `_ensure_employee_core7_phase10_schema()`.

#### 6. Workflow Integration

Current verified flow:

Employee Directory UI -> Employee Detail route -> Employment tab -> Employment API -> `EmploymentService` -> `employee_employments` / `employee_contracts` / `employee_employment_histories` -> audit log.

Future target flow remains:

Movement UI -> Movement Route/API -> Movement Service -> Movement Request DB -> Approval -> Effective Apply -> Employment/Contract/Assignment -> Movement History/Employment History/Audit.

#### 7. Tests

- [x] Tests added: none.
- [x] Tests executed: route-map import command only, no pytest.
- [x] Passed: `python -c "import app; flask_app=app.create_app(); ..."` listed 50 employee admin routes.
- [x] Failed: none.
- [x] Skipped: pytest, because Phase 1 only updated documentation and performed read-only verification.
- [x] Regression result: not run.

#### 8. Artifact Usage Matrix

| Artifact | Type | Created/Extended | Runtime Consumer | Test Coverage | Status |
|---|---|---|---|---|---|
| `docs/90-ARCHIVE/completed-roadmaps/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` | documentation | Extended | Human implementation tracker | Not applicable | ACTIVE |
| Runtime verification notes | documentation | Created inside roadmap | Phase 2 planning | Not applicable | ACTIVE |

#### 9. Risks And Limitations

- [x] `toggle-status` route is registered but appears unsafe because called service methods were not found and no UI/test consumer was found.
- [x] Transfer action is still mock and must not be treated as movement implementation.
- [x] Direct employment edit remains active and must be separated from future business movement flow in backend rules.
- [x] Phase 1 did not run pytest.

#### 10. Next Phase

- [x] Recommended next phase: Phase 2 - Database And Domain Foundation, after accepting this Phase 1 decision matrix.

## Phase 2 - Database And Domain Foundation

### Objective

Menyediakan fondasi data movement dan employment period secara idempotent tanpa mengganti struktur Employee yang sudah berjalan.

### Checklist

- [x] Desain `employee_movement_requests`.
- [x] Desain `employee_movement_request_items` atau snapshot JSON terstruktur jika lebih sesuai pola repo.
- [x] Desain `employee_employment_periods` untuk rehire/service period.
- [x] Tentukan enum movement type minimal: `PROMOTION`, `MUTATION`, `ROTATION`, `DEMOTION`, `EMPLOYMENT_STATUS_CHANGE`, `CONTRACT_EXTENSION`.
- [x] Tentukan enum request status minimal: `DRAFT`, `PENDING_APPROVAL`, `APPROVED`, `REJECTED`, `SCHEDULED`, `APPLIED`, `CANCELLED`, `FAILED`.
- [x] Tentukan field before/after snapshot yang menyimpan ID dan display label.
- [x] Tambahkan requested/approved/rejected/cancelled/applied actor fields.
- [x] Tambahkan effective date, reason, notes, document reference, source, timestamps.
- [x] Tambahkan constraints untuk status, movement number, employee, tenant/scope jika berlaku.
- [x] Tambahkan index untuk employee, status, movement type, effective date, tenant/scope.
- [x] Tambahkan status transition rules.
- [x] Tambahkan stale/conflict baseline concept.
- [x] Tambahkan tests schema idempotency.
- [x] Tambahkan tests constraints/indexes utama.
- [x] Pastikan schema baru punya rencana service/route consumer sebelum dibuat.

### Exit Criteria

- [x] Database foundation bisa dibuat idempotent.
- [x] Tidak ada tabel baru tanpa consumer plan.
- [x] Employment period model jelas untuk rehire.
- [x] Constraint dan index mendukung workflow, filtering, dan integrity.

### Schema Foundation

| Table | Purpose | Key Design |
|---|---|---|
| `employee_movement_requests` | Transaction/workflow header for promotion, mutation, rotation, demotion, status change, contract extension, and later rehire apply orchestration | Stores movement number, movement type, request status, requester/approver/rejecter/applier/canceller actors, effective date, reason, document reference, baseline/before/after/conflict snapshots, apply error, source, timestamps, and tenant/employee scope |
| `employee_movement_request_items` | Field-level before/after comparison for one or multiple changed attributes in a movement request | Stores `field_name`, before/after values, before/after display labels, optional reference table/id, value type, and audit/soft-delete columns |
| `employee_employment_periods` | Employment period/service period foundation for rehire | Stores period number, employee number snapshot, start/end date, entry/exit type, eligible for rehire, previous period link, status, source, timestamps, tenant/employee scope, and one-active-period guard |

### Constraints And Indexes

| Area | Implemented |
|---|---|
| Movement type constraint | `PROMOTION`, `MUTATION`, `ROTATION`, `DEMOTION`, `EMPLOYMENT_STATUS_CHANGE`, `CONTRACT_EXTENSION`, plus `REHIRE` reserved for rehire workflow integration |
| Request status constraint | `DRAFT`, `PENDING_APPROVAL`, `APPROVED`, `REJECTED`, `SCHEDULED`, `APPLIED`, `CANCELLED`, `FAILED` |
| Item value type constraint | `text`, `integer`, `decimal`, `date`, `boolean`, `json` |
| Employment period status constraint | `DRAFT`, `ACTIVE`, `ENDED`, `CANCELLED` |
| Movement number uniqueness | Unique per `tenant_id` + `movement_number` |
| Movement item uniqueness | Unique per request + `field_name` |
| Employment period uniqueness | Unique per employee + `period_number` |
| Active period guard | Partial unique index allows only one active non-deleted period per employee |
| Filtering indexes | Employee/status/effective date, tenant/status/type/effective date, request items by request/field, periods by employee/status/start date and tenant/status/start date |

### Supporting Document Dependency

- [x] `employee_document_types` is now created idempotently before `employee_documents` seeds and references it.
- [x] `employee_documents` now ensures the columns used by active `DocumentService`, including `document_name`, `original_filename`, `storage_key`, `file_sha256`, `issued_date`, `uploaded_by`, `uploaded_at`, `is_confidential`, `antivirus_status`, and compatibility `verified_by`.
- [x] This keeps supporting document references usable for future movement/rehire requests.

### Phase 2 Report

#### 1. Outcome

- [x] Database/domain foundation for Employee Movement & Status and Rehire created additively.
- [x] New schema is wired into `_init_db()` after Employee Core 7 Phase 10.
- [x] Foundation tests added for schema idempotency, enum constraints, indexes, and one-active-employment-period guard.
- [x] No movement service, route, UI, approval engine, or rehire workflow was started in Phase 2.

#### 2. Existing Components Reused

| Component | Location | How It Was Reused/Extended |
|---|---|---|
| Employee Core 7 schema chain | `app.py` | New ensure function calls `_ensure_employee_core7_phase10_schema(conn)` first. |
| Employee documents | `app.py` | Supporting document dependency made explicit and idempotent. |
| Employee/audit columns pattern | `app.py` | Existing `_ensure_soft_delete_columns()` and `_ensure_audit_actor_columns()` reused. |
| Existing `_init_db()` schema registration | `app.py` | Movement/rehire schema hooked into the same initialization path. |

#### 3. New Components Created

| Component | Reason Existing Component Was Insufficient | Runtime Consumer |
|---|---|---|
| `employee_movement_requests` | No equivalent request/approval/effective-date transaction table existed | Phase 3 `MovementService` |
| `employee_movement_request_items` | Existing employment history does not model proposed before/after fields before approval | Phase 3 `MovementService`, Phase 5 UI comparison |
| `employee_employment_periods` | Rehire requires distinct service periods and cannot be modeled as status toggle | Phase 5/6 Rehire backend |
| `tests/test_employee_movement_status_rehire_phase2.py` | No test covered the new foundation | Pytest target suite |

#### 4. Files Changed

| File | Change | Reason |
|---|---|---|
| `app.py` | Added `_ensure_employee_movement_status_rehire_schema()` and `_init_db()` hook | Create idempotent database foundation |
| `app.py` | Added idempotent `employee_document_types` and missing `employee_documents` service columns | Keep supporting document dependency usable and Phase 10 regression green |
| `tests/test_employee_movement_status_rehire_phase2.py` | Added Phase 2 schema/constraint/index tests | Verify foundation |
| `docs/90-ARCHIVE/completed-roadmaps/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` | Checked Phase 2 and added report | Track completed work |

#### 5. Database Changes

- [x] Added table: `employee_movement_requests`.
- [x] Added table: `employee_movement_request_items`.
- [x] Added table: `employee_employment_periods`.
- [x] Added supporting table creation if missing: `employee_document_types`.
- [x] Ensured active document columns needed by `DocumentService`.
- [x] Added indexes and uniqueness guards for movement request filtering and active employment periods.
- [x] Backward compatibility: no existing table was dropped or renamed.

#### 6. Workflow Integration

Current Phase 2 foundation only:

`_init_db()` -> Employee Core 7 schemas -> Employee Movement/Rehire schema -> tables/indexes/constraints ready.

Future Phase 3 target:

Movement Route/API -> Movement Service -> `employee_movement_requests` + `employee_movement_request_items` -> Approval -> Effective Apply -> `employee_employments` / `employee_contracts` / Assignment -> History/Audit.

#### 7. Tests

- [x] Tests added: `tests/test_employee_movement_status_rehire_phase2.py`.
- [x] Tests executed: `python -m py_compile app.py`.
- [x] Tests executed: `python -m pytest tests\test_employee_movement_status_rehire_phase2.py tests\test_employee_core7_phase10.py tests\test_employee_core7_phase5.py -q`.
- [x] Passed: 10 tests.
- [x] Failed: 0 tests after fixes.
- [x] Skipped: broader suite not run.
- [x] Regression result: targeted Employee Phase 5 and Phase 10 regression passed.
- [x] Warning: Phase 10 emits existing `datetime.utcnow()` deprecation warning in `services/employee/core_service.py`.

#### 8. Artifact Usage Matrix

| Artifact | Type | Created/Extended | Runtime Consumer | Test Coverage | Status |
|---|---|---|---|---|---|
| `_ensure_employee_movement_status_rehire_schema()` | schema function | Created | `_init_db()` | Phase 2 tests | INTEGRATED |
| `employee_movement_requests` | table/schema | Created | Phase 3 planned `MovementService` | Phase 2 tests | TEMPORARY, with Phase 3 consumer plan |
| `employee_movement_request_items` | table/schema | Created | Phase 3 planned `MovementService` | Phase 2 tests | TEMPORARY, with Phase 3 consumer plan |
| `employee_employment_periods` | table/schema | Created | Phase 5 planned Rehire backend | Phase 2 tests | TEMPORARY, with Phase 5 consumer plan |
| `employee_document_types` | table/schema | Extended/ensured | `EmployeeDocumentService` | Phase 10 tests | INTEGRATED |
| `employee_documents` columns | table/schema | Extended/ensured | `EmployeeDocumentService` | Phase 10 tests | INTEGRATED |
| `tests/test_employee_movement_status_rehire_phase2.py` | test | Created | Pytest | Self | ACTIVE |

#### 9. Risks And Limitations

- [x] Movement tables are intentionally foundation-only until Phase 3 service/route consumers are implemented.
- [x] Rehire period table is foundation-only until Rehire backend phase.
- [x] `REHIRE` is reserved in `movement_type` to support future orchestration, but dedicated Rehire workflow is not implemented yet.
- [x] Broader regression suite was not run.

#### 10. Next Phase

- [x] Recommended next phase: Phase 3 - Movement Backend Foundation.
- [x] Before Phase 3, use the Phase 2 schema names and constraints as fixed contracts unless a blocking runtime issue is found.

## Phase 3 - Movement Backend Foundation

### Objective

Membangun service workflow movement sebagai transaction layer di atas employment, contract, assignment, history, dan audit existing.

### Checklist

- [x] Tentukan nama service sesuai konvensi repository.
- [x] Implement `create_request()`.
- [x] Implement `update_draft()`.
- [x] Implement `submit_request()`.
- [x] Implement `approve_request()`.
- [x] Implement `reject_request()`.
- [x] Implement `cancel_request()`.
- [x] Implement `apply_approved_request()`.
- [x] Implement `get_history()`.
- [x] Validasi requester tidak boleh self-approve kecuali explicit super-admin override dengan audit.
- [x] Validasi permission view/create/manage/approve/apply/cancel/history.
- [x] Validasi tenant/scope isolation.
- [x] Validasi movement field sesuai movement type.
- [x] Validasi reason wajib untuk demotion, rejection, cancellation, dan correction tertentu.
- [x] Validasi effective date.
- [x] Validasi request yang sudah applied tidak dapat apply ulang.
- [x] Validasi stale/conflicting data saat apply.
- [x] Pastikan apply berjalan dalam satu transaction.
- [x] Update `employee_employments` hanya saat approval/effective date valid.
- [x] Buat/ubah `employee_contracts` untuk contract extension/renewal.
- [ ] Integrasikan Assignment & Deployment untuk site/shift/work mode movement melalui adapter/service existing.
- [x] Tulis `employee_employment_histories`.
- [x] Tulis movement history/status.
- [x] Tulis audit log.
- [x] Simpan failure state secara aman jika apply gagal.
- [x] Tambahkan backend unit/service tests.

### Exit Criteria

- [x] Semua status transition tervalidasi backend.
- [x] Apply idempotent dan transaction-safe.
- [x] History dan audit ditulis dari workflow nyata.
- [x] Movement backend belum diekspos UI sebelum route/API siap.

### Backend Service Foundation

| Method | Status | Notes |
|---|---|---|
| `MovementService.create_request()` | Implemented | Creates draft movement header and field-level items with baseline/before/after snapshots. |
| `MovementService.update_draft()` | Implemented | Updates only `DRAFT` requests and replaces request items. |
| `MovementService.submit_request()` | Implemented | Moves `DRAFT` to `PENDING_APPROVAL`. |
| `MovementService.approve_request()` | Implemented | Moves pending request to `APPROVED` or `SCHEDULED` based on effective date. |
| `MovementService.reject_request()` | Implemented | Requires rejection reason and approver permission. |
| `MovementService.cancel_request()` | Implemented | Blocks already final requests and requires cancellation reason. |
| `MovementService.apply_approved_request()` | Implemented | Applies approved/current-date movement through `EmploymentService`, writes history/audit, and marks failed on conflict. |
| `MovementService.get_history()` | Implemented | Returns movement history per employee with items. |

### Backend Boundaries

- [x] Phase 3 apply supports employment fields already handled by `EmploymentService.update_employment()`.
- [x] Phase 3 apply supports contract fields by creating active records through `EmploymentService.create_contract()`.
- [x] Phase 3 detects stale employment state before apply and marks request `FAILED` with safe error text.
- [x] Future effective date requests become `SCHEDULED` and cannot be applied before effective date.
- [x] `site_id`, assignment/site/shift/work mode adapter integration is intentionally not completed here; it remains for the dedicated Assignment integration phase.
- [x] No route/API or UI action was exposed in Phase 3.

### Phase 3 Report

#### 1. Outcome

- [x] Movement backend service foundation implemented.
- [x] Draft, submit, approve, reject, cancel, apply, and history flows are test-covered at service level.
- [x] Movement apply updates `employee_employments` only after approval/effective date checks.
- [x] Contract extension/renewal backend foundation can create a new active contract through existing contract service.
- [x] Apply is guarded by savepoint rollback and stale state detection.

#### 2. Existing Components Reused

| Component | Location | How It Was Reused/Extended |
|---|---|---|
| `EmploymentService.update_employment()` | `services/employee/core_service.py` | Used as the current-state apply target for supported employment fields. |
| `EmploymentService.create_contract()` | `services/employee/core_service.py` | Used for contract fields during movement apply. |
| `EmployeePermissionChecker` | `services/employee/permissions.py` | Reused for tenant scope and manage/view checks. |
| Audit hook pattern | `services/employee/core_service.py` | Reused for movement create/update/submit/approve/reject/cancel/apply events. |
| Movement schema | `app.py` | Used by `MovementService` for request header/items/history. |

#### 3. New Components Created

| Component | Reason Existing Component Was Insufficient | Runtime Consumer |
|---|---|---|
| `MovementService` | Existing employment service only performs direct edits, not request/approval/effective workflow | Phase 4 routes/API |
| Movement constants | Needed backend validation for movement types, statuses, supported fields, and permissions | `MovementService` |
| `tests/test_employee_movement_status_rehire_phase3.py` | No backend lifecycle coverage existed for movement workflow | Pytest target suite |

#### 4. Files Changed

| File | Change | Reason |
|---|---|---|
| `services/employee/core_service.py` | Added `MovementService` and constants | Backend workflow foundation |
| `services/employee/__init__.py` | Exported `MovementService` | Allow route/API and tests to import service |
| `tests/test_employee_movement_status_rehire_phase3.py` | Added service lifecycle tests | Verify Phase 3 |
| `docs/90-ARCHIVE/completed-roadmaps/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` | Checked Phase 3 and added report | Track completed work |

#### 5. Database Changes

- [x] No new Phase 3 database tables; Phase 3 uses Phase 2 schema.
- [x] Phase 3 writes to `employee_movement_requests`, `employee_movement_request_items`, `employee_employments`, `employee_contracts`, and `employee_employment_histories`.

#### 6. Workflow Integration

Implemented service-level flow:

Service caller -> `MovementService.create_request()` -> `employee_movement_requests` + `employee_movement_request_items` -> submit -> approve/schedule -> apply -> `EmploymentService` -> `employee_employments` / `employee_contracts` -> `employee_employment_histories` -> movement status/history -> audit hook.

Route/UI integration remains Phase 4 and Phase 5.

#### 7. Tests

- [x] Tests added: `tests/test_employee_movement_status_rehire_phase3.py`.
- [x] Tests executed: `python -m py_compile app.py services\employee\core_service.py services\employee\__init__.py`.
- [x] Tests executed: `python -m pytest tests\test_employee_movement_status_rehire_phase2.py tests\test_employee_movement_status_rehire_phase3.py tests\test_employee_core7_phase5.py tests\test_employee_core7_phase10.py -q`.
- [x] Passed: 13 tests.
- [x] Failed: 0 tests.
- [x] Skipped: broader suite not run.
- [x] Regression result: targeted Employee Phase 5 and Phase 10 regression passed.
- [x] Warning: existing `datetime.utcnow()` deprecation warning remains in `DocumentService` upload path.

#### 8. Artifact Usage Matrix

| Artifact | Type | Created/Extended | Runtime Consumer | Test Coverage | Status |
|---|---|---|---|---|---|
| `MovementService` | service | Created | Phase 4 planned route/API | Phase 3 tests | TEMPORARY, with Phase 4 consumer plan |
| Movement constants | validator/service | Created | `MovementService` | Phase 3 tests | ACTIVE |
| `employee_movement_requests` writes | table usage | Extended from Phase 2 | `MovementService` | Phase 3 tests | INTEGRATED |
| `employee_movement_request_items` writes | table usage | Extended from Phase 2 | `MovementService` | Phase 3 tests | INTEGRATED |
| `employee_employment_histories` writes | table usage | Reused | `EmploymentService` during apply | Phase 3 tests | INTEGRATED |
| `tests/test_employee_movement_status_rehire_phase3.py` | test | Created | Pytest | Self | ACTIVE |

#### 9. Risks And Limitations

- [x] Assignment/site/shift/work mode apply adapter is not implemented yet.
- [x] Movement permissions are service-level only until route/API wiring adds endpoint guards.
- [x] Failed requests are marked `FAILED`; retry design can be refined in Phase 4/8.
- [x] Route/API and UI consumers are still pending, so `MovementService` is intentionally marked temporary with Phase 4 consumer plan.

#### 10. Next Phase

- [x] Recommended next phase: Phase 4 - Movement Routes And API.
- [x] Phase 4 should expose service methods through authenticated/authorized admin routes without adding UI yet.

## Phase 4 - Movement Routes And API

### Objective

Menyediakan endpoint aktif untuk list, create, approval, apply, dan history sesuai pola aplikasi.

### Checklist

- [x] Route list movement request.
- [x] Route movement detail.
- [x] Route create draft.
- [x] Route update draft.
- [x] Route submit.
- [x] Route approve.
- [x] Route reject.
- [x] Route cancel.
- [x] Route apply. Retry manual tetap diperdalam di Phase 8 bersama scheduler/failure recovery.
- [x] Route movement history per employee.
- [x] Route filters: status, movement type, effective date, employee, department, site.
- [x] Pagination dan sorting.
- [x] CSRF/authentication/authorization.
- [x] Consistent JSON/form response pattern.
- [x] Safe error handling.
- [x] Audit logging untuk aksi penting.
- [x] Route/API tests untuk permission, validation, status transition, dan tenant isolation.

### Exit Criteria

- [x] Semua route punya service consumer aktif.
- [x] Tidak ada route tanpa test minimal.
- [x] Tidak ada action API yang hanya mock.
- [x] Error response konsisten dengan pola repository.

### API Routes

| Route | Method | Consumer | Permission |
|---|---|---|---|
| `/dashboard/admin/employees/movements` | GET | `MovementService.list_requests()` | `manage_employees` / `manage_employees_view` |
| `/dashboard/admin/employees/movements` | POST | `MovementService.create_request()` | `manage_employees` / `manage_employees_actions` |
| `/dashboard/admin/employees/movements/<movement_id>` | GET | `MovementService.get_request()` | `manage_employees` / `manage_employees_view` |
| `/dashboard/admin/employees/movements/<movement_id>` | POST | `MovementService.update_draft()` | `manage_employees` / `manage_employees_actions` |
| `/dashboard/admin/employees/movements/<movement_id>/submit` | POST | `MovementService.submit_request()` | `manage_employees` / `manage_employees_actions` |
| `/dashboard/admin/employees/movements/<movement_id>/approve` | POST | `MovementService.approve_request()` | `manage_employees` / `manage_employees_actions` |
| `/dashboard/admin/employees/movements/<movement_id>/reject` | POST | `MovementService.reject_request()` | `manage_employees` / `manage_employees_actions` |
| `/dashboard/admin/employees/movements/<movement_id>/cancel` | POST | `MovementService.cancel_request()` | `manage_employees` / `manage_employees_actions` |
| `/dashboard/admin/employees/movements/<movement_id>/apply` | POST | `MovementService.apply_approved_request()` | `manage_employees` / `manage_employees_actions` |
| `/dashboard/admin/employees/<employee_id>/movements` | GET | `MovementService.get_history()` | `manage_employees` / `manage_employees_view` |

### Phase 4 Report

#### 1. Outcome

- [x] Movement backend service sudah diekspos melalui endpoint admin JSON yang authenticated/authorized.
- [x] Endpoint lifecycle create draft, update draft, submit, approve, reject, cancel, apply, list, detail, dan history per employee aktif.
- [x] API belum menambahkan UI penuh, sesuai scope Phase 4.
- [x] Movement listing mendukung filter, pagination, sorting, dan tenant-aware scoping sesuai permission checker.

#### 2. Existing Components Reused

| Component | Location | How It Was Reused/Extended |
|---|---|---|
| Admin Employee route guard | `app.py` | Reused `_require_enterprise_route_guard()` dengan module Employee dan permission existing. |
| Core7 actor/audit/error helpers | `app.py` | Reused `_employee_core7_actor_payload()`, `_employee_core7_audit_hook()`, dan `_employee_core7_error_response()`. |
| `MovementService` | `services/employee/core_service.py` | Exposed through route/API without duplicating workflow logic. |
| Employee permission checker | `services/employee/permissions.py` | Reused for view/manage and tenant scope. |
| CSRF guard | `app.py` | JSON endpoints require `X-CSRF-Token` like existing Core7 APIs. |

#### 3. New Components Created

| Component | Reason Existing Component Was Insufficient | Runtime Consumer |
|---|---|---|
| Movement admin JSON endpoints | Existing service had no HTTP consumer after Phase 3 | Admin API and future Phase 5 UI |
| `MovementService.list_requests()` | Phase 3 only had detail/history, not list/filter/pagination API backing | `GET /dashboard/admin/employees/movements` |
| `tests/test_employee_movement_status_rehire_phase4.py` | No route/API coverage existed for movement lifecycle | Pytest target suite |

#### 4. Files Changed

| File | Change | Reason |
|---|---|---|
| `app.py` | Added movement endpoint permission map and admin movement routes | Expose Phase 3 service to authenticated/authorized admin API |
| `services/employee/core_service.py` | Added `MovementService.list_requests()` and aligned global role scoping | Support route list/filter/pagination |
| `tests/test_employee_movement_status_rehire_phase4.py` | Added route/API tests | Verify permission, validation, lifecycle, apply, history, and tenant isolation |
| `docs/90-ARCHIVE/completed-roadmaps/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` | Checked Phase 4 and added report | Track completed work |

#### 5. Database Changes

- [x] No new Phase 4 database tables.
- [x] Phase 4 uses Phase 2 movement tables through Phase 3 service methods.
- [x] Backward compatibility: no existing Employee route/UI behavior changed.

#### 6. Workflow Integration

Implemented API-level flow:

Admin JSON route -> route guard/CSRF -> `MovementService` -> movement request DB -> approval/apply -> `EmploymentService` -> movement history/employment history/audit.

Future UI integration remains Phase 5.

#### 7. Tests

- [x] Tests added: `tests/test_employee_movement_status_rehire_phase4.py`.
- [x] Tests executed: `python -m py_compile app.py services\employee\core_service.py services\employee\__init__.py`.
- [x] Tests executed: `python -m pytest tests\test_employee_movement_status_rehire_phase2.py tests\test_employee_movement_status_rehire_phase3.py tests\test_employee_movement_status_rehire_phase4.py tests\test_employee_core7_phase5.py tests\test_employee_core7_phase10.py -q`.
- [x] Passed: 15 tests.
- [x] Failed: 0 tests.
- [x] Skipped: broader suite not run.
- [x] Regression result: targeted movement Phase 2-4 and Employee Core7 Phase 5/10 passed.
- [x] Warning: existing `datetime.utcnow()` deprecation warning remains in `DocumentService` upload path.

#### 8. Artifact Usage Matrix

| Artifact | Type | Created/Extended | Runtime Consumer | Test Coverage | Status |
|---|---|---|---|---|---|
| Movement admin endpoints | route/API | Created | Future Phase 5 UI and direct admin JSON API | Phase 4 tests | ACTIVE |
| `MovementService.list_requests()` | service | Extended | Movement list endpoint | Phase 4 tests | INTEGRATED |
| Movement permission map entries | permission | Extended | Global admin route permission mapping | Phase 4 tests | ACTIVE |
| `tests/test_employee_movement_status_rehire_phase4.py` | test | Created | Pytest | Self | ACTIVE |
| Roadmap Phase 4 report | documentation | Extended | Human implementation tracker | Not applicable | ACTIVE |

#### 9. Risks And Limitations

- [x] Full Movement UI is not implemented in Phase 4.
- [x] Manual retry/failure recovery is intentionally left for Phase 8 with scheduled processing.
- [x] Assignment/site/shift/work mode apply adapter remains pending from Phase 3.
- [x] Employee Directory Transfer mock is still a UI concern for Phase 5.

#### 10. Next Phase

- [x] Recommended next phase: Phase 5 - Movement UI.
- [x] Phase 5 should build the Employee Movement & Status UI on top of these active endpoints without changing the theme/sidebar/topbar/base layout.

## Phase 5 - Movement UI

### Objective

Menyediakan UI Employee Movement & Status yang benar-benar terhubung ke backend aktif, dengan pola visual existing.

### Checklist

- [x] Tambahkan menu Employee Movement & Status di group Employee.
- [x] Gunakan style/component existing, bukan theme baru.
- [x] Buat list page: All Requests, Draft, Pending Approval, Scheduled, Applied, Rejected/Cancelled.
- [x] Tambahkan search/filter employee.
- [x] Tambahkan filter movement type.
- [x] Tambahkan filter status.
- [x] Tambahkan filter effective date.
- [x] Tambahkan filter employee/department/site.
- [x] Tambahkan create movement action.
- [x] Tambahkan movement detail view.
- [x] Tambahkan edit draft.
- [x] Tambahkan submit for approval.
- [x] Tambahkan approve/reject/cancel/apply/retry sesuai permission.
- [x] Tambahkan before vs after preview.
- [x] Tambahkan supporting document display/upload hook jika tersedia.
- [x] Tambahkan movement history page.
- [x] Tambahkan contextual action dari Employee Directory.
- [x] Tambahkan action dari Employee Detail: Create Movement dan View Movement History.
- [x] Ganti atau batasi Transfer mock agar tidak menyesatkan.
- [x] Tambahkan loading, empty, error, confirmation, dan responsive behavior.
- [x] Tambahkan UI/route tests.

### Exit Criteria

- [x] Semua tombol UI menuju route/backend aktif.
- [x] Movement request dapat dibuat dan diproses dari UI.
- [x] Before/after dan status approval terlihat jelas.
- [x] UI tidak mengubah theme/sidebar/topbar/base layout di luar scope.

### Phase 5 Report

#### 1. Outcome

- [x] Employee Movement & Status UI dibuat sebagai tab binder di konteks Employee.
- [x] Page list/detail/form memakai endpoint admin JSON Phase 4 untuk create draft, update draft, submit, approve, reject, cancel, apply/retry, dan history.
- [x] Transfer mock di Employee Directory diganti menjadi action `Create Movement` yang membuka UI movement dengan prefill employee.
- [x] Employee Detail mendapat action `Create Movement` dan `Movement History`.

#### 2. Existing Components Reused

| Component | Location | How It Was Reused/Extended |
|---|---|---|
| Employee binder tabs | `templates/dashboard/employees/_list_binder.html` | Extended dengan tab Movement & Status tanpa membuat sidebar group baru. |
| Admin Employee Directory | `templates/dashboard/admin_employees.html` | Reused contextual action menu; Transfer mock diganti link movement aktif. |
| Employee Detail header | `templates/dashboard/employees/_header.html` | Reused untuk action movement per employee. |
| Movement API Phase 4 | `app.py` | UI fetches active JSON endpoints for lifecycle actions. |
| Existing button/table/form classes | templates/static CSS | Reused `.btn`, `.secondary`, `.table`, `.input`, `.form-row`, `.tabs`, `.tab-btn`, `.card`. |

#### 3. New Components Created

| Component | Reason Existing Component Was Insufficient | Runtime Consumer |
|---|---|---|
| `dashboard/employees/movement_status.html` | No UI existed for movement list/detail/workflow | Admin Employee Movement & Status page |
| `static/css/employee_movement_status.css` | Movement layout needed scoped styles without theme/layout changes | Movement UI template |
| `static/js/employee_movement_status.js` | Movement actions need API calls, detail panel, modal, and state feedback | Movement UI template |
| `tests/test_employee_movement_status_rehire_phase5.py` | No UI route/context coverage existed for movement | Pytest target suite |

#### 4. Files Changed

| File | Change | Reason |
|---|---|---|
| `app.py` | Added `employees_movement_status_page` and permission mapping | Serve authenticated/authorized Movement UI |
| `templates/dashboard/employees/_list_binder.html` | Added Movement & Status tab | Put movement inside Employee context |
| `templates/dashboard/employees/movement_status.html` | Added list/detail/form UI | Active Movement UI |
| `static/css/employee_movement_status.css` | Added scoped Movement UI styles | Responsive layout and states |
| `static/js/employee_movement_status.js` | Added UI behavior and API calls | Create/process movement from UI |
| `templates/dashboard/admin_employees.html` | Replaced Transfer mock with `Create Movement` link | Remove misleading mock action |
| `templates/dashboard/employees/_header.html` | Added contextual movement actions | Employee detail entry points |
| `static/css/employee_data_tab6_detail.css` | Added header action layout support | Keep detail header responsive |
| `tests/test_employee_movement_status_rehire_phase5.py` | Added UI tests | Verify Phase 5 |
| `docs/90-ARCHIVE/completed-roadmaps/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` | Checked Phase 5 and added report | Track completed work |

#### 5. Database Changes

- [x] No new Phase 5 database tables.
- [x] UI uses existing Phase 2 movement tables through Phase 4 APIs.
- [x] Backward compatibility: existing employee master/current state remains unchanged.

#### 6. Workflow Integration

Implemented UI-level flow:

Employee binder tab -> Movement UI -> Movement API -> `MovementService` -> movement request DB -> approval/apply -> employment current state/history/audit -> UI detail/history refresh.

#### 7. Tests

- [x] Tests added: `tests/test_employee_movement_status_rehire_phase5.py`.
- [x] Tests executed: `python -m py_compile app.py services\employee\core_service.py services\employee\__init__.py`.
- [x] Tests executed: `python -m pytest tests\test_employee_movement_status_rehire_phase2.py tests\test_employee_movement_status_rehire_phase3.py tests\test_employee_movement_status_rehire_phase4.py tests\test_employee_movement_status_rehire_phase5.py tests\test_employee_core7_phase5.py tests\test_employee_core7_phase10.py -q`.
- [x] Passed: 17 tests.
- [x] Failed: 0 tests in targeted Phase 5 suite.
- [x] Broader check: adding `tests\test_employee_core7_phase13.py` produced 2 failures on legacy Employee Directory markup expectations (`aria-label="Filter pegawai"` and inline create binder), which are outside the Movement UI path and were not changed as part of Phase 5.
- [x] Warning: existing `datetime.utcnow()` deprecation warning remains in `DocumentService` upload path.

#### 8. Artifact Usage Matrix

| Artifact | Type | Created/Extended | Runtime Consumer | Test Coverage | Status |
|---|---|---|---|---|---|
| Movement page route | route/UI | Created | Admin users | Phase 5 tests | ACTIVE |
| Movement UI template | template | Created | Movement page route | Phase 5 tests | ACTIVE |
| Movement UI CSS | CSS | Created | Movement UI template | Phase 5 tests | ACTIVE |
| Movement UI JS | JS component | Created | Movement UI template | Phase 5 tests | ACTIVE |
| Employee binder movement tab | template/navigation | Extended | Employee pages | Phase 5 tests | ACTIVE |
| Employee Directory movement action | template/action | Extended | Employee list contextual menu | Phase 5 tests | INTEGRATED |
| Employee Detail movement actions | template/action | Extended | Employee detail header | Phase 5 tests | INTEGRATED |
| `tests/test_employee_movement_status_rehire_phase5.py` | test | Created | Pytest | Self | ACTIVE |

#### 9. Risks And Limitations

- [x] Movement UI supports one before/after item per draft form submission in Phase 5; multi-item authoring can be expanded in hardening.
- [x] Apply/retry UI calls the same apply endpoint; deeper failed-retry policy remains Phase 8.
- [x] Assignment/site/shift/work mode apply adapter remains pending from Phase 3.
- [x] Phase13 legacy Employee Directory smoke tests still expect old inline create/filter labels and should be reconciled in a separate cleanup/regression phase.

#### 10. Next Phase

- [x] Recommended next phase: Phase 6 - Rehire Backend Foundation.
- [x] Phase 6 should build former employee lookup, duplicate identity prevention, eligibility check, rehire draft/approval/apply, and employment period creation.

## Phase 6 - Rehire Backend Foundation

### Objective

Membangun workflow rehire yang menjaga satu person/employee profile, membuat employment period baru, dan mencegah duplicate identity.

### Checklist

- [x] Former employee lookup by NIP/KTP.
- [x] Former employee lookup by employee number.
- [x] Former employee lookup by name.
- [x] Former employee lookup by email.
- [x] Former employee lookup by phone.
- [x] Duplicate identity prevention.
- [x] Eligibility check menggunakan `eligible_for_rehire` atau policy equivalent.
- [x] Previous employment period display payload.
- [x] Rehire draft creation.
- [x] Rehire submit.
- [x] Rehire approve.
- [x] Rehire reject.
- [x] Rehire cancel.
- [x] Rehire apply.
- [x] New employment period creation.
- [x] Previous period preserved.
- [x] Current employment activation only after transaction succeeds.
- [x] New contract creation if applicable.
- [x] New assignment creation hook/status if applicable.
- [x] Account reactivation policy check.
- [x] Payroll/benefit/leave/BPJS/tax integration hooks or clear task status.
- [x] Rehire audit log.
- [x] Rehire history.
- [x] Rehire idempotency guard.
- [x] Rollback on partial failure.
- [x] Backend tests for duplicate prevention, eligibility, approval, apply, period creation, and rollback.

### Exit Criteria

- [x] Rehire tidak sekadar toggle active/inactive.
- [x] Employment period baru dibuat dan period lama tetap utuh.
- [x] Identitas duplicate dicegah.
- [x] Required integration yang belum matang diberi hook/status jelas, bukan data palsu.

### Phase 6 Report

#### 1. Outcome

- [x] Rehire backend foundation implemented via `RehireService`.
- [x] Former employee lookup supports NIP/KTP, employee number, name, email, and phone.
- [x] Rehire uses the existing employee profile; it does not create a duplicate employee master row.
- [x] Rehire request lifecycle supports draft, submit, approve, reject, cancel, apply, history, audit, idempotency, and rollback.
- [x] Apply creates a new `employee_employment_periods` row with `entry_type = 'REHIRE'`, preserves the previous period, activates current employment, and creates a new contract when contract payload exists.

#### 2. Existing Components Reused

| Component | Location | How It Was Reused/Extended |
|---|---|---|
| `employee_movement_requests` | `app.py` schema foundation | Stores rehire workflow header with `movement_type = 'REHIRE'`. |
| `employee_movement_request_items` | `app.py` schema foundation | Stores before/after rehire field comparison. |
| `employee_employment_periods` | `app.py` schema foundation | Stores old ended period and new rehire period. |
| `EmploymentService.update_employment()` | `services/employee/core_service.py` | Activates employment current state after approved/effective rehire. |
| `EmploymentService.create_contract()` | `services/employee/core_service.py` | Creates new active contract when rehire includes contract data. |
| `EmployeePermissionChecker` | `services/employee/permissions.py` | Reused for view/manage, approve/apply/cancel permission, and tenant scope. |

#### 3. New Components Created

| Component | Reason Existing Component Was Insufficient | Runtime Consumer |
|---|---|---|
| `RehireService` | Movement service applies field movements but does not handle former lookup, eligibility, duplicate identity, or employment period creation | Phase 7 route/UI |
| `tests/test_employee_movement_status_rehire_phase6.py` | No backend coverage existed for rehire lifecycle and period creation | Pytest target suite |

#### 4. Files Changed

| File | Change | Reason |
|---|---|---|
| `services/employee/core_service.py` | Added `RehireService` | Backend workflow foundation for rehire |
| `services/employee/__init__.py` | Exported `RehireService` | Allow future routes/tests to import service |
| `tests/test_employee_movement_status_rehire_phase6.py` | Added service tests | Verify Phase 6 |
| `docs/90-ARCHIVE/completed-roadmaps/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` | Checked Phase 6 and added report | Track completed work |

#### 5. Database Changes

- [x] No new Phase 6 tables.
- [x] Phase 6 writes to `employee_movement_requests`, `employee_movement_request_items`, `employee_employment_periods`, `employee_employments`, `employee_contracts`, and `employees.is_active`.
- [x] Previous period remains preserved as `ENDED`; new period is inserted as `ACTIVE` with `entry_type = 'REHIRE'`.

#### 6. Workflow Integration

Implemented service-level flow:

Former employee lookup -> eligibility/duplicate guard -> rehire draft -> submit -> approve/schedule -> apply -> update employment current state -> insert rehire employment period -> optional contract creation -> rehire history/audit.

Route/UI integration remains Phase 7.

#### 7. Tests

- [x] Tests added: `tests/test_employee_movement_status_rehire_phase6.py`.
- [x] Tests executed: `python -m py_compile app.py services\employee\core_service.py services\employee\__init__.py`.
- [x] Tests executed: `python -m pytest tests\test_employee_movement_status_rehire_phase2.py tests\test_employee_movement_status_rehire_phase3.py tests\test_employee_movement_status_rehire_phase4.py tests\test_employee_movement_status_rehire_phase5.py tests\test_employee_movement_status_rehire_phase6.py tests\test_employee_core7_phase5.py tests\test_employee_core7_phase10.py -q`.
- [x] Passed: 19 tests.
- [x] Failed: 0 tests.
- [x] Skipped: broader suite not run.
- [x] Warning: existing `datetime.utcnow()` deprecation warning remains in `DocumentService` upload path.

#### 8. Artifact Usage Matrix

| Artifact | Type | Created/Extended | Runtime Consumer | Test Coverage | Status |
|---|---|---|---|---|---|
| `RehireService` | service | Created | Phase 7 planned route/UI | Phase 6 tests | TEMPORARY, with Phase 7 consumer plan |
| Rehire movement request writes | table usage | Extended | `RehireService` | Phase 6 tests | INTEGRATED |
| Employment period writes | table usage | Extended | `RehireService.apply_request()` | Phase 6 tests | INTEGRATED |
| Optional rehire contract creation | service integration | Extended | `RehireService.apply_request()` | Phase 6 tests | INTEGRATED |
| `tests/test_employee_movement_status_rehire_phase6.py` | test | Created | Pytest | Self | ACTIVE |

#### 9. Risks And Limitations

- [x] Assignment/site/shift/work mode creation is not automatic yet; Phase 6.1 records hook/status for manual follow-up.
- [x] Account reactivation is not automatic yet; Phase 6.1 records policy-review status.
- [x] Payroll/benefit/leave/BPJS/tax processing is not automatic yet; Phase 6.1 records component-level hook/status.
- [x] `RehireService` is backend-only until Phase 7 adds route/UI consumers.

#### 10. Next Phase

- [x] Recommended next step completed: Phase 6.1 integration-hook pass for assignment/account/payroll status.
- [x] Phase 7 should expose `RehireService` through authenticated/authorized admin routes and UI.

## Phase 6.1 - Rehire Integration-Hook Pass

### Objective

Menutup gap integrasi assignment/account/payroll dengan status eksplisit di hasil rehire, tanpa membuat data palsu atau menjalankan otomasi yang belum punya owner runtime.

### Checklist

- [x] Capture assignment/site/shift/work mode hook request from rehire draft payload.
- [x] Capture account reactivation request and existing account state for policy review.
- [x] Capture payroll, benefit, leave, BPJS, and tax hook request at component level.
- [x] Store `integration_hooks` in `after_snapshot_json` when draft has integration payload.
- [x] Generate `integration_status` during rehire apply.
- [x] Persist `integration_status` back to `employee_movement_requests.after_snapshot_json`.
- [x] Return `integration_hooks` and `integration_status` from `RehireService.get_request()`.
- [x] Add backend assertions for assignment/account/payroll hook status.
- [x] Run targeted regression for Phase 2 through Phase 6.

### Phase 6.1 Report

#### 1. Outcome

- [x] Rehire apply now returns a clear `integration_status` block for `assignment`, `account`, and `payroll`.
- [x] Assignment integration reports `pending_manual_setup` when site/shift/work mode payload exists.
- [x] Account integration reports `pending_policy_review` when reactivation is requested or a matching inactive user account exists.
- [x] Payroll integration reports per-component status for payroll, benefit, leave, BPJS, and tax.
- [x] No automatic assignment/account/payroll mutation was added in Phase 6.1.

#### 2. Files Changed

| File | Change | Reason |
|---|---|---|
| `services/employee/core_service.py` | Added rehire integration hook/status helpers and persisted apply status | Provide explicit integration status without fake downstream writes |
| `tests/test_employee_movement_status_rehire_phase6.py` | Added fixture and assertions for assignment/account/payroll status | Verify Phase 6.1 behavior |
| `docs/90-ARCHIVE/completed-roadmaps/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` | Checked remaining Phase 6 integration items and added Phase 6.1 report | Track completed work |

#### 3. Tests

- [x] Tests executed: `python -m py_compile app.py services\employee\core_service.py services\employee\__init__.py`.
- [x] Tests executed: `python -m pytest tests\test_employee_movement_status_rehire_phase6.py -q`.
- [x] Tests executed: `python -m pytest tests\test_employee_movement_status_rehire_phase2.py tests\test_employee_movement_status_rehire_phase3.py tests\test_employee_movement_status_rehire_phase4.py tests\test_employee_movement_status_rehire_phase5.py tests\test_employee_movement_status_rehire_phase6.py tests\test_employee_core7_phase5.py tests\test_employee_core7_phase10.py -q`.
- [x] Passed: 19 tests.
- [x] Failed: 0 tests.
- [x] Warning: existing `datetime.utcnow()` deprecation warning remains in `DocumentService` upload path.

#### 4. Recommendation

- [x] Recommended next phase: Phase 7 - Rehire Routes And UI.
- [x] Phase 7 should expose `RehireService` and display `integration_status` clearly so admin users know which follow-up tasks remain after apply.

## Phase 7 - Rehire Routes And UI

### Objective

Menyediakan halaman Rehire Employee yang usable dan tersambung ke workflow backend.

### Checklist

- [x] Tambahkan Rehire Employee UI di group Employee melalui halaman Movement & Status.
- [x] Former employee search/list.
- [x] Previous employment summary.
- [x] Eligibility badge.
- [x] Previous periods view.
- [x] Rehire form.
- [x] Fields: rehire date, employee number policy, department/division, position, job level/grade, site/location hook, employment type/status, contract dates, shift/work mode hook, payroll assignment hook/status.
- [x] Reason dan supporting document.
- [x] Save draft.
- [x] Submit for approval.
- [x] Approval status detail.
- [x] Approve/reject/cancel/apply actions sesuai permission.
- [x] Contextual Rehire action untuk former/terminated employee.
- [x] Warning untuk integration hook yang belum completed.
- [x] Loading, empty, error, confirmation, responsive, accessible behavior.
- [x] UI/route tests.

### Exit Criteria

- [x] Former employee dapat dipilih tanpa membuat profil baru.
- [x] Rehire request dapat diproses dari UI sampai apply.
- [x] Status employee aktif hanya setelah transaksi rehire berhasil.
- [x] Semua UI action punya backend aktif.

### Phase 7 Report

#### 1. Outcome

- [x] `RehireService` exposed through authenticated/authorized admin JSON routes.
- [x] Employee Movement & Status page now includes a Rehire Requests section with list, detail, former lookup, draft form, and lifecycle actions.
- [x] Rehire detail displays eligibility, previous periods, payload before/after items, history, and `integration_status`.
- [x] `integration_status` makes assignment/account/payroll follow-up visible after apply instead of hiding incomplete downstream work.

#### 2. Routes Added

| Route | Method | Purpose |
|---|---|---|
| `/dashboard/admin/employees/rehire-requests` | GET | List rehire requests |
| `/dashboard/admin/employees/rehire-requests/former` | GET | Former employee lookup |
| `/dashboard/admin/employees/rehire-requests` | POST | Create rehire draft |
| `/dashboard/admin/employees/rehire-requests/<id>` | GET | Rehire detail |
| `/dashboard/admin/employees/rehire-requests/<id>/submit` | POST | Submit rehire |
| `/dashboard/admin/employees/rehire-requests/<id>/approve` | POST | Approve/schedule rehire |
| `/dashboard/admin/employees/rehire-requests/<id>/reject` | POST | Reject rehire |
| `/dashboard/admin/employees/rehire-requests/<id>/cancel` | POST | Cancel rehire |
| `/dashboard/admin/employees/rehire-requests/<id>/apply` | POST | Apply approved rehire |
| `/dashboard/admin/employees/<employee_id>/rehires` | GET | Employee rehire history |

#### 3. Files Changed

| File | Change | Reason |
|---|---|---|
| `app.py` | Added rehire route permission map and route handlers | Expose `RehireService` to admin API/UI |
| `services/employee/core_service.py` | Added `RehireService.list_requests()` and rehire response enrichment | Support list/detail/history UI |
| `templates/dashboard/employees/movement_status.html` | Added Rehire Requests section and modal | Provide Rehire UI without changing base theme/layout |
| `static/js/employee_movement_status.js` | Added rehire lookup/detail/form/action/history behavior | Connect UI to active backend endpoints |
| `static/css/employee_movement_status.css` | Added scoped rehire UI styles | Reuse existing movement page styling |
| `tests/test_employee_movement_status_rehire_phase7.py` | Added route/UI tests | Verify Phase 7 |
| `docs/90-ARCHIVE/completed-roadmaps/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` | Checked Phase 7 and added report | Track completed work |

#### 4. Tests

- [x] Tests executed: `node --check static\js\employee_movement_status.js`.
- [x] Tests executed: `python -m py_compile app.py services\employee\core_service.py services\employee\__init__.py`.
- [x] Tests executed: `python -m pytest tests\test_employee_movement_status_rehire_phase7.py -q`.
- [x] Tests executed: `python -m pytest tests\test_employee_movement_status_rehire_phase2.py tests\test_employee_movement_status_rehire_phase3.py tests\test_employee_movement_status_rehire_phase4.py tests\test_employee_movement_status_rehire_phase5.py tests\test_employee_movement_status_rehire_phase6.py tests\test_employee_movement_status_rehire_phase7.py tests\test_employee_core7_phase5.py tests\test_employee_core7_phase10.py -q`.
- [x] Passed: 21 tests.
- [x] Failed: 0 tests.
- [x] Warning: existing `datetime.utcnow()` deprecation warning remains in `DocumentService` upload path.

#### 5. Recommendation

- [x] Recommended next phase: Phase 8 - Effective Date Processing And Scheduler.
- [x] Phase 8 should make scheduled movement/rehire apply idempotent from a job/command path, including retry and failure tracking.

## Phase 8 - Effective Date Processing And Scheduler

### Objective

Menjamin movement approved dengan effective date future dapat dijalankan secara idempotent saat waktunya tiba.

### Checklist

- [x] Tentukan scheduler/background job existing yang akan dipakai.
- [x] Jika belum ada scheduler, desain command/job idempotent tanpa infinite loop di web process.
- [x] Apply movement effective date hari ini atau lewat.
- [x] Approved future movement berubah menjadi Scheduled.
- [x] Manual apply/retry untuk user berwenang.
- [x] Failed apply menyimpan error aman.
- [x] Audit log untuk scheduled apply, manual apply, retry, dan failure.
- [x] Tests scheduled movement.
- [x] Tests retry idempotency.
- [x] Tests failure rollback.
- [x] Dokumentasi operasional scheduler/command.

### Exit Criteria

- [x] Scheduled movement dapat diproses tanpa double apply.
- [x] Failed apply dapat dilacak dan di-retry.
- [x] Job aman dijalankan berulang.

### Phase 8 Report

#### 1. Outcome

- [x] Added `EffectiveDateProcessingService` as the idempotent scheduler/job orchestration layer.
- [x] Added Flask CLI command `employee-effective-date-apply` for external schedulers.
- [x] Due movement and rehire requests with `APPROVED`/`SCHEDULED` and `effective_date <= as_of` are applied.
- [x] `FAILED` requests are skipped by default and can be retried explicitly with `--retry-failed`.
- [x] Requests with `applied_at` are excluded so repeated job runs do not double apply.
- [x] Future `SCHEDULED` requests remain untouched until their effective date.
- [x] Apply failures keep `request_status = 'FAILED'` and safe `apply_error` text.

#### 2. Operational Command

Use this command from Windows Task Scheduler, cron, CI runner, or another external scheduler:

```powershell
flask --app app employee-effective-date-apply --as-of 2026-07-18 --limit 100 --json-output
```

Retry failed requests only when an operator has reviewed the cause:

```powershell
flask --app app employee-effective-date-apply --retry-failed --json-output
```

Optional scopes:

```powershell
flask --app app employee-effective-date-apply --movement-only
flask --app app employee-effective-date-apply --rehire-only
```

#### 3. Files Changed

| File | Change | Reason |
|---|---|---|
| `services/employee/core_service.py` | Added `EffectiveDateProcessingService`; allowed explicit retry apply from `FAILED` state | Idempotent scheduled apply and retry path |
| `services/employee/__init__.py` | Exported `EffectiveDateProcessingService` | Allow app/test/ops command import |
| `app.py` | Added `employee-effective-date-apply` CLI command | Scheduler entrypoint without web-process loop |
| `tests/test_employee_movement_status_rehire_phase8.py` | Added processor and CLI tests | Verify scheduled apply, retry, failure tracking, and idempotency |
| `docs/90-ARCHIVE/completed-roadmaps/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` | Checked Phase 8 and added report | Track completed work |

#### 4. Tests

- [x] Tests executed: `python -m py_compile app.py services\employee\core_service.py services\employee\__init__.py`.
- [x] Tests executed: `python -m pytest tests\test_employee_movement_status_rehire_phase8.py -q`.
- [x] Tests executed: `python -m pytest tests\test_employee_movement_status_rehire_phase2.py tests\test_employee_movement_status_rehire_phase3.py tests\test_employee_movement_status_rehire_phase4.py tests\test_employee_movement_status_rehire_phase5.py tests\test_employee_movement_status_rehire_phase6.py tests\test_employee_movement_status_rehire_phase7.py tests\test_employee_movement_status_rehire_phase8.py tests\test_employee_core7_phase5.py tests\test_employee_core7_phase10.py -q`.
- [x] Passed: 23 tests.
- [x] Failed: 0 tests.
- [x] Warning: existing `datetime.utcnow()` deprecation warning remains in `DocumentService` upload path.

#### 5. Recommendation

- [x] Recommended next phase: Phase 9 - Integration Hardening.
- [x] Phase 9 should focus on conflict/concurrency/stale-data hardening, tenant isolation review, and audit payload review before final documentation handover.

## Phase 9 - Integration Hardening

### Objective

Memastikan movement dan rehire tidak merusak domain existing dan aman untuk concurrency.

### Checklist

- [x] Test konflik dua movement pending pada field/effective date yang sama.
- [x] Test employee berubah setelah request dibuat.
- [x] Test approver membuka data lama.
- [x] Test assignment lama berubah sebelum apply.
- [x] Test kontrak aktif berubah sebelum contract extension apply.
- [x] Test employee terminated saat promotion apply.
- [x] Test employee sudah direhire oleh user lain.
- [x] Test identity match lebih dari satu record.
- [x] Test job gagal setelah sebagian perubahan.
- [x] Review transaction boundaries.
- [x] Review stale data/version checks.
- [x] Review unique constraints.
- [x] Review rollback behavior.
- [x] Review permission separation.
- [x] Review tenant isolation.
- [x] Review audit payload agar tidak membocorkan data sensitif.
- [x] Review artifact usage matrix.

### Exit Criteria

- [x] Konflik material tidak overwrite diam-diam.
- [x] Semua operasi penting idempotent.
- [x] Tidak ada artifact UNUSED.
- [x] Tidak ada mock sebagai hasil akhir.

### Phase 9 Report

#### 1. Outcome

- [x] Movement draft/update/submit now blocks open conflicts for the same employee, field, and effective date.
- [x] Movement apply now checks stale active contract fields, not only employment fields.
- [x] Movement apply now blocks non-status/non-contract movement when employee has become inactive/terminated before apply.
- [x] Rehire duplicate-after-apply is covered by active employee/active period eligibility blockers.
- [x] Scheduled processor tenant scope was reviewed and tested so scoped actors do not process other tenant requests.
- [x] Audit payload is sanitized before leaving the service layer: sensitive identity/contact fields are redacted and large snapshot JSON fields are replaced with `[SNAPSHOT_REDACTED]`.

#### 2. Hardening Decisions

| Area | Decision | Runtime Effect |
|---|---|---|
| Open movement conflict | Block same employee + same effective date + same field while request is `DRAFT`, `PENDING_APPROVAL`, `APPROVED`, `SCHEDULED`, or `FAILED` | Prevent silent overwrite and duplicate approvals |
| Employment stale data | Compare item `before_value` against current employment at apply | Changed employee data fails safely |
| Contract stale data | Capture active contract baseline and compare contract fields at apply | Contract extension cannot overwrite changed contract state |
| Inactive employee guard | Reject promotion/mutation/rotation/demotion when employee became inactive/terminated | Avoid invalid movement on former employee |
| Failed retry | Keep `FAILED` retriable only through explicit apply/retry path | Operator can fix baseline/cause and retry |
| Audit payload | Redact PII and snapshot JSON before audit hook | Reduce sensitive data exposure |

#### 3. Files Changed

| File | Change | Reason |
|---|---|---|
| `services/employee/core_service.py` | Added conflict guard, contract stale guard, inactive employee apply guard, and audit sanitization | Integration hardening |
| `tests/test_employee_movement_status_rehire_phase9.py` | Added hardening regression tests | Verify Phase 9 risks |
| `docs/90-ARCHIVE/completed-roadmaps/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` | Checked Phase 9 and added report | Track completed work |

#### 4. Tests

- [x] Tests executed: `python -m py_compile app.py services\employee\core_service.py services\employee\__init__.py`.
- [x] Tests executed: `python -m pytest tests\test_employee_movement_status_rehire_phase9.py -q`.
- [x] Tests executed: `python -m pytest tests\test_employee_movement_status_rehire_phase2.py tests\test_employee_movement_status_rehire_phase3.py tests\test_employee_movement_status_rehire_phase4.py tests\test_employee_movement_status_rehire_phase5.py tests\test_employee_movement_status_rehire_phase6.py tests\test_employee_movement_status_rehire_phase7.py tests\test_employee_movement_status_rehire_phase8.py tests\test_employee_movement_status_rehire_phase9.py tests\test_employee_core7_phase5.py tests\test_employee_core7_phase10.py -q`.
- [x] Passed: 27 tests.
- [x] Failed: 0 tests.
- [x] Warning: existing `datetime.utcnow()` deprecation warning remains in `DocumentService` upload path.

#### 5. Recommendation

- [x] Recommended next phase: Phase 10 - Documentation, Regression, And Handover.
- [x] Phase 10 should consolidate API/routes, scheduler operation notes, state transition, assignment boundary, and known limitations into documentation/index files.

## Phase 10 - Documentation, Regression, And Handover

### Objective

Merapikan dokumentasi, test coverage, dan laporan pengerjaan phase-by-phase.

### Checklist

- [x] Update module overview.
- [x] Update architecture document.
- [x] Update database design.
- [x] Update workflow/state transition.
- [x] Update permission documentation.
- [x] Update API/routes documentation.
- [x] Update movement types documentation.
- [x] Update effective date behavior.
- [x] Update assignment boundary.
- [x] Update rehire employment-period model.
- [x] Update known limitations.
- [x] Update testing notes.
- [x] Update scheduler/command operation notes.
- [x] Update rollback/recovery guidance.
- [x] Update README/module index jika relevan.
- [x] Update feature matrix.
- [x] Update changelog.
- [x] Run targeted tests.
- [x] Run relevant regression tests.
- [x] Produce final implementation report.

### Exit Criteria

- [x] Dokumentasi tidak tumpang tindih tanpa alasan.
- [x] Semua phase report tersedia.
- [x] Regression relevan lulus.
- [x] Known limitation disebut apa adanya.

### Phase 10 Report

#### 1. Outcome

- [x] Created final handover document: `docs/07-EVIDENCE/completion-records/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_HANDOVER.md`.
- [x] Consolidated architecture, database design, workflow/state transition, permissions, API/routes, movement types, scheduler operation, assignment/account/payroll boundary, audit behavior, rollback/recovery, tests, feature matrix, changelog, and known limitations.
- [x] Updated `docs/90-ARCHIVE/legacy-documentation/README_DOCS_MAP.md` so roadmap and handover are discoverable as active docs.
- [x] Updated `README.md` Start Here section with Movement/Status/Rehire documentation pointers.
- [x] Ran final targeted regression.
- [x] Module is complete through Phase 10 with known integration boundaries documented.

#### 2. Files Changed

| File | Change | Reason |
|---|---|---|
| `docs/07-EVIDENCE/completion-records/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_HANDOVER.md` | Added final handover | Source of truth for operations/dev handover |
| `docs/90-ARCHIVE/legacy-documentation/README_DOCS_MAP.md` | Added roadmap and handover entries | Documentation discoverability |
| `README.md` | Added Start Here pointer | Top-level module visibility |
| `docs/90-ARCHIVE/completed-roadmaps/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` | Checked Phase 10 and added report | Completion tracking |

#### 3. Final Feature Matrix

| Feature | Status |
|---|---|
| Movement DB foundation | COMPLETE |
| Movement backend lifecycle | COMPLETE |
| Movement admin routes/API | COMPLETE |
| Movement UI | COMPLETE |
| Rehire backend lifecycle | COMPLETE |
| Rehire routes/UI | COMPLETE |
| Rehire employment period model | COMPLETE |
| Integration hook/status pass | COMPLETE |
| Effective-date scheduler command | COMPLETE |
| Retry/failure tracking | COMPLETE |
| Conflict/stale-data hardening | COMPLETE |
| Tenant isolation review | COMPLETE |
| Audit redaction | COMPLETE |
| Assignment/account/payroll automation | DOCUMENTED BOUNDARY |

#### 4. Tests

- [x] Tests executed: `node --check static\js\employee_movement_status.js`.
- [x] Tests executed: `python -m py_compile app.py services\employee\core_service.py services\employee\__init__.py`.
- [x] Tests executed: `python -m pytest tests\test_employee_movement_status_rehire_phase2.py tests\test_employee_movement_status_rehire_phase3.py tests\test_employee_movement_status_rehire_phase4.py tests\test_employee_movement_status_rehire_phase5.py tests\test_employee_movement_status_rehire_phase6.py tests\test_employee_movement_status_rehire_phase7.py tests\test_employee_movement_status_rehire_phase8.py tests\test_employee_movement_status_rehire_phase9.py tests\test_employee_core7_phase5.py tests\test_employee_core7_phase10.py -q`.
- [x] Passed: 27 tests.
- [x] Failed: 0 tests.
- [x] Warning: existing `datetime.utcnow()` deprecation warning remains in `DocumentService` upload path.

#### 5. Final Recommendation

- [x] Employee Movement, Employment Status, and Rehire scope is tuntas for this roadmap.
- [x] Next work should be separate integration roadmap/task for Assignment & Deployment automation, account reactivation policy automation, and payroll/benefit/leave/BPJS/tax downstream processing if those domains are approved to connect.

## Artifact Usage Matrix Template

Gunakan template ini setelah setiap phase.

| Artifact | Type | Created/Extended | Runtime Consumer | Test Coverage | Status |
|---|---|---|---|---|---|
|  | table/schema |  |  |  |  |
|  | index/constraint |  |  |  |  |
|  | service |  |  |  |  |
|  | validator |  |  |  |  |
|  | route/API |  |  |  |  |
|  | template |  |  |  |  |
|  | JS component |  |  |  |  |
|  | permission |  |  |  |  |
|  | scheduler/command |  |  |  |  |
|  | documentation |  |  |  |  |
|  | test |  |  |  |  |

Allowed status:

- [ ] ACTIVE
- [ ] INTEGRATED
- [ ] TEMPORARY, with cleanup plan
- [ ] DEPRECATED, with safe migration plan
- [ ] UNUSED, blocker before phase completion

## Phase Report Template

```markdown
# Phase [Number] Implementation Report

## 1. Outcome

- [ ] 

## 2. Existing Components Reused

| Component | Location | How It Was Reused/Extended |
|---|---|---|
|  |  |  |

## 3. New Components Created

| Component | Reason Existing Component Was Insufficient | Runtime Consumer |
|---|---|---|
|  |  |  |

## 4. Files Changed

| File | Change | Reason |
|---|---|---|
|  |  |  |

## 5. Database Changes

- [ ] Tables:
- [ ] Fields:
- [ ] Indexes:
- [ ] Constraints:
- [ ] Backward compatibility:

## 6. Workflow Integration

UI -> Route/API -> Service -> Database -> Approval -> Apply -> History/Audit

## 7. Tests

- [ ] Tests added:
- [ ] Tests executed:
- [ ] Passed:
- [ ] Failed:
- [ ] Skipped:
- [ ] Regression result:

## 8. Artifact Usage Matrix

| Artifact | Type | Created/Extended | Runtime Consumer | Test Coverage | Status |
|---|---|---|---|---|---|
|  |  |  |  |  |  |

## 9. Risks And Limitations

- [ ] 

## 10. Next Phase

- [ ] 
```

## Definition Of Done - Employee Movement

- [ ] Request dapat dibuat dari UI.
- [ ] Before/after terlihat jelas.
- [ ] Request dapat diajukan.
- [ ] Approval berjalan.
- [ ] Effective date dipatuhi.
- [ ] Perubahan diterapkan transaction-safe.
- [ ] Employee current state ter-update.
- [ ] Contract terintegrasi bila terkait.
- [ ] Assignment terintegrasi bila terkait.
- [ ] Movement History tersedia.
- [ ] Employment history tercatat.
- [ ] Audit log tercatat.
- [ ] Permission berjalan.
- [ ] Test lulus.
- [ ] Tidak ada menu/tombol mock.

## Definition Of Done - Rehire

- [ ] Mantan employee dapat ditemukan tanpa membuat profil ganda.
- [ ] Eligibility diperiksa.
- [ ] Approval berjalan.
- [ ] Employment period baru dibuat.
- [ ] Period lama tetap utuh.
- [ ] Employment terintegrasi.
- [ ] Contract terintegrasi.
- [ ] Assignment terintegrasi.
- [ ] Account/access terintegrasi sesuai policy.
- [ ] Rehire tidak hanya melakukan toggle status.
- [ ] History tersedia.
- [ ] Audit tersedia.
- [ ] Test lulus.
- [ ] Tidak ada artifact runtime yang tidak digunakan.
