---
title: "Package and Tier Refactor Roadmap"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Package and Tier Refactor Roadmap

## Tujuan

Dokumen ini adalah roadmap bertahap untuk merapikan kerancuan package/tier, organization type, add-on, Tool Builder, menu dashboard, dan route/module access.

Fokus refactor:

- [x] Tenant single branch tidak lagi melihat dashboard yang terasa enterprise/outsourcing.
- [x] `HRIS_PRO_PLUS` punya posisi jelas sebagai compatibility key untuk Pro Plus Bundle.
- [x] Outsourcing/workforce/security tetap diarahkan ke Enterprise saat membutuhkan client/project/site/assignment.
- [x] Tool Builder menjadi pusat package, bundle, add-on, eligibility, dan manual override.
- [x] Refactor dilakukan bertahap, additive, dan tidak mengganggu flow yang tidak berkaitan.

## Future Core Backlog: Workmode Module

Status: **future PR / not current implementation scope**.

Workmode (`onsite`, `hybrid`, `remote`) saat ini masih dipakai sebagai informasi/setup administratif dan belum menjadi modul yang memengaruhi behavior sistem. Field workmode yang ada belum boleh dianggap sebagai policy engine final.

Catatan produk:

- [ ] Workmode berpotensi menjadi modul core tersendiri yang dibutuhkan tenant.
- [ ] Workmode dapat memiliki hirarki dan cabang aturan panjang di bawahnya.
- [ ] Contoh cabang: jika workmode `remote`, aturan titik GPS absensi dapat dibuat lebih fleksibel daripada `onsite`.
- [ ] Workmode dapat beririsan dengan attendance policy, site/location policy, approval, shift, schedule, payroll interpretation, dan employee mobility.
- [ ] Desain final harus memisahkan workmode sebagai konsep/policy dari sekadar label informasi di form site.
- [ ] Jangan menganggap workmode existing sebagai source of truth operasional sampai modul workmode dirancang.

Keputusan sementara:

- [x] Workmode dicatat sebagai PR masa depan.
- [x] Tidak ada perubahan behavior attendance, GPS, payroll, schedule, atau routing pada fase ini.
- [x] Implementasi saat ini tetap memperlakukan workmode sebagai informasi/mock administratif.

## Aturan Utama

- [x] Jangan hapus package legacy sebelum mapping baru stabil.
- [x] Jangan hapus route legacy sebelum menu masking dan route guard stabil.
- [x] Jangan hapus tabel/relasi `clients`, `sites`, atau `assignments`.
- [x] Jangan ubah banyak area sekaligus tanpa smoke test.
- [x] Package menentukan eligibility.
- [x] Organization type menentukan bentuk pengalaman dashboard.
- [x] Add-on menentukan aktivasi fitur tambahan.
- [x] Tool Builder mengatur provisioning dan override, bukan sekadar toggle lepas.
- [x] Backend boleh tetap memakai default client/site/assignment bridge.
- [x] UX single branch harus menyembunyikan kompleksitas enterprise.

## Phase 0: Audit Existing State

Status: **completed as audit-only**. See `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/60-package-tier-phase-0-audit-record.md`.

### Tujuan

Memetakan kondisi sekarang tanpa mengubah behavior.

### Checklist

- [x] Audit konstanta package di `app.py`.
- [x] Audit `SUBSCRIPTION_PACKAGE_MODULES`.
- [x] Audit `SUBSCRIPTION_ADDON_MODULES`.
- [x] Audit Owner Console Tool Builder add-on.
- [x] Audit menu dashboard admin.
- [x] Audit menu dashboard tenant.
- [x] Audit menu owner console.
- [x] Audit menu owner platform.
- [x] Audit route guard yang masih memakai owner toggle legacy.
- [x] Audit test yang mengunci behavior package lama.

### Output

- [x] Matrix package existing vs module.
- [x] Matrix add-on existing vs module.
- [x] Matrix menu existing vs role/package/organization type.
- [x] Daftar menu yang perlu dimasking untuk single branch.
- [x] Daftar route yang harus tetap aman walaupun menu disembunyikan.

### Gate Sebelum Lanjut

- [x] Tidak ada perubahan route.
- [x] Tidak ada perubahan database.
- [x] Tidak ada perubahan UI behavior.
- [x] Semua temuan audit dicatat.

## Phase 1: Product Decision Options

Status: **completed and approved**. See `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/61-package-tier-phase-1-decision-options.md`.

### Tujuan

Memilih arah package sebelum coding besar.

### Option A: Tetap 4 Package

Package:

- [x] `BASIC`
- [x] `HRIS_PRO`
- [x] `HRIS_PRO_PLUS`
- [x] `HRIS_ENTERPRISE`

Kelebihan:

- [x] Mudah ditampilkan di pricing page.
- [x] Tidak perlu migrasi konsep Pro Plus terlalu besar.
- [x] Cocok jika Pro Plus memang mau dijual sebagai paket tetap.

Risiko:

- [x] Batas package dan add-on tetap bisa kabur.
- [x] Tool Builder tetap harus menjelaskan fitur mana bawaan package dan mana add-on.
- [x] Pro Plus bisa terasa seperti add-on tapi disimpan sebagai package.

### Option B: 3 Package + Pro Plus Bundle

Package utama:

- [x] `BASIC`
- [x] `HRIS_PRO`
- [x] `HRIS_ENTERPRISE`

Bundle:

- [x] `HRIS_PRO_PLUS` sebagai bundle komersial di atas Pro.

Kelebihan:

- [x] Lebih cocok dengan arah Tool Builder.
- [x] Add-on/bundle lebih fleksibel.
- [x] Pro Plus bisa menjadi `HRIS_PRO + multi_branch + branch_policy + advanced_ops`.
- [x] Mengurangi kerancuan antara package dan add-on.

Risiko:

- [x] Perlu compatibility karena database existing masih punya `HRIS_PRO_PLUS`.
- [x] Perlu copy UI yang jelas agar user tidak bingung.
- [x] Perlu migration/cutover belakangan jika ingin source of truth bersih.

### Working Recommendation

- [x] Pakai Option B sebagai arah produk.
- [x] Tetap simpan `HRIS_PRO_PLUS` di database untuk compatibility.
- [x] Perlakukan Pro Plus sebagai bundle di product language.
- [x] Jangan cutover database pada tahap awal.

### Keputusan Yang Harus Dikunci

- [x] `BASIC` diposisikan sebagai starter/trial atau paid-light terbatas.
- [x] Working recommendation: `HRIS_PRO_PLUS` sebagai bundle, dengan database compatibility.
- [x] Add-on Pro bersifat terbatas dan policy-gated.
- [x] Enterprise-first add-on: Guard Tour skala besar, AI Analysis, Billing + Contract, SLA, Client Organization, dan Project/Site enterprise hierarchy.
- [x] Working recommendation: outsourcing/workforce tetap wajib Enterprise.

### Gate Sebelum Lanjut

- [x] Product owner menyetujui Option B sebagai arah kerja.
- [x] Definisi Basic disepakati.
- [x] Definisi Pro disepakati.
- [x] Definisi Pro Plus disepakati.
- [x] Definisi Enterprise disepakati.
- [x] Eligibility add-on awal disepakati.

### Output

- [x] Decision options documented.
- [x] Working recommendation documented.
- [x] Package vs bundle separation drafted.
- [x] Add-on eligibility draft documented.
- [x] Organization type mapping draft documented.
- [x] Product owner approval.

## Phase 2: Define Organization Experience Profile

Status: **completed as additive resolver and test**. See `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/62-package-tier-phase-2-experience-profile.md`.

### Tujuan

Menambahkan layer pengalaman tenant berdasarkan package, organization type, dan add-on.

### Konsep

```txt
tenant package
+ organization type
+ enabled bundle/add-ons
-> experience profile
-> menu visibility
-> page copy
-> route guard expectation
```

### Candidate Profile

- [x] `starter_basic`
- [x] `single_company_pro`
- [x] `multi_branch_pro_bundle`
- [x] `enterprise_workforce_ops`

### Mapping Awal

- [x] `BASIC + single_branch` -> `starter_basic`
- [x] `HRIS_PRO + single_branch` -> `single_company_pro`
- [x] `HRIS_PRO + multi_branch add-on` -> `multi_branch_pro_bundle`
- [x] `HRIS_PRO_PLUS + multi_branch` -> `multi_branch_pro_bundle`
- [x] `HRIS_ENTERPRISE + outsourcing_workforce` -> `enterprise_workforce_ops`

### Checklist

- [x] Buat helper konseptual/profile resolver.
- [x] Profile tidak menghapus module guard lama.
- [x] Profile dipakai sebagai layer UX/menu. Implemented in Phase 3.
- [x] Profile dipakai untuk copy disabled/upgrade baseline. Implemented in Phase 3/4.
- [x] Tambahkan unit test untuk mapping profile.

### Output

- [x] Profile resolver.
- [x] Profile matrix.
- [x] Test profile resolver.

### Gate Sebelum Lanjut

- [x] Profile mapping tidak mengubah behavior menu dulu.
- [x] Test profile resolver pass.
- [x] Tidak ada data migration.

## Phase 3: Dashboard Menu Masking

Status: **completed for admin sidebar menu masking**. See `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/63-package-tier-phase-3-dashboard-menu-masking.md`.

### Tujuan

Menghilangkan rasa enterprise dari tenant single branch tanpa membongkar backend.

### Basic Menu Target

Tampilkan:

- [x] Employees
- [x] Attendance
- [x] Basic Reports
- [x] Settings

Sembunyikan:

- [x] Client
- [x] Branch/Site management penuh
- [x] Assignment sebagai menu utama
- [x] Payroll production
- [ ] API. Tenant console masking belum disentuh di Phase 3 admin sidebar.
- [x] Guard Tour
- [ ] Advanced Reporting. Existing Reports menu tetap dipakai sebagai basic reports.
- [x] AI

### Pro Single Branch Menu Target

Tampilkan:

- [x] Employees
- [x] Attendance
- [ ] Leave. Belum ada sidebar item terpisah.
- [x] Payroll
- [x] Schedule
- [x] Reports
- [x] Settings

Masking:

- [x] Client disembunyikan dari menu utama.
- [x] Site/Branch disembunyikan dari menu utama untuk Pro single branch.
- [x] Assignment tidak menjadi menu utama.
- [x] Enterprise-only panels disembunyikan dari sidebar.

### Pro Multi Branch / Pro Plus Bundle Menu Target

Tampilkan:

- [x] Employees
- [x] Attendance
- [ ] Leave. Belum ada sidebar item terpisah.
- [x] Payroll
- [x] Branches / Work Locations
- [x] Branch Policy lewat menu Policies existing.
- [x] Schedule
- [x] Reports
- [x] Role Management lewat Settings existing.
- [x] Settings

Sembunyikan:

- [x] Client Organization enterprise.
- [x] Contract/SLA enterprise dari sidebar.
- [ ] Support access/security center enterprise penuh. Target lanjutan settings/tenant console masking.

### Enterprise Outsourcing Menu Target

Tampilkan:

- [x] Clients
- [x] Projects/Sites
- [x] Assignments
- [x] Employees
- [x] Attendance
- [ ] Leave. Belum ada sidebar item terpisah.
- [x] Payroll
- [x] Guard Tour
- [x] Patroli Ops
- [x] Communication
- [x] Billing + Contract
- [ ] SLA. Belum ada sidebar item terpisah.
- [ ] API. Ada di tenant/platform console, bukan admin sidebar.
- [ ] Audit/Security. Ada di tenant/platform/settings surface, bukan admin sidebar.
- [x] Advanced Reporting lewat Reports existing.
- [x] AI Analysis

### Checklist

- [x] Implement menu visibility berdasarkan experience profile.
- [ ] Tambahkan copy disabled/upgrade untuk fitur yang disembunyikan. Target Phase 4/5.
- [x] Pastikan route manual masih cek guard existing; Phase 3 tidak mengubah route guard.
- [x] Pastikan Enterprise outsourcing tidak ikut termasking.

### Output

- [x] Menu Basic lebih sederhana.
- [x] Menu Pro single branch lebih sederhana.
- [x] Menu Pro multi branch/bundle branch-aware.
- [x] Menu Enterprise outsourcing tetap penuh.

### Gate Sebelum Lanjut

- [x] Smoke test Basic pass.
- [x] Smoke test Pro single branch pass.
- [x] Smoke test Pro multi branch pass.
- [x] Smoke test Enterprise outsourcing pass.

## Phase 4: Tool Builder Refactor

Status: **completed for taxonomy and presentation refactor**. See `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/64-package-tier-phase-4-tool-builder-refactor.md`.

### Tujuan

Menjadikan Tool Builder pusat provisioning yang konsisten dengan package, bundle, add-on, eligibility, dan manual override.

### Tool Builder Sections

- [x] Package baseline
- [x] Bundle
- [x] Add-on eligible
- [x] Enterprise-only add-on
- [x] Manual override
- [x] Legacy fallback visibility

### Tool Status Label

- [x] Included by package
- [x] Enabled by bundle
- [x] Optional add-on
- [x] Enterprise only
- [x] Not eligible for this organization type.
- [x] Manual override active
- [x] Disabled by subscription status.

### Expected Behavior

- [x] `single_branch + HRIS_PRO` tidak menampilkan Client Organization sebagai toggle normal.
- [x] `multi_branch + HRIS_PRO + multi_branch_bundle` diposisikan sebagai Pro Plus Bundle.
- [x] `outsourcing_workforce + HRIS_ENTERPRISE` melihat enterprise-first eligibility copy untuk Guard Tour, API, Billing/Contract, dan SLA.
- [x] Tool Builder memberi alasan saat fitur tidak bisa diaktifkan.
- [x] Tool Builder tidak membuka enterprise feature tanpa eligibility check.
- [x] Semua perubahan Tool Builder tercatat audit untuk manual override. Implemented in Phase 8.

### Output

- [x] Tool Builder baru yang tidak membingungkan antara Pro, Pro Plus, Enterprise, dan add-on.
- [x] Test owner settings/tool builder.
- [x] Audit event untuk manual override. Implemented in Phase 8 as `OWNER_MANUAL_OVERRIDE_UPDATE`.

### Gate Sebelum Lanjut

- [x] Legacy owner add-on tetap dibaca sebagai fallback.
- [x] Tool Builder pass regression test.
- [x] Enterprise add-on tidak bocor ke tenant non-eligible melalui Owner Tool Builder.

## Phase 5: Module Access and Route Guard Tightening

Status: **completed for admin dashboard route guard tightening**. See `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/65-package-tier-phase-5-route-guard-tightening.md`.

### Tujuan

Menyatukan menu, module, dan endpoint.

### Checklist

- [x] Pastikan menu hiding tidak menjadi satu-satunya proteksi.
- [x] Route sensitif cek subscription status via existing guard layer.
- [x] Route sensitif cek module enabled via existing module guard layer.
- [x] Route sensitif cek role permission via existing admin permission guard.
- [x] Route sensitif cek tenant scope via existing tenant scope guard.
- [ ] Route sensitif cek client/branch/site scope jika relevan. Existing guard sebagian sudah ada, full matrix target follow-up.
- [x] Pro single branch ditolak dari endpoint enterprise jika tidak eligible.
- [x] Enterprise outsourcing tetap dapat memakai endpoint client/site/assignment.

### Output

- [x] Route guard matrix baru.
- [x] Test allowed per profile.
- [x] Test denied per profile.

### Gate Sebelum Lanjut

- [x] Route prioritas tinggi terlindungi.
- [x] Tidak ada feature leak dari URL manual untuk admin Client/Sites/Assignments.
- [x] Test denied/allowed pass.

## Phase 6: Onboarding Recommendation Refactor

Status: **completed as additive recommendation output refactor**. See `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/66-package-tier-phase-6-onboarding-recommendation-refactor.md`.

### Tujuan

Membuat onboarding tidak mencampur package dan bentuk organisasi.

### Recommendation Output Baru

- [x] Organization type
- [x] Recommended package
- [x] Recommended bundle
- [x] Eligible add-ons
- [x] Experience profile

### Target Mapping

- [x] Single branch -> Pro/simple profile.
- [x] Multi branch -> Pro + Multi Branch Bundle atau Pro Plus Bundle.
- [x] Outsourcing/workforce -> Enterprise jika butuh client/project/site/assignment.

### Checklist

- [x] Update copy onboarding.
- [x] Update recommendation helper.
- [x] Update platform onboarding create.
- [x] Update tenant registration review.
- [x] Update tests request tenant/public onboarding.

### Gate Sebelum Lanjut

- [x] Single branch tidak lagi menghasilkan UX enterprise.
- [x] Multi branch mendapat rekomendasi bundle yang jelas.
- [x] Outsourcing tetap diarahkan ke Enterprise.

## Phase 7: Documentation and Pricing Alignment

Status: **completed for product-language and documentation alignment**. See `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/67-package-pricing-alignment-decision-note.md`.

### Tujuan

Menyamakan bahasa produk, dokumen, UI, dan pricing.

### Checklist

- [x] Update `01-saas-package-model.md`.
- [x] Update `04-module-access-control.md`.
- [x] Update onboarding docs.
- [x] Update readiness checklist.
- [x] Buat pricing/packaging decision note.
- [x] Buat matrix package/bundle/add-on final.
- [x] Buat copy UI final untuk package selection.

### Gate Sebelum Lanjut

- [x] Product owner menyetujui package final sebagai working product language.
- [x] Product owner menyetujui bundle final sebagai working product language.
- [x] Product owner menyetujui add-on eligibility final sebagai baseline awal.
- [x] Product owner menyetujui dashboard/menu final sebagai baseline awal.
- [ ] Product owner menyetujui angka pricing dan quota final.

## Phase 8: Optional Cutover

Status: **safe compatibility cutover baseline implemented**. See `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/68-package-tier-phase-8-optional-cutover.md`.

### Tujuan

Menjadikan package + bundle + add-on sebagai source of truth utama.

### Checklist

- [x] Kurangi ketergantungan pada owner global toggle lama.
- [x] Owner toggle menjadi manual override dengan audit.
- [x] Data legacy tetap dipertahankan sampai cutover disetujui.
- [x] Migration/cutover plan dibuat jika dibutuhkan.
- [x] Rollback plan dibuat.

### Gate

- [ ] Test matrix lengkap.
- [x] Rollback jelas.
- [x] Tidak ada route guard gap untuk route prioritas Phase 5.
- [x] Tool Builder sudah stabil untuk taxonomy, manual override audit, dan eligibility save guard.
- [ ] Product owner menyetujui cutover.

## Risk Checklist

- [ ] Menu disembunyikan tetapi endpoint masih terbuka.
- [x] Tool Builder membuka fitur di luar eligibility.
- [ ] Single branch kehilangan data karena client/site default disembunyikan.
- [ ] Pro Plus tetap kabur antara package dan add-on.
- [ ] Enterprise flow rusak saat masking single branch.
- [ ] Owner toggle legacy konflik dengan subscription module.
- [ ] Onboarding menghasilkan package benar tetapi profile salah.
- [ ] Copy UI membuat tenant salah paham antara bundle dan package.

## Minimum Test Checklist

- [ ] Basic tenant tidak melihat Pro/Enterprise menu.
- [ ] Pro single branch tidak melihat Client/Site/Assignment sebagai menu utama.
- [x] Pro single branch bisa memakai employee.
- [ ] Pro single branch bisa memakai attendance.
- [ ] Pro single branch bisa memakai leave.
- [ ] Pro single branch bisa memakai payroll.
- [ ] Pro single branch bisa memakai reports.
- [x] Pro multi branch bundle melihat branch/location/policy.
- [x] Enterprise outsourcing melihat client/site/assignment.
- [x] Hidden menu route tetap ditolak jika module/profile tidak eligible.
- [x] Tool Builder menampilkan Included by package.
- [x] Tool Builder menampilkan Enabled by bundle.
- [x] Tool Builder menampilkan Optional add-on.
- [x] Tool Builder menampilkan Not eligible.
- [x] Tool Builder menampilkan Manual override.
- [x] Onboarding single branch menghasilkan Pro/simple profile.
- [x] Onboarding multi branch menghasilkan HRIS Pro + Pro Plus Bundle language dengan `HRIS_PRO_PLUS` compatibility.
- [x] Onboarding outsourcing menghasilkan Enterprise.

## Definition of Done

- [x] Package, organization type, bundle, add-on, dan Tool Builder tidak tumpang tindih sebagai working baseline.
- [x] Tenant single branch tidak lagi melihat dashboard enterprise yang tidak relevan.
- [x] Tenant enterprise outsourcing tetap melihat workflow enterprise penuh.
- [x] Menu visibility dan endpoint access konsisten untuk route prioritas Phase 5.
- [x] Test profile matrix tersedia.
- [x] Tool Builder membaca package/bundle/add-on/eligibility/manual override.
- [x] Dokumen package model diperbarui setelah working decision Phase 7/8.

## Addendum: HRIS Core Authority Decision

Status: **approved and mapped to backend baseline**. See `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/69-hris-core-authority-hierarchy-decision.md`.

Keputusan final diskusi 2026-06-03:

- Tenant Owner tidak dipakai sebagai aktor core tenant HRIS.
- Kuasa penuh operasional kepegawaian berada pada HRD/PIC HR (`hr_superadmin`).
- Single branch: HRD/PIC HR / Superadmin HR -> Employee.
- Multi branch: HRD Pusat / Superadmin HR -> Branch/Site Admin -> Employee.
- Outsource: HRD Provider / Superadmin HR -> Client Admin/PIC Client -> Branch/Site Admin -> Employee.
- Initial admin untuk semua organization type harus `hr_superadmin`, termasuk `single_branch`.

## Addendum: Patrol Ops and Guard Tour Vertical Add-on Decision

Status: **approved and mapped to backend/Jinja baseline**. See `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/70-vertical-add-on-patrol-guard-tour-decision.md`.

Keputusan final diskusi 2026-06-03:

- Default product tetap HRIS SaaS global / HRIS pure.
- Patrol Ops dan Guard Tour tidak masuk skema default semua tenant.
- Patrol Ops dan Guard Tour adalah vertical/custom operational add-on.
- HRIS Enterprise memberi eligibility, bukan activation otomatis.
- `outsourcing_workforce` tidak otomatis berarti security.
- `outsourcing_workforce + security` dapat merekomendasikan Patrol Ops dan Guard Tour.
- Dashboard/Jinja dan backend guard harus menyembunyikan/menolak Patrol Ops dan Guard Tour jika add-on tidak aktif.
- Future vertical seperti sales/marketing dicatat sebagai future concern, bukan scope implementasi saat ini.

Implementation baseline:

- [x] Enterprise no longer auto-enables Patrol Ops/Guard Tour.
- [x] Recommendation helper returns `workforce_use_case` and `recommended_addons`.
- [x] Tenant registration `needs_guard_tour` provisions security vertical add-ons.
- [x] Dashboard menu visibility requires active add-on.
- [x] Jinja sidebar separates Guard Tour and Patrol Ops visibility.
- [x] Public tenant registration no longer exposes a Guard Tour on/off toggle.
- [x] Employee V2 dashboard defaults to pure HRIS and hides Patrol Ops/Guard Tour unless explicit add-ons are active.
- [x] Targeted regression tests added.
