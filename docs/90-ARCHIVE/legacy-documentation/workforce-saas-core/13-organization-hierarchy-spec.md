---
title: "Organization Hierarchy Spec"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/organization.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Organization Hierarchy Spec

## Status

Status: **additive hierarchy foundation implemented**.

Dokumen ini menjadi acuan Phase 3 - Organization Hierarchy.

## Tujuan

Phase 3 menyiapkan HRIS GMI agar mendukung tiga bentuk organisasi:

- Single Branch Company
- Multi Branch Company
- Outsourcing / Workforce Company

Struktur ini harus tetap kompatibel dengan `clients`, `sites`, `users`, `employees`, dan `assignments` existing.

## Organization Type

### Single Branch Company

Hierarchy:

```txt
HRD/PIC HR / Superadmin HR
`-- Default Site
    `-- Employee
```

Kebutuhan:

- Default site untuk attendance radius/policy.
- HRD/PIC HR (`hr_superadmin`) mengelola employee dan konfigurasi HRIS single branch.
- Branch/project tidak wajib.

### Multi Branch Company

Hierarchy:

```txt
HRD Pusat / Superadmin HR
`-- Branch Admin / Site Admin
    `-- Branch
        `-- Site
            `-- Employee
```

Kebutuhan:

- Branch master.
- HRD pusat memiliki kuasa penuh atas semua branch/site.
- Branch Admin scope berada di bawah persetujuan HRD pusat.
- Site berada di bawah branch.
- Report dapat difilter per branch.

### Outsourcing / Workforce Company

Hierarchy:

```txt
HRD Provider / Superadmin HR
`-- Client Admin / PIC Client
    `-- Client Organization
        `-- Branch Admin / Site Admin
            `-- Branch
                `-- Project
                    `-- Site
                        `-- Workforce Employee
```

Kebutuhan:

- Client Organization memakai `clients` existing sebagai bridge.
- Branch dapat berada di bawah Client Organization.
- Project dapat berada di bawah branch/client.
- Site menjadi unit kerja final untuk assignment dan attendance.
- Workforce Employee ditempatkan melalui assignment.
- Client Admin/PIC Client dan Branch/Site Admin adalah kuasa turunan dari HRD Provider, bukan pemilik tenant.

Implementation status:

- `branches` table tersedia.
- `projects` table tersedia.
- `sites` memiliki `tenant_id`, `branch_id`, dan `project_id`.
- `assignments` memiliki `tenant_id` dan `project_id`; `branch_id` distandardisasi dari site saat backfill.
- Existing clients/sites/assignments dihubungkan ke default branch/project.

## Branch Hierarchy

Branch adalah unit area/cabang.

Aturan:

- Branch wajib untuk Multi Branch Company.
- Branch optional untuk Single Branch Company.
- Branch strongly recommended untuk Outsourcing / Workforce Company.
- Branch harus tenant-aware.
- Branch dapat memiliki Client Organization parent jika organization type outsourcing.

## Project Hierarchy

Project adalah kontrak/unit layanan.

Aturan:

- Project optional untuk regular company.
- Project strongly recommended untuk outsourcing/security/manpower.
- Project harus tenant-aware.
- Project dapat memiliki branch dan Client Organization parent.
- Project dapat memiliki banyak site.

## Site Hierarchy

Site tetap menjadi unit operasional utama.

Aturan:

- Site wajib untuk attendance yang membutuhkan GPS/radius/policy.
- Site harus memiliki tenant.
- Site dapat memiliki branch.
- Site dapat memiliki project.
- Site tetap memiliki `client_id` selama bridge model.

## Workforce Assignment Engine

Assignment existing sudah menjadi fondasi.

Target assignment:

```txt
Workforce Employee
-> Tenant
-> Client Organization
-> Branch
-> Project
-> Site
-> Shift
-> Start/End Period
```

Rules:

- Employee hanya boleh attendance jika punya assignment aktif.
- Assignment aktif harus berada dalam tenant yang sama.
- Assignment dapat membawa snapshot branch/project/site untuk reporting.
- Assignment end date menentukan perpindahan site/project.
- Payroll dan attendance report harus membaca assignment period.

## Organization Type Onboarding

Saat tenant onboarding, sistem harus menanyakan:

> Jenis organisasi/perusahaan Anda?

Pilihan:

1. Single Branch Company
2. Multi Branch Company
3. Outsourcing / Workforce Company

### Output Onboarding Single Branch

Sistem menyiapkan:

- Tenant Organization
- HRD/PIC HR / Superadmin HR
- Default Site
- Default attendance policy

### Output Onboarding Multi Branch

Sistem menyiapkan:

- Tenant Organization
- HRD Pusat / Superadmin HR
- Branch master awal
- Branch Admin optional
- Default site per branch optional

### Output Onboarding Outsourcing / Workforce

Sistem menyiapkan:

- Tenant Organization
- HRD Provider / Superadmin HR
- Client Organization awal
- Client Admin / PIC Client optional
- Branch optional
- Project optional
- Site awal
- Assignment setup flow

## Backward Compatibility

Selama transisi:

- Existing `sites.client_id` tetap digunakan.
- Existing `assignments.site_id` tetap menjadi anchor utama.
- `branch_id` existing mulai distandardisasi.
- `project_id` ditambahkan nanti secara additive.
- UI lama client/site tetap boleh berjalan sampai onboarding baru siap.

## Acceptance Criteria Phase 3

- [x] Single branch tenant dapat dimodelkan tanpa branch/project wajib.
- [x] Multi branch tenant dapat memiliki branch dan Branch Admin scope secara data model.
- [x] Outsourcing tenant dapat memiliki Client Organization, branch, project, site, dan assignment secara data model.
- [x] Site tetap menjadi anchor attendance.
- [x] Assignment tetap menjadi anchor employee placement.
- [x] Tidak ada hierarchy yang memaksa data existing rusak.
- [ ] UI onboarding organization type tersedia.
