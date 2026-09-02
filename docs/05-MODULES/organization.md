---
title: Organization
document_type: canonical
status: ACTIVE
module: organization
owner: organization
last_verified: 2026-09-02
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/organization/ORGANIZATION_DOMAIN.md
  - docs/90-ARCHIVE/completed-roadmaps/organization/ORGANIZATION_STRUCTURE_MANAGEMENT_ROADMAP.md
code_references:
  - services/organization.py
  - organization/
  - tests/test_organization_domain_routing.py
---

# Organization

Organization owns tenant-scoped units, job levels, grades, positions, and chart relationships. `services/organization.py` is the extracted service boundary; admin routes/templates are consumers.

Tenant Organization masters are strictly private. Tenant-facing reads require an exact
physical `tenant_id` match; legacy rows with `tenant_id IS NULL` are not shared defaults
and must never appear in a newly provisioned tenant. Create commands derive tenant scope
from the authenticated actor, while update, status, delete, parent, level, grade, and
reporting references fail closed when the target belongs to another tenant. A newly
provisioned tenant starts with empty Units, Job Levels, Grades, Positions, and Chart.

Employee employment may reference organization masters. Assignment/deployment owns client/site/project placement and must not be folded into organization hierarchy. All lookups and mutations require tenant scope and backend validation.

Employee Directory resolves a referenced `organization_unit_id` (or legacy-compatible
`department_id`) to the current tenant-scoped Organization Unit name at read time. A
rename of a Unit therefore appears on the next List Employee read without rewriting
Employment history; the stored `department_name` remains only as a fallback for legacy
Employment rows that have no valid Unit reference.

Client master hanya mewajibkan `Nama Client` pada Create dan Edit karena nama tersebut
adalah identity operasional untuk membentuk Site/Project. Nama legal, alamat, email dan
telepon kantor, PIC, jabatan/telepon PIC, serta catatan bersifat opsional dan dapat
dilengkapi atau dikosongkan kemudian. Client minimal tetap tenant-scoped, aktif secara
default, dan langsung tersedia sebagai parent pada sumber pilihan Site; duplicate name
guard tetap berlaku di tenant yang sama.

Position is soft-deletable only when no active Employee employment and no child
Position reporting/parent relationship refers to it. Inactive or archived Position
records remain available for audit and reactivation in the master list, but are
excluded from Organization Chart totals and rendering.

Status is `PARTIAL` because the service foundation and tests exist, while complete browser persistence/permission coverage is only asserted when the relevant flows are exercised.
