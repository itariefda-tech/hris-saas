---
title: "Organization Domain"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/organization.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Organization Domain

## Canonical structure

```text
organization/
├── company/
├── clients/
├── locations/
└── structure/
```

The canonical Flask blueprint is `organization` with route prefix
`/admin/organization`.

| Area | Canonical route | Menu label |
| --- | --- | --- |
| Company | `/admin/organization/company` | Company Profile |
| Clients | `/admin/organization/clients` | Clients |
| Locations | `/admin/organization/locations` | Site/Branch |
| Structure | `/admin/organization/structure` | Structure |

The parent menu label is `Organization`.

## Controller and data ownership

The Organization blueprint delegates to the existing admin controllers during
the compatibility window. It does not copy controllers, services, models,
tables, foreign keys, or business rules. Templates are grouped under
`templates/organization/`.

Organization Structure browser requests use canonical endpoints under
`/admin/organization/structure/*`. The existing
`static/js/organization_structure.js` reads these URLs from server-rendered
template data and does not hard-code a legacy endpoint.

## Legacy compatibility

The following page routes remain available as temporary aliases:

| Legacy route | Canonical route |
| --- | --- |
| `/dashboard/admin/settings/company-profile` | `/admin/organization/company` |
| `/dashboard/admin/clients` | `/admin/organization/clients` |
| `/dashboard/admin/sites` | `/admin/organization/locations` |
| `/dashboard/admin/organization-structure` | `/admin/organization/structure` |

Legacy nested action/API routes remain registered as well. Responses and
post-action redirects use the canonical Organization URLs, so bookmarks and
existing integrations do not receive a 404 while new internal navigation no
longer creates legacy links.

## Security

Canonical endpoints reuse the admin blueprint guards. Permission and menu
visibility resolution maps each `organization.*` endpoint to its existing
admin permission contract. Tenant scoping and all controller-level guards stay
unchanged.
