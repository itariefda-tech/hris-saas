# Workforce Operations Enterprise SaaS Platform

## Start Here

Sebelum coding atau mengubah modul, baca:

1. `DOCS_START_HERE.md`
2. `docs/README_DOCS_MAP.md`
3. Dokumen modul yang relevan di `docs/workforce-saas-core/`

Untuk UI Admin Dashboard, wajib baca `docs/ui-ux/UI_UX_DEFAULT_ADMIN_DASHBOARD_RULES.md`.

Employee Core 7 telah mencapai Phase 14. Status, migration/rollback, API/security contract, dan known limitations tersedia di `docs/employee/TODO-employee-data-tab6-live.md` serta `docs/employee/EMPLOYEE_PHASE14_DOCUMENTATION_HANDOVER.md`.

Employee Movement, Employment Status, dan Rehire telah memiliki roadmap serta handover di `docs/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` dan `docs/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_HANDOVER.md`.

Attendance Core enterprise architecture, canonical Attendance-to-Payroll contract, dan cutoff flow tersedia di `docs/attendance-payroll/ATTENDANCE_ARCHITECTURE.md`, `docs/attendance-payroll/CANONICAL_ATTENDANCE_PAYROLL_CONTRACT.md`, dan `docs/attendance-payroll/PAYROLL_ATTENDANCE_CUTOFF_FLOW.md`.

## Overview

Platform ini adalah evolusi dari aplikasi HRIS outsource tradisional menjadi:

> Workforce Operations Enterprise SaaS Platform

Platform ini dirancang untuk:

- Perusahaan reguler
- Perusahaan multi cabang
- Outsourcing workforce
- Security company
- Manpower operation
- Organisasi enterprise lainnya

## Local Dev Server

Untuk uji coba lokal:

- `python app.py` menjalankan Flask pada `0.0.0.0:5000` dan membuat `FLASK_SECRET` dev-only untuk sesi lokal jika belum di-set. Dari perangkat satu LAN, buka `http://<IP-komputer>:5000`.
- `npm run dev` menjalankan Flask pada `0.0.0.0:5000` agar dapat diakses dari LAN, plus BrowserSync jika dependency npm lokal tersedia. Host/port dapat dioverride dengan `FLASK_DEV_HOST` dan `FLASK_DEV_PORT`.
- `OWNER_ADDON_PASSWORD` tidak lagi dibuat otomatis. Credential lama `owner123` untuk toggle modal brand/hero sudah tidak digunakan.

---

Platform menggunakan model:

- Multi-tenant SaaS
- Subscription-based architecture
- API-driven integration
- Modular enterprise architecture

Tujuan utama platform adalah menyatukan:

- HRIS
- Attendance
- Payroll
- Operational workforce
- Branch management
- Outsourcing operation
- Enterprise operational monitoring

Semua modul tersebut diarahkan menjadi satu ecosystem SaaS terintegrasi.

---

## Core Philosophy

Platform ini dibangun bukan sekadar aplikasi presensi, tetapi sebagai:

> Enterprise Workforce Operating System

Platform diarahkan untuk menangani:

- Employee lifecycle
- Operational workforce
- Attendance
- Assignment
- Vertical add-on eligibility
- Branch operation
- Project/site management
- Audit
- Compliance
- Enterprise analytics

---

## SaaS Product Model

Platform menggunakan pendekatan **Multi-Tenant SaaS**.

Setiap perusahaan dianggap sebagai **Tenant Organization** yang memiliki:

- Subscription
- Module access
- Branch
- Employee
- API access
- Operational policy
- Enterprise configuration sendiri

---

## HRIS Core Authority

Dalam domain tenant HRIS, kuasa penuh operasional kepegawaian berada pada **HRD/PIC HR / Superadmin HR** (`hr_superadmin`), bukan Tenant Owner. PIC awal tenant diprovision sebagai `hr_superadmin` untuk single branch, multi branch, dan outsource/workforce.

Skema core: Single Branch = HRD/PIC HR -> Employee; Multi Branch = HRD Pusat -> Branch/Site Admin -> Employee; Outsource = HRD Provider -> Client Admin/PIC Client -> Branch/Site Admin -> Employee.

Detail keputusan ada di `docs/workforce-saas-core/69-hris-core-authority-hierarchy-decision.md`.

---

## Vertical Add-ons

Default product adalah HRIS SaaS global / HRIS pure. **Patrol Ops** dan **Guard Tour** bukan fitur default semua tenant; keduanya adalah vertical/custom operational add-on untuk kebutuhan spesifik seperti outsourcing/workforce security.

HRIS Enterprise memberi eligibility, bukan aktivasi otomatis. Fitur Patrol Ops dan Guard Tour hanya tampil dan aktif jika add-on tenant diaktifkan. Public tenant registration tidak memakai toggle Guard Tour/Patrol Ops, dan dashboard Employee V2 default tetap HRIS pure.

Detail keputusan ada di `docs/workforce-saas-core/70-vertical-add-on-patrol-guard-tour-decision.md`.

---

## SaaS Packages

### 1. Basic

**Target:**

- Free trial
- Onboarding
- Small business

**Fitur:**

- Attendance basic
- Employee management
- Limited reporting
- Limited employee quota

**Durasi:**

- 14-30 hari trial

### 2. HRIS Pro

**Target:**

- Perusahaan reguler single branch

**Fitur:**

- Attendance
- Leave
- Payroll basic
- Employee management
- Basic reporting

### 3. HRIS Pro Plus

**Target:**

- Perusahaan multi branch

**Fitur:**

- Multi branch
- Branch reporting
- Branch policy
- Operational monitoring

### 4. HRIS Enterprise

**Target:**

- Outsourcing company
- Security company
- Enterprise workforce

**Fitur:**

- Multi client
- Multi branch
- Project/site hierarchy
- Vertical add-on eligibility
- Advanced RBAC
- Audit logging
- AI operational analysis
- API integration
- Advanced reporting

---

## Organization Model

Saat onboarding tenant baru, sistem akan menanyakan:

> Jenis organisasi/perusahaan Anda?

### Single Branch Company

**Structure:**

```txt
Tenant Admin
└── Employee
```

### Multi Branch Company

**Structure:**

```txt
HRD Pusat / Superadmin HR
└── Branch/Site Admin
    └── Employee
```

### Outsourcing / Workforce Company

**Structure:**

```txt
HRD Provider / Superadmin HR
└── Client Admin / PIC Client
    └── Branch/Site Admin
        └── Employee
```

---

## Platform Layer

Level tertinggi platform adalah **Platform Owner**.

Platform Owner bertugas menangani:

- Subscription management
- Tenant provisioning
- SaaS billing
- Package activation
- API management
- Payment gateway integration
- Module marketplace
- Infrastructure control
- Enterprise onboarding

---

## Hybrid SaaS Provisioning

Platform mendukung dua metode provisioning.

### Automated Provisioning

```txt
Checkout
-> Payment Gateway
-> Webhook Verification
-> Tenant Provisioning
-> Subscription Activated
-> API Key Generated
-> Tenant Ready
```

### Manual Provisioning

Digunakan untuk:

- Enterprise onboarding
- Negotiated contract
- Custom setup
- Dedicated integration

---

## API-Driven Platform

Setiap tenant dapat memiliki:

- API key
- Scoped integration
- Webhook integration
- External attendance integration
- Payroll integration
- Enterprise integration

API architecture mendukung:

- API key rotation
- Rate limiting
- Scoped permission
- Usage logging
- Webhook verification

---

## Core Modules

### HRIS Core

- Employee management
- Attendance
- Leave
- Payroll
- Employee self service

### Workforce Operations

- Assignment
- Project management
- Site management
- Operational monitoring

### Vertical Add-on: Guard Tour

- Checkpoint validation
- Patrol operation
- Patrol analytics
- Realtime patrol map

### Enterprise Operations

- Audit logging
- Compliance
- Tenant role policy
- Session and login monitoring
- Sensitive document protection
- Operational analytics
- AI intelligence

### SaaS Platform

- Subscription
- Billing
- Tenant management
- API management
- Module access control
- Lightweight Platform Owner console
- Lightweight Tenant Admin console

---

## Roadmap Status

Phase 15 adds a small SaaS Admin Console Foundation and Operational Control Center:

- `/platform/console`
- `/platform/tenants`
- `/platform/api-keys`
- `/platform/security`
- `/tenant/console`
- `/tenant/modules`
- `/tenant/api-keys`
- `/tenant/security`

Phase 16.1 adds SaaS Lifecycle and Onboarding Orchestration Foundation:

- organization type selection;
- package recommendation;
- tenant provisioning;
- default hierarchy, module, and role provisioning;
- trial lifecycle;
- starter API key provisioning;
- tenant ready state.

Phase 16.2 is the final End-to-End QA, Demo Flow, and Regression Stabilization phase. PostgreSQL cutover, real payment vendor integration, external workers, and production observability are future backlog items after the roadmap is demo-ready.

Phase 16.2 closes the main roadmap. The platform is now a demo-ready Workforce Operations Enterprise SaaS Platform foundation, not just a regular HRIS CRUD application.

---

## Architecture Direction

### Current Architecture

- Flask modular monolith
- SQLite
- Jinja2
- Vanilla JS

### Target Architecture

- Modular enterprise backend
- PostgreSQL
- Multi-tenant isolation
- Enterprise RBAC
- SaaS billing engine
- API-first integration
- Background job foundation
- Health monitoring
- Disaster recovery readiness

---

## Final Vision

Platform ini diarahkan menjadi:

> Enterprise Workforce Operating System

Platform dapat digunakan oleh:

- Perusahaan reguler
- Outsourcing company
- Security operation
- Manpower enterprise
- Organisasi enterprise lain

Dengan pendekatan:

- Scalable
- Modular
- API-driven
- Subscription-based
- Enterprise-ready
