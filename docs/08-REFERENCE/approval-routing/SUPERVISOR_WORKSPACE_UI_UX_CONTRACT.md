---
title: Supervisor Workspace UI/UX Contract
document_type: reference
status: ACTIVE
module: saas-platform
concern: approval-routing-delegation
phase: 5
verified_on: 2026-08-20
verified_against_commit: worktree
code_references:
  - app.py
  - templates/
  - static/
  - services/approval_routing/absence_coverage.py
  - docs/08-REFERENCE/approval-routing/DUTY_COVERAGE_LAYERED_DC_L4_UI_OPERATIONS.md
---

# Supervisor Workspace UI/UX Contract

## Scope and gate

This is the Phase 5 design contract for a future `/dashboard/supervisor` workspace.
It creates no route, template, API, redirect, permission grant, tenant policy, or
browser behavior. Phase 6 is the first implementation phase. All decision APIs must
remain server-authorized; hiding an action in the UI is never an access control.

## Information architecture

```text
Supervisor Workspace
├── Beranda
│   ├── Perlu tindakan saya
│   ├── Jatuh tempo / melewati SLA
│   ├── Diblockir atau dikembalikan
│   └── Ringkasan hari ini
├── Kotak Persetujuan
│   ├── Semua
│   ├── Izin & Cuti
│   ├── Kehadiran
│   ├── Penggantian
│   ├── Timesheet & Lembur
│   └── Perubahan Karyawan
├── Tim & Scope
├── Riwayat
└── Notifikasi & Profil
```

Default entry is `Perlu tindakan saya`, never all tenant tasks. Filters belong to the
inbox list; decision actions belong only to the task detail. Create forms, policy
administration, and Roster Apply are not part of this workspace.

## Desktop wireframes

```text
+---------------- Supervisor shell ----------------+
| Brand | Beranda | Kotak Persetujuan | Tim & Scope |
|        Riwayat | Notifikasi | Profil              |
+---------------------------------------------------+
| Summary: [need action] [overdue] [blocked]        |
+--------------------+------------------------------+
| Inbox filters      | Task detail                  |
| Type / scope / SLA | type + requester minimum     |
|                    | Client/Site + date + SLA     |
| Task rows          | domain summary panel         |
| type, scope, age,  | timeline + blocked reason    |
| blocker, status    | [Approve] [Reject]           |
+--------------------+------------------------------+
```

`Penggantian` detail shows case key, Client/Site, duty date/Shift, absent and
replacement minimum display, eligibility/consent summary, SLA, and timeline. It
does not show full contact/address, credentials, payroll, raw attachments, policy
authoring, or Roster mutation controls.

## Mobile wireframes

```text
+-------------------------------+
| Supervisor        [profile]   |
| [Need action] [Overdue]       |
| [filter] [type] [scope]       |
| ---------------------------   |
| Penggantian                   |
| Site · date · SLA             |
| blocker/status                |
| [Open task]                   |
| ---------------------------   |
| bottom nav: Home Inbox Scope  |
+-------------------------------+
```

Task detail is a full page or bottom sheet with one primary action region. Approve
and Reject use short confirmation modals; Reject requires reason code and bounded
note. No bulk approval. Cards, filters, and action sheet must remain usable at the
minimum supported mobile width without horizontal scrolling or clipped popovers.

## State and interaction contract

| State | Required UI behavior |
|---|---|
| Loading | Skeleton/card placeholders; actions disabled; no stale task decision |
| Empty | Explain there is no task assigned in current scope; preserve filters |
| Error | Redacted error, retry control, no fake success |
| Offline | Show offline/stale notice; do not queue an unverified decision |
| Stale revision | Preserve draft reason, refresh detail, require confirmation to retry |
| Blocked/no scope | Show cause and Admin/escalation guidance; no decision button |
| Delegated/takeover | Show assignee/timeline, never silently replace history |
| Success | Refresh task/detail/list from server; show immutable result summary |
| Invalidated | Explain material change and remove actionability after refresh |

Every decision sends expected routing and domain revisions plus request key. A reload
must reconstruct status/timeline from server projections; client state is not the
source of truth.

## Visibility and data minimization

| Persona | Workspace visibility | Explicit denial |
|---|---|---|
| Supervisor | assigned, pending, scope-valid task projection only | Admin policy/assignment, full Employee mutation, bank/payroll/restricted PII, Roster Apply |
| Kepala Regu | future contextual Employee task only, effective responsibility scope | Supervisor inbox, Admin, direct planned case mutation, Apply/emergency actions |
| Admin | existing operational surfaces plus audited routing controls | silent bypass of task prerequisite/history |

List projection is allowlisted: task key, type/label, requester minimum display,
Client/Site label, date, SLA/age, risk/blocker, and action availability. Detail adds
only decision-relevant domain data. Common projections never expose full email,
phone, address, attachment contents, government ID, medical, salary, or bank data.

## Accessibility and verification requirements

- Semantic heading hierarchy, labelled filters/actions, keyboard focus order, focus
  trap/return for modal, visible focus, sufficient contrast, and live status messages.
- Modal/action sheet cannot be clipped by overflow containers; Escape and explicit
  Cancel are available.
- Phase 6 must provide template/JS syntax, API integration, permission denial,
  desktop/mobile browser, keyboard, overflow, reload, stale/retry, and accessibility
  evidence for all critical paths.

## DC-L4 integration boundary

The future `Penggantian` task consumes the read-only DC-L2 projection and DC-L3
linked-state contract. Supervisor can decide only its assigned routing step;
Kepala Regu replacement/consent remains the coordinator command; Admin takeover,
Emergency review, and Apply remain their existing owner paths. See
`DUTY_COVERAGE_LAYERED_DC_L4_UI_OPERATIONS.md` for detailed lifecycle boundaries.
