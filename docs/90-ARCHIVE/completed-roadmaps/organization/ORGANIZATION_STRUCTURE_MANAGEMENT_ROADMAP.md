---
title: "Organization Structure Management Roadmap"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/organization.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Organization Structure Management Roadmap

## Domain Baseline

- [x] Branch/site decision locked: `site` adalah canonical runtime master untuk lokasi operasional.
- [x] `branch` diperlakukan sebagai business alias/compatibility term untuk `site`.
- [x] Tidak membuat master operational branch baru agar tidak terjadi duplikasi dengan `sites`.
- [x] Existing `branches` tetap dianggap legacy/provisioning scope sampai ada migrasi penamaan domain.

## Decision Matrix

| Area | Existing Runtime Source | Decision | Notes |
| --- | --- | --- | --- |
| Company / Legal Entity | `tenants`, `company_profiles` | Reuse | Tetap bagian domain Organization. |
| Branch / Site | `sites` | Reuse as canonical | Branch adalah alias bisnis dari site. |
| Legacy Branch | `branches` | Compatibility only | Tidak dipakai sebagai org placement runtime baru. |
| Organization Unit | `departments` | Extend | Menjadi compatibility source untuk unit hierarchy. |
| Position | `positions` | Extend | Menjadi position master dengan reporting line. |
| Job Level | `job_levels` | Extend | Ditambah code, hierarchy rank, status. |
| Grade | Not found as active master | Create `grades` | Dibutuhkan untuk compensation/payroll grade boundary. |
| Reporting Line | Partial employee/supervisor fields | Extend position reporting | `reports_to_position_id` sebagai structure source. |
| Org Chart | Not found | Build from units, positions, holders | Read model dari department/position/employment. |
| Employee Structure Assignment | `employee_employments` + text/id fields | Extend | Ditambah organization unit, grade, reports-to id. |

## ORG-1 - Audit Active Organization Components

- [x] Audit company/legal entity source.
- [x] Audit branch/site overlap.
- [x] Audit departments, positions, job levels.
- [x] Audit missing grade master.
- [x] Audit reporting line and org chart gap.
- [x] Document source-of-truth decisions.

## ORG-2 - Data Model And Compatibility

- [x] Extend `departments` as organization unit compatibility source.
- [x] Extend `positions` as position master with unit, grade, and reporting references.
- [x] Extend `job_levels` with hierarchy metadata.
- [x] Create additive `grades` table.
- [x] Extend `employee_employments` for structure assignment references.
- [x] Add tenant-aware indexes and uniqueness guards.
- [x] Add idempotent schema bootstrap in `_init_db()`.
- [x] Add regression tests for schema compatibility and branch/site baseline.

## ORG-3 - Backend And Routes

- [x] Add Organization Unit service foundation.
- [x] Add Job Level service foundation.
- [x] Add Grade service foundation with salary-range permission masking.
- [x] Add Position service foundation with reporting guard.
- [x] Add Organization Chart read service foundation.
- [x] Expose authenticated admin routes/API.
- [x] Add route-level permission and validation tests.
- [ ] Add audit event persistence integration if required by admin audit UI.

## ORG-4 - Management UI

- [x] Add Structure entry under the canonical Organization domain.
- [x] Add Organization Unit CRUD UI.
- [x] Add Position CRUD UI with reports-to selector.
- [x] Add Job Level and Grade management UI.
- [x] Keep existing sidebar/topbar/theme system unchanged.

## ORG-5 - Organization Chart

- [x] Add tree/chart admin page.
- [x] Show vacant/filled positions.
- [x] Add tenant/site filter if needed.
- [x] Add export/read-only view if required.

## ORG-6 - Movement Integration

- [x] Use organization unit/position/job level/grade ids in movement draft item validation.
- [x] Preserve display snapshots for historical movement records.
- [x] Add stale-data guard when organization structure changes before movement apply.
- [x] Review branch/site alias display in movement UI so admins see `Branch/Site` consistently.

## Current Recommendation

Organization Structure Management baseline sudah tuntas sampai ORG-6. Rekomendasi berikutnya adalah regression/handover ringkas atau melanjutkan domain lanjutan seperti effective-dated organization history jika dibutuhkan.
