---
title: "Role And Access Model"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Role And Access Model

## Ringkasan

Role And Access Model mendefinisikan perbedaan antara role platform, role tenant HRIS, role operasional enterprise, dan akses berbasis API key.

HRIS GMI existing sudah memiliki role dan scope seperti platform owner, hr_superadmin, manager_operational, client_admin, supervisor, finance, auditor, dan employee. Model baru perlu mempertahankan kompatibilitas tersebut sambil mengarah ke role enterprise yang lebih eksplisit.

## Platform Role vs Tenant Role

### Platform Role

Platform role dipakai oleh operator SaaS, bukan oleh pelanggan tenant.

Platform role dapat melihat atau mengelola aspek lintas tenant sesuai permission:

- Tenant provisioning
- Subscription package
- Billing
- Add-on availability
- API key policy
- Global audit
- Support operation

### Tenant Role

Tenant role dipakai oleh user di dalam Tenant Organization.

Tenant role dibatasi oleh:

- Tenant scope
- Branch scope
- Client Organization scope
- Project scope
- Site scope
- Self scope
- Package dan module access

## Enterprise Role Model

### Platform Owner

Role tertinggi operator platform.

Tanggung jawab:

- Mengelola package dan add-on global.
- Mengelola tenant provisioning manual.
- Mengatur billing dan payment integration.
- Mengelola API policy.
- Melihat global audit dan operational monitoring.

### Platform Operator

Role operasional internal platform.

Tanggung jawab:

- Membantu onboarding tenant.
- Melakukan support lintas tenant sesuai scope.
- Melihat status provisioning, billing, dan usage tanpa akses penuh ke data sensitif.

### HRD/PIC HR / Superadmin HR

Pemegang kuasa tertinggi operasional HRIS dalam satu perusahaan/tenant. Istilah Tenant Owner tidak dipakai sebagai aktor tenant HRIS karena di lapangan pemilik bisnis biasanya sudah memberi mandat pengelolaan kepegawaian kepada HRD/PIC HR.

Tanggung jawab:

- Mengelola employee, attendance, leave, payroll, reporting, dan settings dalam tenant.
- Mengelola konfigurasi tenant HRIS, admin bawahan, branch/site/client/project sesuai organization type.
- Melihat laporan tenant-level.
- Mengelola package/add-on tenant-local bila fitur tersebut diberikan oleh platform.

### Branch Admin

Admin cabang.

Tanggung jawab:

- Mengelola employee dan attendance dalam branch.
- Melihat report branch.
- Mengelola policy branch jika diizinkan.

### Client Admin

Admin dari Client Organization.

Tanggung jawab:

- Melihat workforce yang ditempatkan pada client terkait.
- Melihat attendance, patrol, report, dan performance dalam scope client.
- Tidak mengelola tenant billing.

### Project Manager

Pengelola project operasional.

Tanggung jawab:

- Mengelola assignment dan monitoring di project.
- Melihat performance project.
- Mengakses report project sesuai module.

### Site Supervisor

Supervisor site/lapangan.

Tanggung jawab:

- Monitoring attendance site.
- Review risk attendance jika diberi akses.
- Melihat patrol/site activity.

### HR Admin

Admin HR tenant.

Tanggung jawab:

- Employee management.
- Leave.
- Attendance administration.
- HR reports.

### Payroll Admin

Admin payroll.

Tanggung jawab:

- Payroll generation.
- Payroll approval/export sesuai permission.
- Melihat attendance payroll input sesuai scope.

### Employee

User self-service.

Tanggung jawab:

- Check-in/check-out.
- Melihat data attendance sendiri.
- Mengajukan leave/manual attendance.
- Melihat payroll slip bila module aktif.

## Module Access Control

Role permission tidak cukup untuk membuka fitur.

Feature access harus melewati:

```txt
Subscription Package
-> Module Access
-> Role Permission
-> Scope Validation
-> Feature Access
```

Contoh:

- HR Admin memiliki permission report, tetapi Advanced Reporting tetap tidak muncul bila package/add-on tidak aktif.
- HRD/PIC HR (`hr_superadmin`) adalah authority tenant HRIS penuh, tetapi tetap melewati package/module eligibility.
- Client Admin memiliki akses attendance, tetapi hanya untuk Client Organization miliknya.
- Employee hanya dapat melihat data self walaupun endpoint attendance tersedia.

## Package-Based Access

Package menentukan eligibility awal module.

Contoh:

- Basic membuka attendance basic dan employee management limited.
- HRIS Pro membuka leave dan payroll basic.
- Pro Plus Bundle membuka multi branch dan branch reporting di atas HRIS Pro.
- HRIS Enterprise membuka client/project/site hierarchy dan eligibility add-on enterprise.

## API Key Based Access

API key bukan user biasa.

API key harus diperlakukan sebagai integration principal dengan:

- Tenant scope.
- Module scope.
- Endpoint scope.
- Rate limit.
- Usage log.
- Revocation policy.

API key tidak boleh mengabaikan package, add-on, dan scope.

## Implementasi Phase 7

Phase 7 menambahkan foundation security yang tetap kompatibel dengan role lama.

Tenant dapat memiliki overlay permission per role melalui `tenant_role_policies`. Helper `_tenant_role_permissions(...)` menggabungkan permission dasar role dengan overlay tenant, lalu `_tenant_user_has_permission(...)` mengecek permission efektif user dalam tenant scope.

Scope enforcement tetap berlapis:

```txt
Tenant Resolution
-> Tenant Role Policy Overlay
-> Role Permission
-> Data Scope
-> Feature Action
```

Foundation ini sudah dipakai untuk akses dokumen sensitif dan menjadi basis untuk route guard enterprise berikutnya.

## Permission Matrix Awal

| Role | Platform Ops | Tenant Settings | Employee | Attendance | Leave | Payroll | Branch/Site | Client/Project | Guard Tour | Reporting | Billing | API Keys | Audit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Platform Owner | Full | Support | Support | Support | Support | Support | Support | Support | Configure | Global | Full | Full | Global |
| Platform Operator | Limited | Support | Support | Support | None | None | Support | Support | None | Limited | Limited | Limited | Limited |
| HRD/PIC HR / Superadmin HR | None | Full | Full | Full | Full | Full | Full | Full by org type | Manage if active | Full if active | Tenant | Manage if active | Tenant |
| HR Assistant | None | Manage by policy | Policy | Policy | Policy | Limited | Policy | Limited | Manage if active by policy | Reports by policy | View | None | Tenant |
| Branch Admin | None | None | Branch | Branch | Branch | View/Export by policy | Branch | None | Branch if active | Branch | None | None | Branch |
| Client Admin | None | None | Client view | Client view | None | None | Site view | Client view | Client if active | Client | None | None | Client |
| Project Manager | None | None | Project view | Project view | None | None | Project/Site | Project | Project if active | Project | None | None | Project |
| Site Supervisor | None | None | Site view | Site review | None | None | Site | None | Site if active | Site | None | None | Site |
| HR Admin | None | HR settings | Full | Full | Full | View | Branch/Site | Limited | None | HR reports | None | None | HR scope |
| Payroll Admin | None | Payroll settings | View | View | View | Full | Branch/Site | Limited | None | Payroll reports | None | None | Payroll scope |
| Employee | None | None | Self | Self | Self | Self view | None | None | Assigned task only | Self | None | None | Self |

Catatan:

- "Support" berarti akses platform untuk kebutuhan support harus dibatasi, diaudit, dan tidak otomatis setara HRD/PIC HR tenant.
- Matrix ini adalah rancangan awal, bukan implementasi final.
- Mapping role lama perlu dibuat sebelum coding route guard baru.
