---
title: ADR-002 Employee identity and lifecycle ownership
document_type: decision
status: ACTIVE
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes:
  - docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md
code_references:
  - services/employee/core_service.py
  - services/employee/validation.py
  - services/employee/permissions.py
  - migrations/20260710_employee_core7_phase2.sql
---

# ADR-002 — Employee Identity and Lifecycle Ownership

Status: Accepted  
Date: 2026-08-10  
Module: employee

## Context

Legacy employee rows, profile details, employment history, movement, rehire, and downstream assignments require stable identity and separate lifecycle records.

## Decision

Employee owns identity/profile/lifecycle. Internal relations use `employee_id`; business identity uses `employee_number`. Employment, movement, rehire, and effective-date behavior are owned by Employee services and dated/history tables.

## Consequences

Email remains contact/compatibility data. Downstream domains reference Employee rather than duplicating identity or rewriting lifecycle history.

## Prohibited Legacy Paths

- email as canonical employee identity;
- destructive replacement of employment history with one mutable status field;
- direct downstream writes that bypass Employee lifecycle validation.

## Supersedes

Blueprint and roadmap decisions embedded in Employee phase documents.

## Code Evidence

`services/employee/`, Employee migration/schema tables, and Employee regression tests.

