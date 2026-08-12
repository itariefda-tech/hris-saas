---
title: "Product Positioning"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Product Positioning

## Ringkasan

HRIS GMI sedang diposisikan ulang dari aplikasi HRIS outsource yang berfokus pada presensi, izin, payroll, dan operasional client/site menjadi:

> Workforce Operations Enterprise SaaS Platform

Perubahan ini membuat produk tidak lagi hanya melayani satu pola bisnis outsourcing, tetapi menjadi platform SaaS yang dapat dijual ke berbagai jenis Tenant Organization dengan Subscription Package, Module Access Control, Tenant Provisioning, API Key Management, dan Tenant Isolation yang jelas.

## Perubahan Positioning

### Dari HRIS Outsource

Karakter lama HRIS GMI:

- Berorientasi pada satu operator utama yang mengelola banyak client.
- Struktur operasional berpusat pada `clients`, `sites`, `employees`, dan `assignments`.
- Attendance menjadi fitur inti harian.
- Payroll, leave, reporting, patrol, dan audit berkembang sebagai fitur tambahan enterprise.
- Owner toggle dan client add-on dipakai untuk membuka fitur secara manual.

### Menjadi Workforce Operations Enterprise SaaS Platform

Karakter target:

- Setiap perusahaan pengguna diperlakukan sebagai Tenant Organization.
- Paket produk dikendalikan oleh Subscription Package.
- Fitur dibuka melalui Module Access Control.
- Data dipisahkan dengan Tenant Isolation.
- API Access dikelola melalui API Key Management dan API scope.
- Platform Owner mengatur tenant provisioning, billing, package, add-on, audit, dan integrasi.

## Target Market

### Perusahaan Reguler Single Branch

Target ini adalah perusahaan dengan satu kantor, satu struktur HR, dan kebutuhan HRIS dasar.

Kebutuhan utama:

- Employee management
- Attendance
- Leave
- Payroll basic
- Basic reporting

Package utama:

- Basic untuk trial/onboarding
- HRIS Pro untuk penggunaan operasional penuh

### Perusahaan Reguler Multi Branch

Target ini adalah perusahaan dengan beberapa cabang, kantor area, atau unit kerja yang perlu dipantau terpisah.

Kebutuhan utama:

- Multi branch management
- Branch policy
- Branch reporting
- HR dan supervisor per cabang
- Operational monitoring

Package utama:

- HRIS Pro + Pro Plus Bundle

### Perusahaan Outsourcing, Security, dan Manpower

Target ini adalah organisasi yang mengelola tenaga kerja untuk banyak client, branch, project, dan site.

Kebutuhan utama:

- Client Organization management
- Project/site hierarchy
- Workforce assignment
- Attendance anti-fraud
- Guard Tour
- Patrol analytics
- Advanced RBAC
- Audit log
- API integration
- Advanced Reporting dan AI Analysis

Package utama:

- HRIS Enterprise

## Value Utama Platform

Value utama Workforce Operations Enterprise SaaS Platform:

- Menggabungkan HRIS dan workforce operations dalam satu platform.
- Menangani employee lifecycle dari master data sampai assignment lapangan.
- Mendukung presensi mobile dengan GPS, selfie, QR, anti-fraud, dan forensic review.
- Mendukung operasi outsourcing/security melalui client, branch, project, site, dan patrol.
- Menyediakan Subscription Package agar produk bisa dijual bertingkat.
- Menyediakan add-on untuk Guard Tour, API Access, Advanced Reporting, dan AI Analysis.
- Menyediakan API key based access untuk integrasi attendance, employee, payroll, reporting, dan guard tour.
- Menyediakan audit trail dan compliance readiness untuk penggunaan enterprise.

## Batasan Positioning

Platform ini bukan sekadar attendance app.

Attendance tetap menjadi entry point utama, tetapi platform harus dipahami sebagai operating system untuk workforce operations. Attendance hanya satu modul dari rangkaian HRIS Core, Workforce Operations, Guard Tour, Enterprise Operations, SaaS Platform, dan API Integration.

Platform ini juga bukan HRIS CRUD biasa.

Employee, client, site, branch, project, assignment, attendance, payroll, dan reporting harus dilihat sebagai bagian dari struktur tenant, subscription, module access, scope, dan audit. Setiap fitur baru perlu menjawab:

- Tenant mana yang memiliki data?
- Package mana yang membuka fitur?
- Role mana yang boleh mengakses?
- Scope mana yang berlaku?
- Apakah fitur tersedia melalui API key?
- Audit event apa yang wajib dicatat?

## Prinsip Produk

- Multi-tenant first, tetapi tetap kompatibel dengan struktur `clients` dan `sites` existing.
- Modular package first, bukan fitur bebas tanpa gating.
- API-ready, tetapi API harus dikunci dengan scope, rate limit, dan usage log.
- Enterprise-ready, tetapi implementasi harus bertahap dari monolith Flask existing.
- Attendance tetap menjadi use case utama HRIS GMI, namun bukan batas akhir produk.
