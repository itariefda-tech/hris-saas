---
title: "Tenant And Organization Model"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/organization.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Tenant And Organization Model

## Ringkasan

Tenant And Organization Model mendefinisikan bagaimana data HRIS GMI dipisahkan dan bagaimana struktur perusahaan direpresentasikan dalam Workforce Operations Enterprise SaaS Platform.

Target utamanya adalah menjaga kompatibilitas dengan struktur existing seperti `clients`, `sites`, `users`, `employees`, dan `assignments`, sambil menyiapkan konsep SaaS yang lebih jelas:

- Tenant Organization
- Organization Type
- Client Organization
- Branch
- Project
- Site
- Assignment
- Workforce Employee

## Definisi Tenant

Tenant adalah organisasi pelanggan yang berlangganan platform.

Dalam konteks SaaS baru:

- Tenant memiliki Subscription Package.
- Tenant memiliki module access.
- Tenant memiliki user, employee, branch, project, site, assignment, attendance, payroll, dan audit log.
- Tenant menjadi boundary utama Tenant Isolation.

Dalam konteks data existing:

- `clients` dapat dipetakan sementara sebagai tenant atau Client Organization, tergantung organization type.
- Untuk perusahaan single branch/multi branch, `clients` existing dapat menjadi calon tenant.
- Untuk outsourcing/security, `clients` existing lebih tepat menjadi Client Organization di bawah tenant perusahaan outsourcing.

Keputusan final mapping perlu ditetapkan sebelum migration.

## Organization Type

### Single Branch Company

Dipakai untuk perusahaan reguler yang hanya memiliki satu unit operasional utama.

Hierarchy:

```txt
Tenant Admin
`-- Employee
```

Karakter:

- Tidak butuh branch kompleks.
- Attendance dan payroll berada langsung di bawah tenant.
- Site dapat dibuat sebagai default operational site jika attendance tetap membutuhkan radius/policy.

### Multi Branch Company

Dipakai untuk perusahaan reguler dengan beberapa cabang atau area.

Hierarchy:

```txt
Tenant Owner
`-- Branch Admin
    `-- Employee
```

Karakter:

- Branch menjadi scope operasional utama.
- Branch Admin hanya mengelola employee, attendance, leave, payroll, dan reporting di branch-nya.
- Site dapat dipakai sebagai lokasi kerja di dalam branch jika diperlukan.

### Outsourcing / Workforce Company

Dipakai untuk perusahaan outsourcing, security, manpower, dan workforce operations.

Hierarchy:

```txt
Tenant Owner
`-- Client Organization
    `-- Branch
        `-- Project
            `-- Site
                `-- Employee
```

Karakter:

- Tenant adalah perusahaan outsourcing/security/manpower.
- Client Organization adalah perusahaan pelanggan dari tenant.
- Branch, project, dan site menjadi struktur operasional.
- Employee ditempatkan melalui assignment.
- Guard Tour, patrol, attendance anti-fraud, client performance, dan audit menjadi fitur penting.

## Istilah

### Tenant

Organisasi pelanggan yang berlangganan platform dan menjadi boundary utama data, billing, subscription, module access, dan audit.

### Client Organization

Organisasi klien yang dilayani oleh tenant, terutama pada model outsourcing/security/manpower.

Dalam data existing, `clients` sering merepresentasikan konsep ini.

### Branch

Unit cabang, area, atau region operasional di bawah tenant atau Client Organization.

Branch dipakai untuk:

- Memisahkan admin operasional.
- Menerapkan policy cabang.
- Membuat laporan per cabang.
- Mengatur scope Branch Admin.

### Project

Kontrak, pekerjaan, atau unit layanan yang berjalan untuk Client Organization.

Project relevan untuk outsourcing/security/manpower karena satu client dapat memiliki beberapa kontrak atau area kerja dengan aturan berbeda.

### Site

Unit kerja spesifik tempat employee ditempatkan.

Dalam HRIS GMI existing, Site sudah menjadi konsep penting:

- Berada di bawah client.
- Memiliki aturan kerja.
- Memiliki radius/lokasi.
- Menjadi basis attendance dan assignment.
- Tidak selalu hanya lokasi fisik, tetapi juga konteks operasional.

### Assignment

Penempatan Workforce Employee ke branch, project, site, atau client dalam periode tertentu.

Assignment menentukan:

- Employee aktif di site mana.
- Attendance boleh dilakukan di konteks mana.
- Supervisor/client admin mana yang dapat melihat data.
- Payroll dan reporting dihitung pada scope mana.

### Workforce Employee

Pegawai yang dikelola oleh tenant.

Untuk perusahaan reguler, Workforce Employee adalah employee internal.

Untuk outsourcing/security/manpower, Workforce Employee adalah tenaga kerja yang ditempatkan ke Client Organization, branch, project, dan site.

## Prinsip Tenant Isolation

Setiap data operasional harus dapat dijawab dengan pertanyaan:

- Data ini milik tenant mana?
- Data ini berada dalam client/branch/project/site mana?
- User yang mengakses memiliki scope apa?
- Apakah data ini boleh diakses melalui API key?

Target awal:

- Shared database.
- Shared schema.
- Tenant isolation via `tenant_id`.

Target enterprise:

- PostgreSQL.
- Tenant-aware indexes.
- Audit log per tenant.
- Optional advanced isolation untuk tenant enterprise besar.
