---
title: "Enterprise Scope Validation Model"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Enterprise Scope Validation Model

## Scope Definition

| Scope | Definisi | Digunakan ketika |
| --- | --- | --- |
| GLOBAL | Platform-wide tanpa tenant tertentu | Platform Owner mengelola tenant/package/global setting |
| TENANT | Semua data dalam satu tenant | Tenant Owner/Admin melihat operasi tenant |
| CLIENT | Satu client organization dalam tenant | Client Admin atau outsourcing customer scope |
| BRANCH | Satu branch business unit | Branch Admin atau multi-branch tenant |
| PROJECT | Satu project/kontrak kerja | Workforce/project supervisor scope |
| SITE | Satu lokasi/site operasional | Site Supervisor, guard tour, attendance approval |
| SELF | Data user/employee sendiri | Employee dashboard dan self-service |

## Mapping ke Organization Type

| Organization type | Scope utama | Catatan |
| --- | --- | --- |
| Single Branch Company | TENANT, SITE, SELF | Branch/project dapat fallback ke tenant/site |
| Multi Branch Company | TENANT, BRANCH, SITE, SELF | Branch scope menjadi pembatas utama admin lokal |
| Outsourcing / Workforce Company | TENANT, CLIENT, PROJECT, SITE, SELF | Client organization dan site assignment menjadi boundary utama |

## Helper Validation

Phase 12 menambahkan helper tolerant:

- `_require_branch_scope`
- `_require_project_scope`
- `_require_site_scope`
- `_require_self_or_admin_scope`

Helper branch/project bersifat tolerant karena data branch/project legacy belum selalu lengkap. Jika branch/project belum tersedia, validation fallback ke tenant/site scope dan gap dicatat untuk Phase 14.

Phase 13 menambahkan mode `strict=True` pada helper scope. Strict mode dipakai pada route mutasi berisiko tinggi seperti employee form legacy dan AI client/site detail. Default tetap backward-compatible (`strict=False`).

## Tenant Boundary

Tenant A tidak boleh membaca data tenant B. Scope tenant divalidasi melalui `tenant_id` user, client, site, assignment, dan tenant API key. Route yang menerima `tenant_id` eksplisit harus menolak mismatch.

## Branch/Site Boundary

Branch/site scoped user tidak boleh melebar ke site lain. Untuk user client/site legacy, `client_id` dan `site_id` pada session/user tetap dipakai sebagai compatibility boundary sampai branch/project model sepenuhnya konsisten.

## Phase 14 Gap

- Project scope perlu validasi berbasis table project/assignment yang lebih lengkap.
- Branch scope masih fallback ke site untuk sebagian legacy data.
- Route blueprint form perlu migration guard bertahap agar redirect/error UX tetap stabil.
- Phase 13 sudah memulai strict site/client guard untuk employee legacy form dan AI detail; strict project penuh masih Phase 14 gap.

## Phase 14 Alignment

Permission final tidak mengubah scope rule. `manage_branch`, `manage_project`, `manage_site`, `manage_roles`, `manage_communication`, dan `manage_schedule` hanya sah setelah tenant, subscription, module, dan scope lolos.

Support operator tidak boleh memakai impersonation untuk melewati tenant isolation. Jika support actor berada di tenant A, target tenant harus tenant A, access harus punya expiry maksimal satu jam, dan event wajib masuk audit log.
