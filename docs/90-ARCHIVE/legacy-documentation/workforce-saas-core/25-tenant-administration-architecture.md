---
title: "Tenant Administration Architecture"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Tenant Administration Architecture

## Tujuan

Dokumen ini mendefinisikan layer administrasi tenant untuk Workforce Operations Enterprise SaaS Platform. Fokusnya adalah hierarchy, permission inheritance, scope inheritance, dan segregasi operasional tenant.

Status dokumen: Phase 11 foundation. UI tenant admin lengkap dan route guard penuh seluruh legacy route masih pending.

## Role Tenant

| Role | Scope utama | Boundary |
| --- | --- | --- |
| HRD/PIC HR / Superadmin HR | Akses HRIS tertinggi dalam satu tenant/perusahaan | Tidak bisa akses tenant lain atau platform route |
| HR Assistant | Administrasi HR sesuai permission yang diberikan HRD/PIC HR | Tidak otomatis punya kuasa penuh |
| Branch Admin | Administrasi branch/project/site yang ditugaskan | Tidak bisa melihat branch/site lain |
| Client Admin / PIC Client | Operasi client organization tertentu | Tidak bisa akses client organization lain |
| HR Admin | Employee lifecycle, attendance/leave/admin HR | Payroll tetap perlu permission/module payroll |
| Payroll Admin | Payroll generation, approval, payroll profile | Tidak otomatis melihat security/admin global |
| Site Supervisor | Approval dan visibility site operasional | Tidak bisa melakukan tenant configuration global |

## Tenant Management Hierarchy

HRD/PIC HR (`hr_superadmin`) berada di puncak hirarki HRIS untuk satu tenant/perusahaan. Istilah Tenant Owner tidak dipakai sebagai aktor tenant HRIS karena pemilik bisnis di lapangan biasanya menyerahkan kuasa pengelolaan kepegawaian kepada HRD/PIC HR.

HRD/PIC HR mengelola konfigurasi tenant HRIS, user, role policy overlay, module visibility, dan operational visibility sesuai subscription aktif.

Branch Admin menerima scope dari `branch_id`/site assignment. Client Admin menerima scope dari `client_id`. Site Supervisor menerima scope dari `site_id` atau assignment supervisor-sites.

## Employee Management Hierarchy

- HRD/PIC HR / Superadmin HR: employee tenant-wide jika module employee aktif.
- HR Admin: employee CRUD dalam tenant sesuai policy.
- Branch Admin: employee pada branch/project/site yang menjadi scope.
- Client Admin/PIC Client: employee pada client organization miliknya.
- Site Supervisor: visibility operasional site, bukan full employee administration.

## Branch, Project, dan Site Scope

Tenant operational segregation memakai hierarchy:

Tenant Organization -> Client Organization -> Branch -> Project -> Site -> Assignment -> Workforce Employee.

Route yang membaca client/site harus memfilter `tenant_id` untuk non-platform role. Branch/Site scoped user harus menerima subset data sesuai `client_id`, `branch_id`, atau `site_id`.

## Operational Visibility

Operational visibility meliputi attendance, approval, guard tour, payroll summary, AI/operational snapshot, dan report. Visibility harus melewati authentication, tenant context, subscription status, module access, permission, dan scope.

## Approval Authority

Approval attendance/manual correction/leave/payroll tidak cukup hanya role login. Route harus memeriksa permission seperti `approve_requests`, module terkait, serta scope tenant/site/branch.

## Module Visibility

Module tenant berasal dari package dan add-on aktif. Package downgrade harus menonaktifkan module enterprise yang tidak lagi tersedia. Tenant UI boleh tetap menampilkan state disabled, tetapi backend harus menolak akses.

## Security Boundary

- Tenant role tidak boleh membuka route Platform Owner.
- Tenant A tidak boleh membaca client/site/API data tenant B.
- Support access tidak menjadi tenant role default.
- Sensitive payroll/document/security data membutuhkan permission lebih granular.

## Permission dan Scope Inheritance

Permission inheritance mengikuti role policy overlay tenant. Scope inheritance mengikuti tenant -> client -> branch/project -> site. Scope lebih sempit tidak boleh melebar otomatis hanya karena permission bernilai true.

## Phase 11 Foundation

Phase 11 mempertegas tenant/client/site API scoping dan API key tenant mismatch denial. Phase 12 mulai menerapkan mapping tersebut pada payroll, attendance approval/manual correction, employee API, Guard Tour setup, dan AI summary/run; Phase 13 menambahkan legacy employee form dan report/AI export hardening.

## Phase 14 Administration Control Layer

Phase 14 menetapkan permission matrix final untuk HRD/PIC HR/Superadmin HR, HR Assistant, Branch Admin, Client Admin/PIC Client, HR Admin, Payroll Admin, Site Supervisor, dan Employee. Tenant administration sekarang memakai rule berikut:

- role hanya memberi permission kandidat, bukan bypass scope;
- module harus aktif dari package/add-on sebelum permission dipakai;
- scope sempit seperti branch/project/site tidak boleh naik menjadi tenant-wide;
- `manage_roles` wajib untuk role management route;
- `export_reports` wajib untuk export route;
- support access bukan tenant permission default dan wajib time-limited serta audited;
- subscription/API key administration tenant-local tidak boleh membuka platform owner route.
