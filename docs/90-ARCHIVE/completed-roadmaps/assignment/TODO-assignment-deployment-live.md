---
title: "TODO - Assignment & Deployment Live Resume"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/assignment.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# TODO - Assignment & Deployment Live Resume

Last updated: 2026-07-11  
Current phase: Phase 0 - Audit and Safety Baseline, complete

## Goal

Build Assignment & Deployment as the authoritative, historical employee-placement module without reopening Employee Core 7 or breaking attendance, roster, payroll, leave, Employee V2, patrol, and reporting.

## Live Progress

- [x] Close Employee Core 7 scope at Phase 14.
- [x] Read existing hierarchy, tenant-scope, shift/work-mode, and Employee dependency records.
- [x] Audit assignment schema, pending assignment bridge, runtime helpers, and admin routes.
- [x] Map key consumers and compatibility fallbacks.
- [x] Record current-state risks and implementation guardrails.
- [x] Create phased Assignment & Deployment roadmap.
- [ ] Phase 1 - Finalize Data Contract.

## Files Produced

- `docs/90-ARCHIVE/superseded-audits/assignment/ASSIGNMENT_DEPLOYMENT_CURRENT_STATE_AUDIT.md`
- `docs/90-ARCHIVE/completed-roadmaps/assignment/ASSIGNMENT_DEPLOYMENT_ROADMAP.md`
- `docs/90-ARCHIVE/completed-roadmaps/assignment/TODO-assignment-deployment-live.md`

## Resume Notes

- Existing assignment is operational and remains the attendance/site anchor.
- Do not rewrite schema until Phase 1 contract is approved.
- `branch_id = site_id` in assignment creation is a documented high-risk compatibility defect; fix only with hierarchy-aware migration and tests.
- Preserve `employee_user_id` while adding a stable employee reference.
- Hard delete must be replaced by end/archive after dependency audit.
- Roster overrides assignment; assignment remains fallback.

## Recommended Next Step

Continue Phase 1 only: field dictionary, legacy mapping, validation rules, lifecycle state machine, and consumer migration matrix.

