---
title: "WORKFORCE Operations Enterprise SaaS Platform"
document_type: archive
status: ARCHIVED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# WORKFORCE Operations Enterprise SaaS Platform

## Overview

Platform ini adalah evolusi dari aplikasi HRIS outsource tradisional menjadi:

> Workforce Operations Enterprise SaaS Platform

yang dirancang untuk:
- perusahaan reguler,
- perusahaan multi cabang,
- outsourcing workforce,
- security company,
- manpower operation,
- dan organisasi enterprise lainnya.

Platform menggunakan model:
- Multi-Tenant SaaS
- Subscription-based architecture
- API-driven integration
- Modular enterprise architecture

Tujuan utama platform:
- menyatukan HRIS,
- attendance,
- payroll,
- operational workforce,
- branch management,
- outsourcing operation,
- dan enterprise operational monitoring

ke dalam satu ecosystem SaaS terintegrasi.

---

# Core Philosophy

Platform ini dibangun bukan sebagai:

```txt
sekedar aplikasi presensi

tetapi sebagai:

enterprise workforce operating system

yang mampu menangani:

employee lifecycle,
operational workforce,
attendance,
assignment,
guard tour,
branch operation,
project/site management,
audit,
compliance,
dan enterprise analytics.
SaaS Product Model

Platform menggunakan pendekatan:

Multi-Tenant SaaS

Setiap perusahaan dianggap sebagai:

Tenant Organization

yang memiliki:

subscription,
module access,
branch,
employee,
API access,
operational policy,
dan enterprise configuration sendiri.
SaaS Packages
1. Basic

Target:

free trial
onboarding
small business

Fitur:

attendance basic
employee management
limited reporting
limited employee quota

Durasi:

14–30 hari trial
2. HRIS Pro

Target:

perusahaan reguler single branch

Fitur:

attendance
leave
payroll basic
employee management
basic reporting
3. HRIS Pro Plus

Target:

perusahaan multi branch

Fitur:

multi branch
branch reporting
branch policy
operational monitoring
4. HRIS Enterprise

Target:

outsourcing company
security company
enterprise workforce

Fitur:

multi client
multi branch
project/site hierarchy
guard tour
advanced RBAC
audit logging
AI operational analysis
API integration
advanced reporting
Organization Model

Saat onboarding tenant baru, sistem akan menanyakan:

Jenis organisasi/perusahaan Anda?

Pilihan:

Single Branch Company

Structure:

Tenant Admin
└── Employee
Multi Branch Company

Structure:

Tenant Owner
└── Branch Admin
    └── Employee
Outsourcing / Workforce Company

Structure:

Tenant Owner
└── Client Organization
    └── Branch
        └── Project
            └── Site
                └── Employee
Platform Layer

Level tertinggi platform:

Platform Owner

bertugas:

subscription management
tenant provisioning
SaaS billing
package activation
API management
payment gateway integration
module marketplace
infrastructure control
enterprise onboarding
Hybrid SaaS Provisioning

Platform mendukung:

Automated Provisioning
Checkout
→ Payment Gateway
→ Webhook Verification
→ Tenant Provisioning
→ Subscription Activated
→ API Key Generated
→ Tenant Ready
Manual Provisioning

Digunakan untuk:

enterprise onboarding
negotiated contract
custom setup
dedicated integration
API-Driven Platform

Setiap tenant dapat memiliki:

API key
scoped integration
webhook integration
external attendance integration
payroll integration
enterprise integration

API architecture mendukung:

API key rotation
rate limiting
scoped permission
usage logging
webhook verification
Core Modules
HRIS Core
employee management
attendance
leave
payroll
employee self service
Workforce Operations
assignment
project management
site management
operational monitoring
Guard Tour
checkpoint validation
patrol operation
patrol analytics
realtime patrol map
Enterprise Operations
audit logging
compliance
operational analytics
AI intelligence
SaaS Platform
subscription
billing
tenant management
API management
module access control
Architecture Direction

Current architecture:

Flask modular monolith
SQLite
Jinja2
Vanilla JS

Target architecture:

Modular enterprise backend
PostgreSQL
Multi-tenant isolation
Enterprise RBAC
SaaS billing engine
API-first integration
Final Vision

Platform ini diarahkan menjadi:

Enterprise Workforce Operating System

yang dapat digunakan oleh:

perusahaan reguler,
outsourcing company,
security operation,
manpower enterprise,
maupun organisasi enterprise lain

dengan pendekatan:

scalable,
modular,
API-driven,
subscription-based,
enterprise-ready.

---
