---
title: "HRIS Core Authority Hierarchy Decision"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# HRIS Core Authority Hierarchy Decision

## Status

Status: **approved as product decision**.

Tanggal keputusan: 2026-06-03.

## Keputusan

Untuk domain tenant HRIS, aktor kuasa penuh bukan Tenant Owner. Realita lapangan HRIS adalah pemilik bisnis/perusahaan sudah memberi mandat pengelolaan kepegawaian kepada HRD/PIC HR.

Karena itu, hirarki core tenant HRIS memakai `hr_superadmin` sebagai **HRD/PIC HR / Superadmin HR**. Istilah Tenant Owner tidak dipakai sebagai role tenant HRIS, agar tidak mencampur aktor legal/bisnis dengan aktor operasional kepegawaian.

Platform owner tetap ada sebagai aktor internal SaaS/platform dan tidak boleh dianggap sebagai tenant HRIS authority.

## Skema Final

### Single Branch

```txt
HRD/PIC HR / Superadmin HR
`-- Employee
```

Aturan:

- Admin awal single branch harus `hr_superadmin`.
- HRD/PIC HR punya kuasa penuh atas employee, attendance, leave, payroll, report, dan settings sesuai package/module aktif.
- Single branch tetap memiliki default site/work location untuk attendance, tetapi kompleksitas branch/site tidak menjadi menu utama.

### Multi Branch

```txt
HRD Pusat / Superadmin HR
`-- Branch Admin / Site Admin
    `-- Employee
```

Aturan:

- HRD pusat punya kuasa penuh atas semua branch/site dalam tenant.
- Branch/Site Admin adalah kuasa turunan yang diberikan oleh HRD pusat.
- Branch/Site Admin dapat diberi permission luas, tetapi scope-nya tetap branch/site tertentu kecuali eksplisit diberi kuasa lintas branch.

### Outsource / Workforce

```txt
HRD Provider / Superadmin HR
`-- Client Admin / PIC Client
    `-- Branch Admin / Site Admin
        `-- Employee
```

Aturan:

- HRD Provider punya kuasa penuh atas client, assignment, employee pool, dan operasional workforce sesuai package/module aktif.
- Client Admin/PIC Client mengelola employee dalam scope client yang diberikan.
- Branch/Site Admin mengelola lokasi/cabang client sesuai scope.

## Backend Mapping

| Organization type | Initial admin role | Meaning |
| --- | --- | --- |
| `single_branch` | `hr_superadmin` | HRD/PIC HR perusahaan single branch |
| `multi_branch` | `hr_superadmin` | HRD pusat dengan kuasa semua branch/site |
| `outsourcing_workforce` | `hr_superadmin` | HRD provider dengan kuasa client/workforce |

Role `admin_asistent`, `manager_operational`, `client_admin`, dan role lain adalah role turunan/operasional yang power-nya berasal dari permission dan scope. Role tersebut tidak menjadi admin utama tenant saat provisioning.

## Guard Principle

```txt
Package/module eligibility
-> HRIS hierarchy role
-> Permission
-> Tenant/client/branch/site scope
-> Action
```

`hr_superadmin` adalah authority tenant HRIS penuh, tetapi tetap tidak melewati package/module eligibility. Role turunan tidak boleh naik menjadi tenant-wide hanya karena permission bernilai true.
