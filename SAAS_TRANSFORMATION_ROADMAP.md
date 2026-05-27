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

- Update `SAAS_TRANSFORMATION_ROADMAP.md`.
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

- `docs/workforce-saas-core/README.md`
- `docs/workforce-saas-core/00-product-positioning.md`
- `docs/workforce-saas-core/01-saas-package-model.md`
- `docs/workforce-saas-core/02-tenant-and-organization-model.md`
- `docs/workforce-saas-core/03-role-and-access-model.md`
- `docs/workforce-saas-core/04-module-access-control.md`
- `docs/workforce-saas-core/09-phase-1-foundation-record.md`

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

- `docs/workforce-saas-core/10-tenant-client-mapping-decision.md`
- `docs/workforce-saas-core/11-phase-2-3-target-data-model.md`
- `docs/workforce-saas-core/12-tenant-scope-validation-spec.md`
- `docs/workforce-saas-core/14-phase-2-3-execution-record.md`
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

- `docs/workforce-saas-core/10-tenant-client-mapping-decision.md`
- `docs/workforce-saas-core/11-phase-2-3-target-data-model.md`
- `docs/workforce-saas-core/13-organization-hierarchy-spec.md`
- `docs/workforce-saas-core/14-phase-2-3-execution-record.md`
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

- `docs/workforce-saas-core/01-saas-package-model.md`
- `docs/workforce-saas-core/04-module-access-control.md`
- `docs/workforce-saas-core/06-payment-and-provisioning-flow.md`
- `docs/workforce-saas-core/07-data-model-impact.md`
- `docs/workforce-saas-core/15-phase-4-subscription-execution-record.md`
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

- `docs/workforce-saas-core/05-api-key-subscription-model.md`
- `docs/workforce-saas-core/06-payment-and-provisioning-flow.md`
- `docs/workforce-saas-core/07-data-model-impact.md`
- `docs/workforce-saas-core/16-phase-5-payment-execution-record.md`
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

- `docs/workforce-saas-core/05-api-key-subscription-model.md`
- `docs/workforce-saas-core/07-data-model-impact.md`
- `docs/workforce-saas-core/17-phase-6-api-platform-execution-record.md`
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

- `docs/workforce-saas-core/03-role-and-access-model.md`
- `docs/workforce-saas-core/07-data-model-impact.md`
- `docs/workforce-saas-core/19-phase-7-enterprise-security-execution-record.md`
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

- `docs/workforce-saas-core/07-data-model-impact.md`
- `docs/workforce-saas-core/18-phase-8-operational-workforce-execution-record.md`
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

- `docs/workforce-saas-core/07-data-model-impact.md`
- `docs/workforce-saas-core/08-implementation-readiness-checklist.md`
- `docs/workforce-saas-core/20-phase-9-enterprise-scaling-execution-record.md`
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

- `docs/workforce-saas-core/07-data-model-impact.md`
- `docs/workforce-saas-core/08-implementation-readiness-checklist.md`
- `docs/workforce-saas-core/18-phase-8-operational-workforce-execution-record.md`
- `docs/workforce-saas-core/20-phase-9-enterprise-scaling-execution-record.md`
- `docs/workforce-saas-core/21-phase-9-1-audit-fix-execution-record.md`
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

- `docs/workforce-saas-core/22-phase-10-route-guard-access-enforcement-plan.md`
- `docs/workforce-saas-core/23-phase-10-route-guard-access-enforcement-execution-record.md`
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

- `docs/workforce-saas-core/24-platform-owner-management-architecture.md`
- `docs/workforce-saas-core/25-tenant-administration-architecture.md`
- `docs/workforce-saas-core/26-subscription-and-module-management.md`
- `docs/workforce-saas-core/27-enterprise-security-management.md`
- `docs/workforce-saas-core/28-platform-management-route-mapping.md`
- `docs/workforce-saas-core/29-phase-11-enterprise-management-foundation-execution-record.md`
- `docs/workforce-saas-core/08-implementation-readiness-checklist.md`
- `docs/workforce-saas-core/README.md`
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

- `docs/workforce-saas-core/30-phase-12-legacy-route-guard-rollout-plan.md`
- `docs/workforce-saas-core/31-enterprise-scope-validation-model.md`
- `docs/workforce-saas-core/32-enterprise-route-audit-logging-model.md`
- `docs/workforce-saas-core/33-phase-12-legacy-route-guard-execution-record.md`
- `docs/workforce-saas-core/28-platform-management-route-mapping.md`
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

- `docs/workforce-saas-core/34-phase-13-legacy-form-admin-blueprint-hardening-plan.md`
- `docs/workforce-saas-core/35-enterprise-audit-taxonomy-finalization.md`
- `docs/workforce-saas-core/36-strict-scope-validation-hardening.md`
- `docs/workforce-saas-core/37-phase-13-hardening-execution-record.md`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

### Status

Implemented as additive hardening foundation. Legacy employee forms, admin employee forms, disabled subscription/API key legacy actions, report export/schedule/custom, and AI detail/export/case foundation now use enterprise guard and audit taxonomy.

Remaining rollout stays for Phase 14: full admin blueprint conversion, complete permission matrix, project/branch strict validation backed by complete relationships, production API key rotation, and support access workflow.

---

## Final Target

Platform berkembang menjadi:

> Enterprise Workforce Operations SaaS Platform

Dengan karakter:

- Modular
- Scalable
- Multi-tenant
- API-driven
- Subscription-based
- Enterprise-ready
- Production-grade
