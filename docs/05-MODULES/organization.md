---
title: Organization
document_type: canonical
status: ACTIVE
module: organization
owner: organization
last_verified: 2026-09-01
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

Employee employment may reference organization masters. Assignment/deployment owns client/site/project placement and must not be folded into organization hierarchy. All lookups and mutations require tenant scope and backend validation.

Position is soft-deletable only when no active Employee employment and no child
Position reporting/parent relationship refers to it. Inactive or archived Position
records remain available for audit and reactivation in the master list, but are
excluded from Organization Chart totals and rendering.

Status is `PARTIAL` because the service foundation and tests exist, while complete browser persistence/permission coverage is only asserted when the relevant flows are exercised.

