---
title: PKWT
document_type: canonical
status: ACTIVE
module: pkwt
owner: hr-contracts
last_verified: 2026-09-22
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/superseded-audits/hr/pkwt/PKWT_CURRENT_STATE_AUDIT.md
  - docs/90-ARCHIVE/completed-roadmaps/hr/pkwt/PKWT_IMPLEMENTATION_ROADMAP.md
code_references:
  - services/pkwt.py
  - migrations/20260721_pkwt_domain.sql
  - tests/test_pkwt_domain.py
---

# PKWT

PKWT owns fixed-term employment contract data, validation, audit trail, document-related contract fields, and its Employee relationship. The active service is `services/pkwt.py`; explicit persistence is defined by `migrations/20260721_pkwt_domain.sql`.

The PKWT create form and list are presented together in the `PKWT` parent binder inside
the HR Management sidebar child `Assignment`. This navigation placement does not merge
PKWT with Assignment at the domain or persistence layer.

Project Workspace also exposes the same PKWT owner through the contextual route
`/dashboard/admin/projects/<site_id>/pkwt` (with the existing workforce shortcut kept as
an alias). Its employee and Assignment selectors, list API, detail API, transitions, and
document endpoints carry the selected `project_site_id`; the server resolves that value
against the authorized tenant and canonical `assignments.site_id` before reading or
writing. The Project Workspace remains an orchestration/context layer and does not create
a second PKWT writer.

Pada Project Workspace, PKWT memakai shell visual Project yang sama: ringkasan KPI
kontrak, panel authoring, filter daftar, detail, dan tabel horizontal. Label konteks
memakai Project tanpa mengubah kontrak API, scope `project_site_id`, atau owner
persistensi PKWT.

Status is `PARTIAL`: service/migration/test foundations exist; import, notification, document, and UI claims must be verified against runtime consumers before expansion.

Assignment convergence Phase E membekukan `employees.id` sebagai identitas legal
PKWT. `employee_contracts.employee_id` harus sama persis dengan
`assignments.employee_id`; email dan `employee_user_id` tidak boleh menjadi fallback.
Draft dapat disimpan sebelum tanggal lengkap, tetapi setelah `start_date` dan
`end_date` terisi, seluruh rentang PKWT harus berada di dalam satu periode Assignment
dan satu `employee_employment_periods` yang canonical. Aktivasi mengulang validasi
identity, status Assignment, dan periode. Historical PKWT tetap terbaca setelah
Assignment berakhir. User account tidak diperlukan untuk identitas legal PKWT dan
tetap menjadi concern login/Attendance terpisah.

Contract tersebut ikut lulus combined Phase F regression/local UAT tanpa mengubah
PKWT menjadi account-dependent atau melemahkan period containment.

## Terminology contract for operational placement

PKWT exposes `site-branch-project.v1`. For an Assignment-backed PKWT,
`Site = Branch = Project = Penempatan`: all four labels resolve to the same canonical
`assignments.site_id` and Site name. `Client` is displayed separately and is not a
Project alias. The API keeps `assignment.project` and `assignment.placement` as
compatibility output aliases, but both carry the canonical Site name; new consumers
must use `assignment.site_id` and `assignment.site`. The generated PKWT document and
workspace use the label `Site / Branch / Project`.

This contract is limited to operational placement. It does not merge legacy
`branches`/`projects` tables, Organization Structure `BRANCH`, or Work Information
project/division fields; changing those persistence meanings requires a separately
approved data migration.

Evidence: [Assignment downstream Phase E](../08-REFERENCE/assignment/ASSIGNMENT_DOWNSTREAM_PHASE_E.md)
dan [Assignment completion Phase F](../08-REFERENCE/assignment/ASSIGNMENT_PHASE_F_COMPLETION.md).
