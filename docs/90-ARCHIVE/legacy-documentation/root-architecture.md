---
title: "Workforce Operations Enterprise SaaS Platform Architecture"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Workforce Operations Enterprise SaaS Platform Architecture

## Overview

Platform menggunakan pendekatan:

> Multi-Tenant Modular Enterprise SaaS Architecture

Arsitektur ini menggabungkan:

- HRIS
- Workforce operations
- Attendance
- Payroll
- Branch operation
- Outsourcing operation
- Enterprise monitoring

---

## High Level Architecture

```txt
Platform Owner Layer
|
|-- SaaS Billing Engine
|-- Tenant Provisioning
|-- API Key Management
|-- Subscription Management
|-- Payment Gateway Integration
`-- Global Audit & Monitoring

Tenant Layer
|
`-- Tenant Organization
    |-- Branch
    |-- Project
    |-- Site
    |-- Workforce Employee
    |-- Operational Policy
    `-- Tenant Modules
```

---

## Multi-Tenant Architecture

Setiap tenant memiliki:

- Employee
- Branch
- Project
- Site
- Subscription
- API key
- Operational policy
- Audit log

Semua data dipisahkan menggunakan:

> tenant_id isolation

### Employee Core 7

Employee master memakai `employees` sebagai identity/compatibility record dan tabel child additive untuk tujuh klasifikasi Core 7. Business rule berada di service layer, query directory bersifat tenant-scoped, dan dokumen employee berada di private storage. Handover teknis tersedia di `docs/07-EVIDENCE/completion-records/employee/EMPLOYEE_PHASE14_DOCUMENTATION_HANDOVER.md`.

### Target Awal

- Shared database
- Shared schema
- Tenant isolation via `tenant_id`

### Target Enterprise

- PostgreSQL
- Advanced tenant isolation
- Enterprise scaling

---

## Organization Hierarchy

### Single Branch Company

```txt
Tenant Admin
`-- Employee
```

### Multi Branch Company

```txt
Tenant Owner
`-- Branch Admin
    `-- Employee
```

### Outsourcing Enterprise

```txt
Tenant Owner
`-- Client Organization
    `-- Branch
        `-- Project
            `-- Site
                `-- Employee
```

---

## SaaS Package Layer

### Basic

- Onboarding
- Free trial
- Limited feature

### HRIS Pro

- Attendance
- Payroll
- HRIS core

### HRIS Pro Plus

- Multi branch
- Branch management

### HRIS Enterprise

- Outsourcing operation
- Guard tour
- AI analytics
- Advanced reporting

---

## RBAC Architecture

### Platform Layer Roles

- `platform_owner`
- `platform_operator`
- `billing_operator`
- `support_operator`

### Tenant Layer Roles

- `tenant_owner`
- `tenant_admin`
- `branch_admin`
- `HR`
- `supervisor`
- `employee`

### Enterprise Roles

- `client_admin`
- `project_manager`
- `site_supervisor`
- `patrol_operator`

---

## Module Access Control

Akses module ditentukan berdasarkan:

- Subscription package
- Add-on activation
- Role permission
- Tenant scope

Flow:

```txt
Subscription
-> Module Access
-> Permission Validation
-> Scope Validation
-> Feature Access
```

---

## API Architecture

### API Access

Tenant dapat memiliki:

- API key
- Webhook
- External integration

### API Security

- Hashed API key
- Key rotation
- Revoke
- Usage logging
- Rate limit
- Scoped permission

---

## SaaS Billing Architecture

### Billing Components

- Subscriptions
- Invoices
- Payments
- Billing plans
- Add-ons

### Payment Flow

```txt
Checkout
-> Payment Gateway
-> Webhook Verification
-> Subscription Activation
-> Tenant Provisioning
-> API Key Generation
```

---

## Audit & Compliance

Audit system mencatat:

- Login activity
- Permission changes
- Module activation
- Attendance activity
- Payroll changes
- API activity
- Webhook activity

---

## Backend Direction

### Current

- Flask Modular Monolith

### Target

```txt
app/
|-- core/
|-- modules/
|-- services/
|-- billing/
|-- audit/
|-- tenant/
|-- api/
`-- integrations/
```

---

## Scalability Direction

Tahap scaling:

- Modular monolith stabilization
- PostgreSQL migration
- Queue/event architecture
- Background worker
- API gateway
- Horizontal scaling

---

## Final Architecture Goal

Target akhir platform:

> Enterprise Workforce Operations SaaS Platform

Dengan karakter:

- Scalable
- Modular
- Operational-ready
- Audit-ready
- Multi-tenant
- Enterprise-grade
- API-first
