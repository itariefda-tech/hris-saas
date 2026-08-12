---
title: "Operational Workflow Continuity Audit Roadmap"
document_type: archive
status: SUPERSEDED
superseded_by: docs/08-REFERENCE/ui-ux/UI_UX_DEFAULT_ADMIN_DASHBOARD_RULES.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Operational Workflow Continuity Audit Roadmap

Status: draft audit baseline.

## Scope

Dokumen ini fokus pada workflow operasional biasa agar alur HRIS SaaS tidak terputus:

```text
Daftar tenant
  -> approve/convert tenant
  -> tenant ready
  -> PIC HR login
  -> tenant/admin setup
  -> policy attendance/payroll
  -> role/user
  -> employee
  -> assignment
  -> employee login
  -> attendance checkin/checkout
  -> payroll generate/list/approve
  -> reports
```

Dokumen ini sengaja tidak membahas security application hardening, threat model, API leak, atau route protection sebagai topik utama. Security hanya boleh disebut bila langsung memutus workflow.

## Audit Baseline

Audit ini memakai hasil pengecekan manual dan smoke runtime pada DB sementara, bukan `presensi.db` production/dev utama.

Hasil yang sudah berjalan:

- [x] Public tenant registration dapat submit request.
- [x] Tenant request tersimpan sebagai `pending_review`.
- [x] Platform Owner approve+convert membuat tenant.
- [x] Tenant masuk state `ready`.
- [x] PIC awal tenant dibuat sebagai `hr_superadmin`.
- [x] Tenant console terbuka.
- [x] Admin operational dashboard terbuka.
- [x] Role permission route dapat menyimpan perubahan.
- [x] Attendance/payroll policy dapat dibuat.
- [x] Employee create route dapat membuat row employee.
- [x] Reports page terbuka.
- [x] Basic attendance report endpoint berjalan.

Hasil yang pernah memutus workflow dan sudah ditutup oleh phase implementasi:

- [x] Employee yang dibuat dari admin route belum otomatis siap dipakai untuk attendance.
- [x] Employee create belum otomatis membuat user login employee.
- [x] Employee create belum otomatis membuat assignment aktif ke default site/scope tenant.
- [x] Attendance checkin dapat berhenti dengan pesan `Belum ada penempatan aktif. Hubungi admin.`
- [x] Assignment status masih rawan tidak konsisten antara `active` dan `ACTIVE`.
- [x] Assignment tenant context bisa kosong bila dibuat lewat helper lama tanpa tenant propagation.
- [x] Single branch tenant tidak memiliki `client` row, sehingga flow yang masih mengharapkan `client_id` bisa putus.
- [x] Payroll endpoint masih dapat tertahan oleh legacy add-on gate walaupun package/module SaaS `payroll` sudah enabled.
- [x] Belum ada satu automated test yang membuktikan full chain tenant registration sampai payroll/report dalam satu skenario.

Initial audit baseline output record:

- Date: 2026-06-24.
- Files created:
  - `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/71-operational-workflow-continuity-audit-roadmap.md`
- Files updated:
  - `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/README_WORKFORCE.md`
- Scope captured:
  - Workflow continuity audit from tenant registration through payroll and reports.
  - Excludes application security hardening as a primary topic.
  - Captures suspected interruption causes: mock/demo residue, mixed domain model, backend endpoint spread, and orphan data.
- Runtime smoke baseline captured:
  - Registration, approve+convert, tenant ready, PIC user, tenant/admin dashboard, role route, policy route, employee row creation, and reports page were observed as working.
  - Attendance was observed to stop when no active assignment existed.
  - Payroll was observed as the next likely interruption because legacy add-on gating did not fully align with SaaS module state.
- Follow-up created:
  - Phase roadmap from Phase 0 to Phase 10.
  - Priority order: Phase 4 employee-to-assignment, Phase 6 payroll continuity, Phase 9 one true E2E smoke test.

## Domain Boundary Decision

### Single Branch

Single branch adalah HRIS tenant murni:

```text
Tenant -> Default Site -> Employee
```

Single branch tidak wajib memiliki `client` row. Semua flow single branch harus bisa berjalan dengan tenant/site scope.

Checklist:

- [x] Pastikan policy single branch memakai tenant/global atau site scope.
- [x] Pastikan employee single branch dapat dibuat tanpa `client_id`.
- [x] Pastikan assignment single branch dapat aktif dengan `tenant_id` + `site_id`.
- [x] Pastikan payroll single branch dapat menghitung employee tanpa `client_id`.
- [x] Pastikan report single branch bisa filter tenant/site tanpa client.

### Multi Branch

Multi branch adalah HRIS tenant dengan cabang/site:

```text
Tenant -> Branch/Site -> Employee
```

Checklist:

- [x] Pastikan provisioning multi branch membuat hierarchy yang cukup untuk policy, assignment, attendance, payroll, dan report.
- [x] Pastikan branch/site admin flow tidak membutuhkan client outsourcing.
- [x] Pastikan payroll dan report tetap bisa scope by branch/site.

### Outsource

Outsource memakai client/project/site:

```text
Tenant -> Client Organization -> Project/Branch -> Site -> Employee
```

Checklist:

- [x] Pastikan flow client/site/assignment tetap berjalan untuk outsourcing.
- [x] Pastikan tenant setup tidak memaksa single branch masuk ke model client outsourcing.
- [x] Pastikan UI/copy membedakan single branch HRIS dengan outsource client operation.

## Suspected Root Causes

### Mixed domain model

Ada lebih dari satu domain shape:

- tenant-only HRIS;
- tenant + site HRIS;
- tenant + branch/site HRIS;
- tenant + client/project/site outsourcing;
- legacy client-centric flow.

Risiko:

- [x] Route lama mengharapkan `client_id` padahal tenant single branch tidak punya client.
- [x] Helper lama membuat assignment tanpa tenant context.
- [x] Payroll/report lama mengandalkan client package/add-on, bukan tenant module package.

### Mock/demo facility residue

Beberapa fasilitas masih bersifat foundation/demo:

- temporary password `trial1234`;
- demo-ready tenant provisioning;
- manual email delivery;
- legacy owner/global add-on toggle;
- trial/foundation billing;
- test/demo helper creating users/assignments separately.

Risiko:

- [x] Demo helper membuat alur tampak selesai, tetapi UI normal belum membuat semua dependensi operasional.
- [x] Tenant ready tidak berarti employee ready untuk attendance.
- [x] Package module enabled tidak selalu berarti endpoint legacy membaca module yang sama.

### Backend endpoint chaos

Ada banyak permukaan endpoint:

- public tenant registration;
- platform tenant request/onboarding;
- tenant console;
- admin blueprint `/dashboard/admin`;
- client dashboard `/client`;
- employee dashboard;
- API attendance;
- API payroll;
- API reports;
- legacy owner/global add-on endpoints.

Risiko:

- [x] User berpindah domain surface dan alur terputus.
- [x] Ada endpoint yang memakai model SaaS baru.
- [x] Ada endpoint yang masih memakai model legacy client/add-on.
- [x] Ada endpoint yang mengembalikan redirect/HTML saat frontend mengharapkan JSON.

### Orphan data

Orphan atau incomplete link yang harus diaudit:

- [x] Employee ada, tetapi tidak ada user login.
- [x] User employee ada, tetapi tidak ada assignment aktif.
- [x] Assignment ada, tetapi `tenant_id` kosong.
- [x] Assignment ada, tetapi status bukan format yang dibaca attendance.
- [x] Site ada, tetapi tidak punya policy efektif.
- [x] Policy ada, tetapi scope tidak sesuai organization type.
- [x] Payroll profile tidak ada saat payroll generate.
- [x] Payroll record ada, tetapi tidak muncul di list/report karena scope mismatch.

Root-cause closure note:

- [x] Mixed domain, demo residue, endpoint spread, and orphan-data risks above are now covered by Phase 1-10 readiness surfaces, repair helpers, tenant-aware scope fixes, and E2E regression tests.

## Phase 0 - Workflow Inventory And Truth Table

Goal: memetakan alur nyata yang harus dijamin, tanpa langsung refactor.

Checklist:

- [x] Buat truth table untuk organization type: single branch, multi branch, outsourcing.
- [x] Daftar semua route yang dipakai workflow operasional normal.
- [x] Tandai route source: public, platform, tenant console, admin blueprint, client dashboard, employee dashboard, API.
- [x] Tandai dependency data setiap step: tenant, site, client, user, employee, assignment, policy, attendance, payroll.
- [x] Pisahkan route production workflow dari route demo/helper/legacy.
- [x] Catat expected redirect/JSON response tiap endpoint.

Deliverables:

- [x] `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/72-operational-workflow-route-map.md`
- [x] Tabel `workflow_step -> endpoint -> required_data -> output_data -> next_step`

Exit criteria:

- [x] Alur single branch dari tenant registration sampai report punya satu route chain yang jelas.
- [x] Alur multi branch punya route chain yang jelas.
- [x] Alur outsource punya route chain yang jelas.

Phase 0 completion note:

- [x] Phase 0 selesai sebagai audit/map, bukan sebagai bukti workflow runtime sudah lulus.
- [x] Item yang menunggu phase berikutnya dicatat sebagai alarm di `72-operational-workflow-route-map.md`.

Phase 0 output record:

- Date: 2026-06-24.
- Files created:
  - `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/72-operational-workflow-route-map.md`
- Files updated:
  - `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/71-operational-workflow-continuity-audit-roadmap.md`
  - `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/README_WORKFORCE.md`
- Deliverables completed:
  - Organization type truth table for `single_branch`, `multi_branch`, and `outsourcing`.
  - Normal route chain from tenant registration to reports.
  - Route source mapping: Public, Platform, Tenant Console, Admin Blueprint, Client Dashboard, Employee Dashboard, API, legacy/demo/helper.
  - Production workflow route list separated from compatibility/legacy routes.
  - Data dependency map for tenant, subscription, module, site, client, user, employee, assignment, policy, attendance, and payroll.
  - Expected response contract for HTML form routes, JSON APIs, and report/export responses.
- Alarm memory created:
  - Employee create must not leave employee without login/assignment path.
  - Assignment helper must normalize status and tenant context.
  - Payroll enablement must align with SaaS `tenant_modules.payroll`.
  - Payroll API should return JSON errors when called by frontend.
  - Single branch must remain tenant/site based, not forced into client outsourcing model.
  - Multi branch and outsource full workflow still need runtime proof.
- Verification:
  - Documentation diff reviewed.
  - No runtime application code was changed in Phase 0.
- Next recommended implementation from Phase 0:
  - Start with Phase 4 because it was the first proven hard stop before attendance.

Alarm memory:

- [x] Phase 4 wajib menyelesaikan employee create -> user/login -> active assignment agar attendance tidak berhenti.
- [x] Phase 4 wajib menyelesaikan assignment status normalization dan tenant context propagation.
- [x] Phase 6 wajib menyelaraskan payroll endpoint dengan SaaS module `tenant_modules.payroll`, bukan hanya legacy add-on.
- [x] Phase 6 wajib memastikan payroll API mengembalikan JSON untuk blocker frontend.
- [x] Phase 2/7 wajib memastikan single branch tetap tenant/site based dan tidak dipaksa memakai `client_id`.
- [x] Phase 9 wajib membuat automated end-to-end smoke test dari tenant registration sampai payroll/report.

## Phase 1 - Tenant Ready Must Mean Operationally Ready

Goal: tenant `ready` tidak hanya demo-ready, tetapi punya minimum data untuk mulai operasional.

Checklist:

- [x] Definisikan minimum operational readiness per organization type.
- [x] Single branch: tenant ready harus punya default site aktif.
- [x] Single branch: default site harus bisa dipakai policy, employee, assignment, attendance, payroll.
- [x] Multi branch: tenant ready harus punya branch/site baseline.
- [x] Outsource: tenant ready harus punya client/project/site baseline bila dipilih sebagai outsource.
- [x] Tambahkan readiness diagnostics yang menampilkan missing step, bukan hanya `ready`.
- [x] Tambahkan UI status "Belum lengkap" untuk policy/user/employee/assignment bila belum ada.

Potential fixes:

- [x] Tambahkan helper `_tenant_operational_readiness(tenant_id)`.
- [x] Tambahkan checklist di Tenant Console atau Admin Dashboard.
- [x] Pastikan onboarding detail menampilkan next action setelah PIC login.

Exit criteria:

- [x] Tenant baru bisa diarahkan ke langkah berikutnya tanpa menebak menu.
- [x] Tidak ada tenant `ready` yang tidak punya site baseline tanpa readiness blocker.

Phase 1 implementation note:

- [x] Added `_tenant_operational_readiness(tenant_id)` as a tenant-level readiness snapshot built from Phase 8 scanner data and tenant modules/sites.
- [x] Tenant Console and Onboarding Status now show an Operational Readiness checklist with next action links.
- [x] Admin Overview now shows a compact Operational Readiness panel for tenant sessions.
- [x] Added `POST /tenant/onboarding/repair` to run the idempotent repair orchestration from the readiness surface.
- [x] Runtime coverage confirms readiness panels render and repair action clears orphan blockers.
- [x] Multi branch readiness baseline has runtime proof via provisioning default site plus admin-created branch/site.
- [x] Outsource readiness baseline has runtime proof via provisioning client/project/site baseline.

## Phase 2 - Policy Setup Continuity

Goal: policy attendance/payroll bisa dibuat sesuai domain tanpa salah scope.

Checklist:

- [x] Single branch policy default ke tenant/global atau default site, bukan client.
- [x] Multi branch policy mendukung site/branch sesuai hierarchy.
- [x] Outsource policy tetap mendukung client/site.
- [x] Normalisasi date input policy di admin blueprint.
- [x] Normalisasi date input policy di client dashboard.
- [x] Pastikan policy yang dibuat bisa ditemukan oleh `_resolve_attendance_policy` untuk single branch.
- [x] Pastikan payroll scheme dan payroll schedule tersimpan dan dipakai payroll pada single branch E2E.
- [x] Tambahkan empty state bila policy belum ada sebelum employee mulai attendance.

Potential fixes:

- [x] Audit `_normalize_admin_policy_scope_for_user`.
- [x] Audit `_admin_policy_context_for_user`.
- [x] Audit `_resolve_attendance_policy`.
- [x] Tambahkan test policy single branch -> attendance policy resolution.

Exit criteria:

- [x] Policy single branch yang dibuat dari admin UI dipakai oleh attendance.
- [x] Payroll schedule dari policy muncul di payroll calculation untuk single branch.

Phase 2 partial verification note:

- [x] Single branch policy continuity is covered by `tests/test_operational_workflow_continuity.py`: admin policy create uses `GLOBAL` tenant scope, attendance proof/checkin resolves the policy, and payroll generation completes for the same employee period.
- [x] Multi branch site policy is covered by `test_multi_branch_site_selected_employee_workflow_reaches_report`: admin creates a `SITE` policy for the selected branch/site, employee attendance resolves it, then payroll and reports stay scoped to that site.
- [x] Outsource client/site policy is covered by `test_outsource_client_site_employee_workflow_reaches_report`: client policy resolves for the assigned site, then attendance, payroll, and reports stay scoped by client/site.
- [x] Admin policy create/update now normalizes backend date input, validates end date ordering, and keeps single branch forced to tenant `GLOBAL` scope without `client_id`.
- [x] Policy page now shows active/scheduled/ended state and an empty readiness banner before attendance starts.
- [x] Client dashboard policy create/update now uses the same backend date normalization and is covered by outsource site policy regression.

## Phase 3 - Role And User Setup Continuity

Goal: PIC HR bisa membuat role/user kerja harian tanpa keluar dari flow.

Checklist:

- [x] Pastikan default role tenant cukup untuk employee management, attendance, payroll, report.
- [x] Pastikan role permission UI menyimpan permission yang benar untuk workflow biasa.
- [x] Pastikan user admin baru mendapat `tenant_id`.
- [x] Pastikan user admin single branch tidak membutuhkan `client_id`.
- [x] Pastikan user employee bisa dibuat dari employee flow atau signup flow yang jelas.
- [x] Pastikan `must_change_password` tidak memblokir flow tanpa instruksi UI.

Potential fixes:

- [x] Tambahkan tenant propagation di `_create_user` calls dari admin settings.
- [x] Tambahkan "Create login" setelah employee dibuat.
- [x] Tambahkan repair helper untuk employee tanpa user.

Exit criteria:

- [x] PIC HR dapat membuat admin/operator dan employee login dalam UI normal.
- [x] Tidak ada user operasional baru tanpa tenant context.

Phase 3 implementation note:

- [x] Admin Settings user create now assigns `tenant_id`, leaves `client_id` empty for single branch, and marks `must_change_password` with explicit first-login copy.
- [x] Admin Settings user list/action scope is tenant-bound so PIC HR does not see or mutate admin users from another tenant.
- [x] Role permission UI now reads/writes tenant role policy overlays instead of mutating global role permissions for SaaS tenants.
- [x] Tenant default role provisioning now grants the normal workflow permissions needed for employee management, policies, attendance, payroll, and reports.
- [x] Regression coverage confirms tenant-aware admin/operator creation and tenant-scoped role permission persistence.

## Phase 4 - Employee To Assignment Continuity

Goal: employee yang dibuat admin bisa langsung lanjut ke attendance.

Checklist:

- [x] Employee create harus menawarkan/membuat assignment ke default site.
- [x] Assignment create harus mengisi `tenant_id`.
- [x] Assignment status harus dinormalisasi ke satu enum yang dibaca semua helper.
- [x] `_get_active_assignment` harus menerima data legacy secara aman bila perlu.
- [x] Employee row dan user row harus tersambung.
- [x] Pending assignment flow harus jelas bila employee login dibuat belakangan.
- [x] UI harus menampilkan employee "Belum ada assignment" dengan action fix.

Potential fixes:

- [x] Normalisasi status assignment di `_create_assignment_with_conn`.
- [x] Tambahkan tenant_id insert/update di assignment helper.
- [x] Saat admin create employee untuk single branch, otomatis buat user + active assignment jika default site tersedia.
- [x] Atau buat step eksplisit "Aktifkan employee" yang membuat user + assignment.
- [x] Tambahkan repair command/helper untuk employee orphan.

Exit criteria:

- [x] Employee baru bisa login dan checkin setelah dibuat/diaktifkan.
- [x] Tidak ada checkin gagal karena assignment status casing.
- [x] Tidak ada assignment baru dengan `tenant_id` kosong untuk tenant user.

Phase 4 implementation note:

- [x] Admin employee create now auto-creates employee login and active assignment when a single/default active site can be resolved.
- [x] Assignment insert/update propagates `tenant_id`, `client_id`, `site_id`, and normalized `ACTIVE`/`ENDED` status.
- [x] Active-assignment reads tolerate legacy lowercase/empty status through uppercase normalization.
- [x] Smoke runtime validated: policy create -> admin employee create -> employee login row -> tenant assignment -> checkin -> checkout.
- [x] Multi-branch runtime validated: selected branch/site -> site policy -> employee create with site -> active assignment -> attendance -> payroll -> attendance/summary report.
- [x] Outsource runtime validated: client/site baseline -> client policy -> employee create with site -> client-aware assignment -> attendance -> payroll -> attendance/summary report.

Phase 4 output record:

- Date: 2026-06-24.
- Files changed:
  - `app.py`
  - `tests/test_workforce_saas_phase2_3_baseline.py`
  - `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/71-operational-workflow-continuity-audit-roadmap.md`
  - `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/72-operational-workflow-route-map.md`
- Runtime smoke result:
  - `policy create`: passed.
  - `admin employee create`: passed.
  - `employee row active scoped`: passed.
  - `employee login created`: passed.
  - `active assignment created with tenant`: passed.
  - `employee checkin after admin create`: passed.
  - `employee checkout after admin create`: passed.
- Compile verification:
  - `python3 -m py_compile app.py tests/test_workforce_saas_phase2_3_baseline.py`: passed.
- Test coverage update:
  - `test_single_branch_admin_can_create_employee` now asserts employee row, employee login user, tenant-aware active assignment, and `_get_active_assignment`.
- Operational impact:
  - New single/default-site tenant employee creation no longer stops before attendance because login and active assignment are created automatically when safe.
  - Multi-site tenants now require explicit site selection during employee creation when more than one active site exists.
- Next recommended implementation:
  - Continue to Phase 6 Payroll Continuity because attendance path is now unblocked and payroll remains the next observed workflow break.

Phase 4 remaining alarm:

- [x] Multi-site tenants now have explicit UI selection for assignment if no single default site can be safely inferred.
- [x] Orphan repair helper is still needed for existing employee rows created before this fix.
- [x] Employee list UI should show attendance-readiness status and action when assignment/user is missing.
- [x] Existing employee/login/assignment gaps can be repaired from readiness/admin surfaces via idempotent repair helper.

## Phase 5 - Attendance Continuity

Goal: checkin/checkout berjalan dari employee biasa tanpa setup tersembunyi.

Checklist:

- [x] Employee dashboard menampilkan alasan jika belum bisa attendance: no policy, no assignment, no site coordinate, no method.
- [x] Attendance proof/checkin/checkout bekerja untuk default single branch site.
- [x] GPS policy fallback jelas untuk default site.
- [x] Attendance record menyimpan employee, site, tenant, policy snapshot.
- [x] Checkout memakai record checkin yang sama dan tidak membuat state ambigu.
- [x] Attendance summary dan today endpoint membaca data tenant/site dengan benar.

Potential fixes:

- [x] Tambahkan preflight endpoint/payload untuk attendance readiness.
- [x] Tambahkan `tenant_id` ke attendance record bila belum konsisten.
- [x] Tambahkan test employee login -> proof -> checkin -> checkout.

Exit criteria:

- [x] Employee tenant baru bisa checkin/checkout setelah assignment aktif.
- [x] Admin bisa melihat attendance record tenant baru.

Phase 5 partial verification note:

- [x] Single branch E2E covers employee login -> attendance proof -> checkin -> checkout after admin employee activation.
- [x] Multi branch E2E covers employee login -> attendance proof -> checkin -> checkout after admin selects the target site during employee create.
- [x] Outsource E2E covers employee login -> attendance proof -> checkin -> checkout after admin selects the client-linked site during employee create.
- [x] Added `GET /api/attendance/readiness` so employee UI can fetch blocker reasons before proof/checkin.
- [x] Attendance proof now returns the same readiness payload and blocks with structured readiness data when setup is incomplete.
- [x] `/api/attendance/today` now includes readiness context alongside today's records.
- [x] Runtime coverage confirms a ready employee has no blockers and an employee without active assignment receives `assignment_missing` before checkin.
- [x] Employee dashboard and admin employee list now render readiness reasons/status for missing setup.
- [x] GPS/policy/assignment blocker copy in the employee dashboard now explains the required HR/admin action.
- [x] Attendance schema, checkin/checkout insert, manual approval insert, and tenant/site backfill path now keep `tenant_id` on attendance records.
- [x] Admin attendance and CSV export use tenant-aware site scope and show the newly-created tenant record in the single branch E2E smoke.
- [x] Attendance readiness now exposes `location_validation` with explicit `site_geofence_configured` and `platform_default_radius` fallback metadata when site latitude/longitude/radius is incomplete.
- [x] Admin Attendance page now shows readiness blockers, including GPS fallback state for the selected site.

## Phase 6 - Payroll Continuity

Goal: HRIS Pro payroll yang sudah enabled di package benar-benar bisa generate payroll.

Checklist:

- [x] Audit `_payroll_enabled` agar membaca tenant module/package, bukan hanya legacy global add-on.
- [x] HRIS Pro tenant dengan module `payroll` enabled bisa generate payroll.
- [x] Payroll generate menerima employee single branch tanpa `client_id`.
- [x] Payroll profile fallback tersedia bila belum disimpan manual.
- [x] Payroll list menampilkan record sesuai tenant/site.
- [x] Payroll detail/update/approve tidak hilang karena scope mismatch.
- [x] Error payroll harus JSON untuk API endpoint, bukan HTML 403.

Potential fixes:

- [x] Buat entitlement tenant payroll di helper existing `_payroll_enabled(user, client_id=None)`.
- [x] Jadikan legacy `ADDON_PAYROLL` fallback, bukan satu-satunya gate.
- [x] Audit `_employee_email_in_payroll_scope`.
- [x] Audit `_list_payroll_by_period` untuk tenant/site without client.
- [x] Tambahkan test attendance -> payroll generate -> payroll list.

Exit criteria:

- [x] Tenant HRIS Pro trial dapat generate payroll bila module payroll enabled.
- [x] Payroll record muncul di list dan detail.
- [x] Payroll approved tidak bisa diedit setelah approve.

Phase 6 implementation note:

- [x] Tenant-module-first entitlement implemented inside existing `_payroll_enabled(user, client_id=None)`, so no separate `_tenant_payroll_enabled` helper was needed.
- [x] Legacy global `ADDON_PAYROLL` remains as fallback/compatibility for legacy admin/client contexts.
- [x] `_payroll_required_response()` now returns a JSON message that mentions tenant Payroll module or legacy Payroll add-on.
- [x] Added regression coverage for attendance -> payroll generate -> payroll list on an HRIS Pro single branch tenant without global Payroll add-on.
- [x] Payroll detail/update/approve scope mismatch verified in the same HRIS Pro single branch smoke path.

Phase 6 output record:

- Date: 2026-06-24.
- Files updated:
  - `app.py`
  - `tests/test_workforce_saas_phase2_3_baseline.py`
  - `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/71-operational-workflow-continuity-audit-roadmap.md`
  - `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/72-operational-workflow-route-map.md`
- Runtime smoke result:
  - HRIS Pro single branch tenant with `tenant_modules.payroll` enabled and global `ADDON_PAYROLL` disabled can generate payroll.
  - Payroll generate reads prior attendance and produced `attendance_days = 1`.
  - Payroll list returned the generated record with `client_id = NULL` and `site_id` populated, so single branch did not require outsourcing/client scope.
  - Payroll detail, update adjustment, approve, and reject-update-after-approve all passed in the same smoke path.
- Verification:
  - `python3 -m py_compile app.py tests/test_workforce_saas_phase2_3_baseline.py` passed.
  - `.venv/bin/python` manual smoke passed for payroll generate/list/detail/update/approve.
  - `pytest` was not run because the current environment still has no `pytest` module installed.
- Next recommended implementation:
  - Continue to Phase 9 for one true E2E smoke test, because Phase 4 and Phase 6 now unblock the normal path from employee attendance to payroll list.

## Phase 7 - Reporting Continuity

Goal: laporan dasar dan lanjutan membaca output attendance/payroll yang sama.

Checklist:

- [x] Basic attendance report menampilkan data tenant baru.
- [x] Late/absent/summary reports memakai scope tenant/site di helper dan route dasar.
- [x] Payroll report/list selaras dengan payroll generated.
- [x] Advanced report tidak menjadi blocker untuk report dasar.
- [x] Report export tidak memerlukan add-on lanjutan bila report dasar cukup.
- [x] Empty report membedakan "tidak ada data" vs "scope salah".

Potential fixes:

- [x] Audit `/api/reports/attendance`, `/api/reports/late`, `/api/reports/absent`, `/api/reports/summary`.
- [x] Audit `/api/report/*` agar tenant/site single branch tidak hilang.
- [x] Tambahkan test attendance record -> report endpoint.

Exit criteria:

- [x] Attendance yang baru dibuat muncul di report.
- [x] Payroll yang baru dibuat muncul di payroll report/list.

Phase 7 implementation note:

- [x] `/api/reports/summary` now accepts `site_id`/`branch_id` and passes site scope into the summary generator.
- [x] `/api/reports/late` and `/api/reports/absent` now parse and validate `site_id`/`branch_id`, then pass site scope into their generators.
- [x] `_generate_late_report`, `_generate_absent_report`, and `_generate_summary_report` now accept `site_id` and filter via assignment/site scope.
- [x] Basic attendance and summary report endpoints are covered by the one true E2E smoke test for single branch, multi branch site scope, and outsource client/site scope.
- [x] Added site-scope regression coverage so summary/absent calculations do not mix employees from another tenant/site.
- [x] Basic report endpoints now return `meta.empty`, `empty_reason`, `empty_message`, and `scope_status`, while wrong tenant/site scope returns forbidden instead of an empty payload.
- [x] Advanced `/api/report/*` filter normalization validates tenant/site scope without forcing single branch sites into `client_id`.
- [x] Admin attendance CSV remains the basic export path and is covered without enabling the Advanced Reporting add-on.

Phase 7 output record:

- Date: 2026-06-24.
- Files updated:
  - `app.py`
  - `tests/test_operational_workflow_continuity.py`
  - `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/71-operational-workflow-continuity-audit-roadmap.md`
- Verification:
  - `.venv/bin/python -m py_compile app.py tests/test_operational_workflow_continuity.py tests/test_workforce_saas_phase2_3_baseline.py`: passed.
  - `.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py -q`: passed, 6 tests.
  - `.venv/bin/python -m pytest tests/test_workforce_saas_phase2_3_baseline.py::test_phase6_hris_pro_payroll_module_generates_and_lists_without_legacy_addon tests/test_workforce_saas_phase2_3_baseline.py::test_single_branch_admin_can_create_employee -q`: passed, 2 tests.
- Environment note:
  - `pytest` installed into `.venv` so the E2E smoke can now run normally.
- Remaining alarms closed:
  - Advanced `/api/report/*` JSON/export now carries tenant scope for non-owner users even when no client/site filter is supplied.
  - Empty-state response semantics now surface through basic report meta and Reports readiness guidance.
  - Advanced export scope has regression coverage to prevent cross-tenant leakage.

## Phase 8 - Orphan Repair And Data Hygiene

Goal: data yang sudah terlanjur putus bisa direpair tanpa manual SQL.

Checklist:

- [x] Buat scanner employee tanpa user.
- [x] Buat scanner user employee tanpa assignment.
- [x] Buat scanner assignment tanpa tenant_id.
- [x] Buat scanner assignment inactive karena casing/status invalid.
- [x] Buat scanner site tanpa policy efektif.
- [x] Buat scanner payroll profile missing.
- [x] Buat repair action yang idempotent.
- [x] Tampilkan hasil scanner di admin readiness.
- [x] Tampilkan hasil scanner di platform aggregate readiness.

Potential fixes:

- [x] `_scan_operational_orphans(tenant_id)`.
- [x] `_repair_employee_user_assignment_links(tenant_id)`.
- [x] `_repair_assignment_tenant_context(tenant_id)`.
- [x] `_repair_default_policy_if_missing(tenant_id)`.

Exit criteria:

- [x] Tenant lama bisa direpair sampai employee attendance-ready.
- [x] Repair aman dijalankan ulang.

Phase 8 implementation note:

- [x] Added `_scan_operational_orphans(tenant_id)` with categories for employee without login user, employee user without active assignment, assignment without tenant context, assignment status casing/invalid enum, active site without tenant attendance policy, and missing payroll profile warning.
- [x] Added `_repair_employee_user_assignment_links(tenant_id)` to create missing employee login users, propagate employee/user scope, and create active assignments when a default/known site is available.
- [x] Added `_repair_assignment_tenant_context(tenant_id)` to backfill assignment `tenant_id`, `client_id`, `branch_id`, and normalize `ACTIVE`/`ENDED` status casing.
- [x] Added `_repair_default_policy_if_missing(tenant_id)` to create a conservative tenant-global attendance/payroll policy when no tenant policy exists.
- [x] Added `_repair_operational_orphans(tenant_id)` as the idempotent orchestration helper returning before/after scan snapshots and repair counts.
- [x] Added migration guards for `tenant_id` on `users`, `employees`, and `assignments` so repair helpers work against older SQLite DBs.
- [x] Payroll profile missing remains a scanner warning rather than auto-repair, because payroll generate already has a profile fallback and profile values are business-specific.

Phase 8 output record:

- Date: 2026-06-24.
- Files updated:
  - `app.py`
  - `tests/test_operational_workflow_continuity.py`
  - `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/71-operational-workflow-continuity-audit-roadmap.md`
- Verification:
  - `.venv/bin/python -m py_compile app.py tests/test_operational_workflow_continuity.py tests/test_workforce_saas_phase2_3_baseline.py`: passed.
  - `.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py -q`: passed, 3 tests.
  - `.venv/bin/python -m pytest tests/test_workforce_saas_phase2_3_baseline.py::test_phase6_hris_pro_payroll_module_generates_and_lists_without_legacy_addon tests/test_workforce_saas_phase2_3_baseline.py::test_single_branch_admin_can_create_employee tests/test_workforce_saas_phase2_3_baseline.py::test_phase2_3_backfills_default_tenant_branch_project_and_assignments -q`: passed, 3 tests.
- Platform Owner aggregate readiness list/detail is now implemented and covered by regression.

## Phase 9 - One True End-To-End Smoke Test

Goal: satu test membuktikan workflow tidak putus.

Checklist:

- [x] Test public registration submit.
- [x] Test Platform Owner approve+convert.
- [x] Test PIC HR login/session.
- [x] Test admin dashboard opens.
- [x] Test role permission setup.
- [x] Test policy create.
- [x] Test employee create.
- [x] Test employee login/user creation.
- [x] Test assignment active.
- [x] Test attendance proof/checkin/checkout.
- [x] Test payroll generate.
- [x] Test payroll list/detail.
- [x] Test report attendance.
- [x] Test report page render.

Test target:

```text
tests/test_operational_workflow_continuity.py
```

Exit criteria:

- [x] Full workflow test passes on empty SQLite test DB.
- [x] Test does not rely on manual SQL except fixture setup.
- [x] Test uses the same routes as user workflow wherever possible.

Phase 9 implementation note:

- [x] Added `tests/test_operational_workflow_continuity.py` as the one true E2E smoke target.
- [x] Test route chain covers public tenant registration API, Platform Owner request approval, PIC HR tenant/admin entry, role permission setup, default site setup, policy create, employee create, employee login/assignment auto-activation, attendance proof/checkin/checkout, payroll generate/list/detail, attendance report API, and reports page render.
- [x] Runtime smoke passed on a temporary SQLite DB and now runs through `.venv/bin/python -m pytest`.
- [x] Compile verification passed for `app.py`, baseline tests, and the new E2E test file.
- [x] Added a multi-branch E2E smoke path for branch/site creation, site-specific policy, site-selected employee activation, attendance, payroll, and site-scoped reports.
- [x] Added an outsource E2E smoke path for client/site baseline, client policy, site-selected employee activation, attendance, payroll, and client/site-scoped reports.

Phase 9 output record:

- Date: 2026-06-24.
- Files created:
  - `tests/test_operational_workflow_continuity.py`
- Files updated:
  - `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/71-operational-workflow-continuity-audit-roadmap.md`
- Verification:
  - `python3 -m py_compile app.py tests/test_workforce_saas_phase2_3_baseline.py tests/test_operational_workflow_continuity.py`: passed.
  - `.venv/bin/python` direct operational workflow smoke: passed.
  - `.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py -q`: passed.
- Runtime smoke result:
  - Registration request submitted.
  - Platform approval provisioned a single branch HRIS Pro tenant.
  - PIC HR session opened tenant console and admin dashboard.
  - Role permission route accepted workflow permissions.
  - Default site was configured with GPS coordinates.
  - Attendance policy was created.
  - Employee create auto-created employee login and active tenant assignment.
  - Employee proof/checkin/checkout succeeded.
  - Payroll generate/list/detail succeeded for the employee period.
  - Attendance report API returned the employee checkin.
  - Reports page rendered.
- Follow-up completed:
  - Phase 10 employee/admin readiness UI is implemented, including Attendance, Payroll, and Reports readiness panels.

## Phase 10 - UI Flow Polish

Goal: user tidak perlu tahu backend dependency untuk menyelesaikan setup.

Checklist:

- [x] Tenant onboarding status menampilkan next action.
- [x] Admin dashboard menampilkan setup checklist.
- [x] Employee page menampilkan status: no login, no assignment, attendance-ready.
- [x] Policy page menampilkan apakah policy aktif hari ini.
- [x] Attendance page menampilkan employee yang belum bisa presensi dan alasannya.
- [x] Payroll page menampilkan blocker payroll per employee.
- [x] Reports page menampilkan empty state yang informatif.

Exit criteria:

- [x] PIC HR bisa mengikuti UI dari tenant ready sampai payroll tanpa bertanya urutan teknis.

Phase 10 partial implementation note:

- [x] Tenant onboarding status, Tenant Console, and Admin Overview now expose operational readiness and next action.
- [x] Repair action is available from readiness surfaces when blockers are detected.
- [x] Admin Employee list now exposes per-employee attendance readiness with `Attendance ready`, login-missing, assignment-missing, site, assignment id, and a repair action.
- [x] Regression coverage confirms an orphan employee shows readiness blockers before repair and `Attendance ready` after repair.
- [x] Policy page now exposes active/scheduled/ended state and an empty readiness banner when no active policy exists.
- [x] Attendance, Payroll, and Reports pages now show workflow readiness panels with setup blockers and direct action links.
- [x] Regression coverage confirms the three admin readiness panels render and GPS fallback is visible on the Attendance page.

Phase 10 output record:

- Date: 2026-06-25.
- Files updated:
  - `app.py`
  - `templates/dashboard/admin_attendance.html`
  - `templates/dashboard/admin_payroll.html`
  - `templates/dashboard/admin_reports.html`
  - `tests/test_operational_workflow_continuity.py`
  - `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/71-operational-workflow-continuity-audit-roadmap.md`
  - `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/72-operational-workflow-route-map.md`
- Verification:
  - `python -m py_compile app.py tests/test_operational_workflow_continuity.py`: passed.
  - `python -m pytest tests/test_operational_workflow_continuity.py -q`: passed, 9 tests.

Final cleanup output record:

- Date: 2026-06-25.
- Files updated:
  - `app.py`
  - `templates/dashboard/platform_tenants.html`
  - `templates/dashboard/platform_tenant_detail.html`
  - `tests/test_operational_workflow_continuity.py`
  - `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/71-operational-workflow-continuity-audit-roadmap.md`
  - `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/72-operational-workflow-route-map.md`
- Items closed:
  - Phase 2 client dashboard policy date normalization regression.
  - Phase 8 Platform Owner aggregate readiness list/detail.
  - Phase 7 Advanced `/api/report/*` tenant-scope/export audit.
  - Stale route-map alarms for single branch, onboarding readiness, assignment repair, policy verification, and payroll API blockers.
- Verification:
  - `python -m py_compile app.py tests/test_operational_workflow_continuity.py`: passed.
  - `python -m pytest tests/test_operational_workflow_continuity.py -q`: passed, 12 tests.

## Priority Order

Prioritas fix yang paling berdampak:

1. [x] Phase 4 - employee to assignment continuity.
2. [x] Phase 6 - payroll module gate alignment.
3. [x] Phase 9 - one true end-to-end smoke test.
4. [x] Phase 2 - policy scope continuity.
5. [x] Phase 8 - orphan scanner/repair.
6. [x] Phase 10 - UI flow polish.
7. [x] Phase 0/1/3/5/7 - lengkapi audit dan stabilisasi per domain.

## Immediate Fix Candidates

Candidate A: assignment normalization.

- [x] Normalize assignment status input to uppercase internal enum.
- [x] Insert `tenant_id` when creating assignment.
- [x] Backfill `tenant_id` for existing assignments using site/user/employee context.
- [x] Add test: newly assigned employee can checkin.

Candidate B: employee activation flow.

- [x] Add "Create login and assignment" step after employee create.
- [x] For single branch, auto-select default site.
- [x] For multi branch, require site selection.
- [x] For outsource, require client/site selection runtime proof.
- [x] Add UI marker `Attendance ready`.

Candidate C: payroll SaaS module gate.

- [x] Let tenant module `payroll` enable payroll endpoint.
- [x] Keep legacy global add-on only as fallback/compatibility.
- [x] Add test: HRIS Pro tenant can generate payroll without legacy global payroll add-on.

Candidate D: operational readiness checker.

- [x] Show missing policy/user/assignment/payroll prerequisites in backend scanner.
- [x] Link each missing item to fix route.
- [x] Add repair action for safe automatic fixes.

## Definition Of Done

Workflow dianggap tidak putus bila skenario ini berhasil dari DB kosong:

- [x] Tenant mendaftar dari public form/API.
- [x] Platform Owner approve+convert.
- [x] PIC HR login/session.
- [x] PIC HR melihat setup checklist.
- [x] PIC HR membuat/konfirmasi policy.
- [x] PIC HR membuat role/user bila diperlukan.
- [x] PIC HR membuat employee.
- [x] Employee punya login dan assignment aktif.
- [x] Employee checkin dan checkout.
- [x] PIC HR generate payroll.
- [x] PIC HR melihat payroll list/detail.
- [x] PIC HR membuka attendance/payroll report.

## Notes For Implementation

- Jangan mulai dari refactor besar `app.py`.
- Perbaiki chain operasional yang putus lebih dulu.
- Setiap phase harus punya minimal satu regression test.
- Jangan menghapus legacy client flow sampai single branch, multi branch, dan outsource flow sama-sama lolos.
- Jangan memaksa single branch membuat client outsourcing bila domain tidak membutuhkannya.
