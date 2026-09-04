---
title: ADR-003 Assignment is a separate dated domain
document_type: decision
status: ACTIVE
module: assignment
last_verified: 2026-09-03
verified_against_commit: 92ddc03
supersedes:
  - docs/90-ARCHIVE/completed-roadmaps/integration/ASSIGNMENT_DATA_CONTRACT_IDENTITY_PLAN.md
code_references:
  - services/assignment.py
  - tests/test_assignment_data_quality_report.py
---

# ADR-003 — Assignment Is a Separate Dated Domain

Status: Accepted  
Date: 2026-08-10  
Module: assignment

## Context

Employee identity and deployment to client/site/project have different lifecycles and downstream consumers.

## Decision

Assignment owns dated deployment, readiness, and historical convergence. Employee owns the person and employment lifecycle; Organization owns structure. Movement may request or trigger assignment changes but does not absorb Assignment ownership.

Organization `positions.id` is the single canonical Position identity across Employee
Employment and active Assignment. Every Position entry point submits that same ID.
The most recent successful write from Assignment, Employee Edit, inline Employee, or
another Employment service consumer atomically updates Employee Employment and the
current active Assignment (last write wins). `assignments.job_title` and
`employee_employments.position_name` remain compatibility/display labels derived from
the canonical Position; ended Assignment labels remain historical snapshots.

For operational placement terminology, `Site = Branch = Project`. `site_id` is the
canonical Assignment location identity; Branch, Project, and Penempatan are aliases
of that same Site, never additional deployment owners. Client remains separate. This
does not redefine the Organization Structure unit type `BRANCH` or other non-placement
uses of the words branch/project. Legacy branch/project master IDs remain compatibility
metadata until a separately approved data migration.

## Consequences

Attendance/work-plan consumers resolve assignment through the canonical service/data contract. Pending-assignment compatibility is migrated deliberately.

## Prohibited Legacy Paths

- storing deployment history only as mutable Employee profile fields;
- treating a movement request as the deployed assignment record;
- tenant-unsafe client/site lookup.

## Supersedes

Scattered assignment identity plans and duplicate roadmap statements.

## Code Evidence

`services/assignment.py`, assignment tables, integration and assignment tests.
