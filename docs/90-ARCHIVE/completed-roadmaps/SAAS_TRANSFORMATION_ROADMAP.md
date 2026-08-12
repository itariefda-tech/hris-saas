---
title: "SaaS Transformation Roadmap"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# SaaS Transformation Roadmap

## Objective

Transformasi platform:

```txt
HRIS Outsourcing Application
```

Menjadi:

```txt
Workforce Operations Enterprise SaaS Platform
```

---

## Working Rule

Setiap kali memulai phase:

- Baca ulang dokumen core yang relevan di `docs/workforce-saas-core/`.
- Pastikan keputusan phase sebelumnya tidak dilanggar.
- Jangan membuat migration atau mengubah kode aplikasi jika phase masih berada di level architecture/spec.

Setiap kali menyelesaikan phase atau sub-phase:

- Update `docs/90-ARCHIVE/completed-roadmaps/SAAS_TRANSFORMATION_ROADMAP.md`.
- Update dokumen core yang relevan di `docs/workforce-saas-core/`.
- Tulis execution record jika ada keputusan baru.
- Berikan resume singkat.
- Berikan daftar output file yang dibuat/diubah.
- Catat gap/blocker sebelum lanjut phase berikutnya.

---

## Phase 1 - SaaS Foundation

### Goal

Merapikan pondasi SaaS architecture.

### Checklist

- [x] Create SaaS documentation structure
- [x] Standardize terminology
- [x] Define tenant hierarchy
- [x] Define organization hierarchy
- [x] Define SaaS packages
- [x] Define RBAC structure
- [x] Define module access control

### Output

- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/README_WORKFORCE.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/00-product-positioning.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/01-saas-package-model.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/02-tenant-and-organization-model.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/03-role-and-access-model.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/04-module-access-control.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/09-phase-1-foundation-record.md`

### Status

Foundation documentation ready. Phase 2 boleh dirancang, tetapi belum boleh membuat migration sebelum mapping tenant/client organization diputuskan.

---

## Phase 2 - Multi-Tenant Foundation

### Goal

Membangun tenant isolation architecture.

### Checklist

- [x] Add `tenant_id` to core entities
- [x] Add tenant settings
- [x] Create tenant provisioning flow
- [x] Create tenant onboarding
- [x] Implement tenant scope validation
- [x] Implement tenant-level configuration

### Output

- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/10-tenant-client-mapping-decision.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/11-phase-2-3-target-data-model.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/12-tenant-scope-validation-spec.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/14-phase-2-3-execution-record.md`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

### Status

Implemented as additive SaaS foundation. Core entities now have tenant-aware columns, default tenant bridge is created for existing data, tenant settings exist, and tenant scope helpers are available. Progressive route-by-route enforcement remains a hardening task for later phases.

---

## Phase 3 - Organization Hierarchy

### Goal

Mendukung multi-structure organization.

### Checklist

- [x] Create branch hierarchy
- [x] Create project hierarchy
- [x] Create site hierarchy
- [x] Create workforce assignment engine
- [x] Create organization type onboarding

### Output

- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/10-tenant-client-mapping-decision.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/11-phase-2-3-target-data-model.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/13-organization-hierarchy-spec.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/14-phase-2-3-execution-record.md`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

### Status

Implemented as additive hierarchy foundation. Branch/project tables exist, sites and assignments can carry branch/project/tenant context, existing clients/sites are backfilled into default hierarchy, and onboarding helper can create tenant hierarchy by organization type. Full UI onboarding remains a later UX task.

---

## Phase 4 - SaaS Subscription System

### Goal

Membangun subscription-based SaaS.

### Checklist

- [x] Create subscription engine
- [x] Create billing plan structure
- [x] Create add-on system
- [x] Create module activation system
- [x] Create subscription lifecycle

### Output

- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/01-saas-package-model.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/04-module-access-control.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/06-payment-and-provisioning-flow.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/07-data-model-impact.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/15-phase-4-subscription-execution-record.md`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

### Status

Implemented as additive subscription foundation. Tenant-level subscription tables, package catalog, billing plan catalog, subscription add-ons, lifecycle status helpers, and subscription-to-`tenant_modules` synchronization are available. Legacy owner/global add-on behavior remains intact for existing routes; progressive route/menu gating against `tenant_modules` remains a later hardening task.

---

## Phase 5 - Payment Gateway Integration

### Goal

Automasi provisioning tenant.

### Checklist

- [x] Payment gateway integration
- [x] Webhook verification
- [x] Auto subscription activation
- [x] Auto API key generation
- [x] Invoice lifecycle
- [x] Grace period handling

### Output

- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/05-api-key-subscription-model.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/06-payment-and-provisioning-flow.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/07-data-model-impact.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/16-phase-5-payment-execution-record.md`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

### Status

Implemented as additive payment gateway foundation. Generic HMAC webhook endpoint, payment event idempotency, invoice ledger, payment-driven subscription activation, payment failure grace-period handling, and auto API key generation are available. Vendor-specific payment adapters, full invoice UI, and API key management UX remain later tasks.

---

## Phase 6 - API Platform

### Goal

Membangun API-driven SaaS platform.

### Checklist

- [x] API key management
- [x] API usage logging
- [x] Rate limiting
- [x] Webhook management
- [x] Integration management

### Output

- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/05-api-key-subscription-model.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/07-data-model-impact.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/17-phase-6-api-platform-execution-record.md`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

### Status

Implemented as additive API platform foundation. Tenant API key lifecycle helpers, tenant-level usage logging, rate limiting, scope authorization, outbound webhook registry, and tenant integration registry are available. Public business-domain API endpoints and full tenant API key UI remain progressive implementation tasks.

---

## Phase 7 - Enterprise Security

### Goal

Hardening enterprise architecture.

### Checklist

- [x] Advanced RBAC
- [x] Audit logging
- [x] Device/session management
- [x] Sensitive document protection
- [x] Retention policy
- [x] Login monitoring

### Output

- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/03-role-and-access-model.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/07-data-model-impact.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/19-phase-7-enterprise-security-execution-record.md`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

### Status

Implemented as additive enterprise security foundation. Tenant role policy overlays, tenant-aware audit enrichment, user session registry, sensitive document metadata protection, retention evaluation runs, and login monitoring snapshots are available. Phase 8 operational workforce intelligence has been adjusted to include failed-login security signals.

---

## Phase 8 - Operational Workforce Platform

### Goal

Transformasi menuju workforce operation platform.

### Checklist

- [x] Guard tour scaling
- [x] Operational monitoring
- [x] AI operational analysis
- [x] Patrol analytics
- [x] Workforce intelligence

### Output

- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/07-data-model-impact.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/18-phase-8-operational-workforce-execution-record.md`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

### Status

Implemented as additive operational workforce foundation. Tenant-level operational metric snapshots, patrol analytics snapshots, and workforce intelligence snapshots are available. Existing Guard Tour, Patrol Ops, Attendance, and AI Analysis flows remain intact. After Phase 7, workforce intelligence also includes failed-login security signals.

---

## Phase 9 - Enterprise Scaling

### Goal

Production-grade SaaS readiness.

### Checklist

- [x] PostgreSQL migration readiness foundation
- [x] Queue architecture foundation
- [x] Background worker runner foundation
- [x] Horizontal scaling preparation
- [x] Infrastructure monitoring foundation
- [x] Disaster recovery preparation

### Output

- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/07-data-model-impact.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/08-implementation-readiness-checklist.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/20-phase-9-enterprise-scaling-execution-record.md`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

### Status

Implemented as additive production-readiness foundation. PostgreSQL migration readiness checks, platform background job queue, due-job runner, tenant scaling job scheduler, platform health snapshots, and SQLite disaster recovery backup runs are available. Actual PostgreSQL cutover, external worker process, orchestration, and infrastructure deployment remain production rollout tasks.

---

## Phase 9.1 - Audit Fix & Documentation Alignment

### Goal

Menutup temuan audit ringan Phase 1-9 sebelum masuk roadmap berikutnya.

### Checklist

- [x] Tenant-scoped login monitoring
- [x] Tenant-scoped retention evaluation
- [x] Regression test tenant isolation Phase 7/9
- [x] Alignment dokumentasi `security_failed_logins`
- [x] Alignment wording Phase 9 foundation vs production rollout
- [x] Rename komentar/docstring Phase 9 lama yang bukan konteks SaaS Enterprise Scaling

### Output

- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/07-data-model-impact.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/08-implementation-readiness-checklist.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/18-phase-8-operational-workforce-execution-record.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/20-phase-9-enterprise-scaling-execution-record.md`
- `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/21-phase-9-1-audit-fix-execution-record.md`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

### Status

Implemented as audit-fix foundation. Login monitoring snapshots and Phase 9 login-monitoring jobs are tenant-scoped. Retention evaluation with `tenant_id` now counts eligible data only for that tenant where tenant-aware relationships exist. `security_failed_logins` remains stored in operational snapshot `payload_json`; a dedicated column is deferred to a future migration plan if needed.

---

## Phase 10 - Route Guard & Access Enforcement Foundation

### Goal

Membangun fondasi guard route/API enterprise.

### Checklist

- [x] Audit route sensitif
- [x] Guard helper reusable
- [x] Tenant operational snapshot route guarded
- [x] Tenant API key scope endpoint guarded
- [x] Subscription/module/package denial regression test
- [x] API key scope/subscription denial regression test
- [x] Execution record

### Output

- `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/22-phase-10-route-guard-access-enforcement-plan.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/23-phase-10-route-guard-access-enforcement-execution-record.md`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

### Status

Implemented as additive route guard foundation. Helper guard reusable tersedia untuk login, tenant context, subscription status, module access, permission, scope, dan API key scope. Route foundation prioritas tinggi sudah dilindungi, sementara rollout guard penuh ke route legacy tetap dilanjutkan bertahap di Phase 11 dan Phase 12.

---

## Phase 11 - Tenant Management & Enterprise Administration Foundation

### Goal

Membangun fondasi management layer untuk Workforce Operations Enterprise SaaS Platform tanpa membuat dashboard UI besar atau mengubah flow legacy secara agresif.

### Checklist

- [x] Platform Owner management foundation
- [x] Tenant Admin management foundation
- [x] Subscription management structure
- [x] Module management structure
- [x] API key administration structure
- [x] Security administration structure
- [x] Tenant operational visibility foundation
- [x] Enterprise management route mapping
- [x] Enterprise admin permission mapping foundation
- [x] SaaS administration execution record

### Output

- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/24-platform-owner-management-architecture.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/25-tenant-administration-architecture.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/26-subscription-and-module-management.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/27-enterprise-security-management.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/28-platform-management-route-mapping.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/29-phase-11-enterprise-management-foundation-execution-record.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/08-implementation-readiness-checklist.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/README_WORKFORCE.md`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

### Status

Implemented as additive enterprise management foundation. Platform Owner, tenant administration, subscription/module management, API key administration, security administration, route mapping, dan permission mapping foundation sudah terdokumentasi.

Backend Phase 11 memperketat tenant/client/site scoping untuk route prioritas dan menambahkan regression test tenant boundary. Production rollout tetap pending untuk guard penuh payroll, attendance approval, employee CRUD, guard tour setup, audit/security route, UI management, PostgreSQL cutover, worker eksternal, billing vendor, observability, dan orchestration.

---

## Phase 12 - Legacy Route Guard Rollout & Enterprise Scope Hardening

### Goal

Memperluas guard enterprise ke route legacy prioritas tinggi dan memperkeras tenant/client/site scope tanpa refactor besar atau redesign UI.

### Checklist

- [x] Payroll route guard rollout
- [x] Attendance approval route guard rollout
- [x] Employee CRUD route guard foundation
- [x] Guard Tour setup route guard rollout
- [x] Audit/security route guard foundation
- [x] Tenant configuration route guard mapping
- [x] Subscription/API key route guard mapping
- [x] Branch/project/site scope helper
- [x] Enterprise route audit logging
- [x] Regression test expansion

### Output

- `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/30-phase-12-legacy-route-guard-rollout-plan.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/31-enterprise-scope-validation-model.md`
- `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/32-enterprise-route-audit-logging-model.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/33-phase-12-legacy-route-guard-execution-record.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/28-platform-management-route-mapping.md`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

### Status

Implemented as additive hardening foundation. Payroll route family, attendance approval/manual correction, employee API foundation, Guard Tour setup, AI summary/run, enterprise scope helpers, permission expansion, dan sensitive route audit wrapper sudah tersedia.

Full rollout masih pending untuk employee CRUD form legacy, admin blueprint tenant configuration, subscription/API key production management, route AI detail/export/case, report/export, strict project/branch validation, dan UI denial messaging.

---

## Phase 13 - Legacy Form Guard, Admin Blueprint Hardening & Audit Taxonomy Finalization

### Goal

Mengamankan form legacy dan admin blueprint route, menyelesaikan audit taxonomy enterprise, dan memperketat strict scope validation secara bertahap.

### Checklist

- [x] Legacy employee form guard rollout
- [x] Admin blueprint tenant configuration guard rollout foundation
- [x] Report/export route guard mapping
- [x] AI detail/export/case route guard mapping
- [x] Subscription/API key production management guard mapping
- [x] Strict branch/project/site validation improvement
- [x] Employee CRUD audit taxonomy
- [x] Subscription/API key audit taxonomy
- [x] Phase 13 execution record

### Output

- `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/34-phase-13-legacy-form-admin-blueprint-hardening-plan.md`
- `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/35-enterprise-audit-taxonomy-finalization.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/36-strict-scope-validation-hardening.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/37-phase-13-hardening-execution-record.md`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

### Status

Implemented as additive hardening foundation. Legacy employee forms, admin employee forms, disabled subscription/API key legacy actions, report export/schedule/custom, and AI detail/export/case foundation now use enterprise guard and audit taxonomy.

Remaining rollout stays for Phase 14: full admin blueprint conversion, complete permission matrix, project/branch strict validation backed by complete relationships, production API key rotation, and support access workflow.

---

## Phase 14 - Enterprise Permission Matrix & SaaS Administration Control Layer

### Goal

Finalisasi permission architecture enterprise dan SaaS administration control layer sebagai additive foundation untuk admin console production.

### Checklist

- [x] Enterprise permission matrix finalization
- [x] Role-permission-module mapping
- [x] Enterprise scope-role alignment
- [x] SaaS administration role boundary
- [x] Subscription/API key administration finalization
- [x] Support access boundary
- [x] Tenant isolation governance
- [x] Admin blueprint permission mapping
- [x] Phase 14 execution record

### Output

- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/38-enterprise-permission-matrix.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/39-role-module-scope-governance.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/40-support-access-and-impersonation-policy.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/41-subscription-and-api-key-governance.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/42-phase-14-permission-governance-execution-record.md`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

### Status

Implemented as additive governance foundation. Permission key enterprise, route mapping admin blueprint, export permission enforcement, support impersonation policy helper, tenant API key revoke/rotate regression, dan SaaS administration boundary sudah tersedia tanpa dashboard UI besar, PostgreSQL cutover, payment vendor, atau microservice.

---

## Phase 15 - SaaS Admin Console Foundation & Operational Control Center

### Goal

Membuat UI/Jinja foundation ringan untuk Owner Console, Owner Platform, dan Tenant Admin Console yang bisa diuji end-to-end tanpa membuat dashboard enterprise besar.

### Checklist

- [x] Owner Console foundation
- [x] Owner Platform foundation
- [x] Owner Platform Setup untuk brand/display global, logo aplikasi, label form login, dan direct owner password internal
- [x] Tenant Admin console foundation
- [x] Subscription visibility
- [x] Module access visibility
- [x] API key lifecycle visibility
- [x] Security/support access visibility
- [x] Operational readiness visibility
- [x] Limited API key revoke action
- [x] Support access attempt audit action
- [x] Phase 15 execution record

### Output

- `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/43-phase-15-saas-admin-console-plan.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/44-platform-owner-console-ui-map.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/45-tenant-admin-console-ui-map.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/46-phase-15-admin-console-execution-record.md`
- `templates/dashboard/platform_console.html`
- `templates/dashboard/platform_setup.html`
- `templates/dashboard/platform_tenants.html`
- `templates/dashboard/platform_tenant_detail.html`
- `templates/dashboard/platform_security.html`
- `templates/dashboard/platform_api_keys.html`
- `templates/dashboard/tenant_console.html`
- `templates/dashboard/tenant_modules.html`
- `templates/dashboard/tenant_security.html`
- `templates/dashboard/tenant_api_keys.html`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

### Status

Implemented as lightweight admin console foundation. Owner memiliki dua halaman jelas: Owner Console untuk Tool Builder/add-on tenant dan Owner Platform untuk setup global, tenant, onboarding, API key, security, dan readiness. Phase 15 membuka route read-only dan action terbatas yang sudah punya guard untuk operational control center. PostgreSQL cutover, payment vendor real, worker eksternal, dan observability production dipindahkan ke backlog future, bukan syarat Phase 16.

---

## Phase 16.1 - SaaS Lifecycle & Onboarding Orchestration Foundation

### Goal

Menjahit foundation SaaS menjadi lifecycle onboarding end-to-end: organization type selection, package recommendation, tenant provisioning, default hierarchy, default modules, default roles, trial lifecycle, dan tenant ready state.

### Checklist

- [x] Organization type selection
- [x] Package recommendation engine
- [x] Tenant provisioning foundation
- [x] Default hierarchy provisioning
- [x] Default module provisioning
- [x] Default role provisioning
- [x] Trial lifecycle foundation
- [x] API key lifecycle foundation
- [x] Tenant ready state
- [x] Onboarding route/template foundation
- [x] Provisioning audit events
- [x] Phase 16.1 execution record

### Output

- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/47-saas-onboarding-lifecycle.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/48-organization-type-and-package-recommendation.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/49-tenant-provisioning-foundation.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/50-basic-trial-lifecycle-foundation.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/51-phase-16-1-onboarding-orchestration-execution-record.md`
- `templates/dashboard/onboarding_create.html`
- `templates/dashboard/onboarding_status.html`
- `templates/dashboard/onboarding_tenant_detail.html`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

### Status

Implemented as additive onboarding orchestration foundation. Platform Owner dapat membuat tenant foundation sampai ready untuk demo end-to-end. Roadmap utama ditutup di Phase 16.2 setelah QA/demo/regression stabilization.

---

## Phase 16.2 - End-to-End QA, Demo Flow & Regression Stabilization

### Goal

Menstabilkan demo flow dari Platform Owner sampai Tenant Admin dan memastikan route, permission, module gating, API key lifecycle, tenant isolation, audit log, dan UI/Jinja utama siap demo.

### Checklist

- [x] Demo flow Platform Owner ke Tenant Admin
- [x] Demo flow onboarding sampai tenant ready state
- [x] Package/module gating regression
- [x] API key lifecycle regression
- [x] Tenant isolation regression
- [x] Audit log regression
- [x] UI/Jinja route smoke test
- [x] Regression suite stabilization
- [x] Roadmap final demo-ready

### Output

- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/52-end-to-end-demo-flow.md`
- `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/53-regression-and-smoke-test-plan.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/54-demo-readiness-summary.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/55-phase-16-2-final-stabilization-execution-record.md`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

### Status

Implemented as final demo-ready stabilization. End-to-end SaaS onboarding, package/module gating, tenant isolation, API key lifecycle, audit visibility, trial restriction, admin console smoke routes, and regression suite are validated as Workforce Operations Enterprise SaaS Platform demo foundation.

### Boundary

Phase 16.2 adalah penutup roadmap utama untuk demo end-to-end. PostgreSQL cutover, payment gateway vendor real, worker eksternal, observability production, dan deployment orchestration masuk future production scaling backlog setelah roadmap utama selesai.

---

## Post Phase 16.2 - Platform Tenant Request Core Update

### Goal

Menyambungkan request tenant publik ke lifecycle Platform Owner, trial, login tenant awal, payment/API key, dan cleanup navigasi legacy yang mengganggu tenant baru.

### Checklist

- [x] Inline `Daftar Tenant` di index/login.
- [x] API public tenant request.
- [x] Platform Owner tenant request list/detail.
- [x] Approve dan convert digabung menjadi flow `approved+converted`.
- [x] Tenant request approval otomatis membuat trial 30 hari.
- [x] Initial tenant admin dibuat dari email PIC/request dengan password sementara `trial1234`.
- [x] Role awal single branch adalah `admin_asistent`.
- [x] Role awal multi branch dan outsourcing/workforce adalah `hr_superadmin`.
- [x] Repair logic untuk converted request yang belum memiliki user PIC.
- [x] API key tidak dibuat saat trial dan ditunda sampai payment/subscription activation.
- [x] `/platform/tenants` menampilkan email PIC/request.
- [x] Deploy script menyinkronkan `.env` dan `FLASK_SECRET`.
- [x] Link legacy `Manual Attendance Request` di sidebar admin dihapus.
- [x] GET `/dashboard/manual_attendance` redirect ke Attendance group.

### Output

- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/57-platform-tenant-request-core-update.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/08-implementation-readiness-checklist.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/47-saas-onboarding-lifecycle.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/49-tenant-provisioning-foundation.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/50-basic-trial-lifecycle-foundation.md`
- `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/53-regression-and-smoke-test-plan.md`
- `Dockerfile`
- `deploy.sh`
- `app.py`
- `static/css/app.css`
- `static/js/app.js`
- `templates/index.html`
- `templates/dashboard/base.html`
- `templates/dashboard/platform_tenant_requests.html`
- `templates/dashboard/platform_tenant_request_detail.html`
- `templates/dashboard/platform_tenants.html`

### Status

Implemented as core lifecycle update after Phase 16.2. Flow tenant request sekarang siap diuji dari public form sampai login PIC tenant trial. Production email delivery, payment vendor real, invoice portal, dan production API key rotation policy tetap future backlog.

---

## Post-Phase Core Update - Owner Platform Setup & Attendance Policy Boundary

### Goal

Meratakan pemisahan Owner Console dan Owner Platform, memindahkan setup brand/display global ke platform, serta memastikan attendance method global hanya menjadi default awal sebelum tenant policy aktif.

### Checklist

- [x] Route owner dirapihkan menjadi `/owner/console` dan `/owner/platform` dengan alias lama tetap kompatibel.
- [x] Label UI platform dibersihkan dari istilah console agar halaman platform konsisten sebagai Owner Platform.
- [x] Brand & Display global dipindahkan ke Owner Platform Setup, termasuk logo aplikasi dan label form login.
- [x] Direct owner password tersedia di Owner Platform Setup untuk fase internal/pre-launch.
- [x] SaaS onboarding platform disamakan dengan register tenant, termasuk contact email untuk login admin trial.
- [x] Attendance method Owner Platform menjadi default global awal tenant.
- [x] Setelah tenant membuat/memperbarui attendance policy, policy tenant menjadi locked source dan global tidak lagi menimpa metode tenant.

### Output

- `app.py`
- `templates/dashboard/platform_setup.html`
- `templates/dashboard/platform_console.html`
- `templates/dashboard/owner_console.html`
- `templates/dashboard/onboarding_create.html`
- `templates/dashboard/onboarding_tenant_detail.html`
- `static/css/dashboard.css`
- `static/css/app.css`
- `static/js/owner_console.js`

### Status

Implemented as post-phase operational refinement. Owner Console sekarang diposisikan untuk Tool Builder/add-on tenant, sedangkan Owner Platform mengelola setup global dan lifecycle platform. Attendance method global hanya menjadi fallback/default untuk tenant tanpa policy aktif; policy tenant menjadi sumber final setelah diperbarui tenant.

---

## Final Target

Platform berkembang menjadi:

> Enterprise Workforce Operations SaaS Platform

Status roadmap utama: **selesai di Phase 16.2**, dengan post-phase core update untuk Platform Tenant Request, Owner Platform Setup, dan attendance policy boundary tercatat setelahnya.

Dengan karakter:

- Modular
- Scalable
- Multi-tenant
- API-driven
- Subscription-based
- Enterprise-ready
- Production-grade
