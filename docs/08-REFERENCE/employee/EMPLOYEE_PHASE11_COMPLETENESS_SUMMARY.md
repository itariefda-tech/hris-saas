---
title: "Employee Data Tab 6 - Phase 11 Completeness and Summary"
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Employee Data Tab 6 - Phase 11 Completeness and Summary

Date: 2026-07-11

## Scope

Phase 11 adds a permission-protected employee summary endpoint and UI tab. Completeness is calculated in `EmployeeSummaryService` across the six Employee Data Tab 6 classifications. Missing sections return an actionable instruction instead of raw fields.

The summary includes active contract, compliance expiring within 60 days, latest education and certification, and aggregate document verification status. Sensitive identity, finance, medical, and document storage values are excluded.

## API

`GET /dashboard/admin/employees/{employee_id}/summary`

## Performance

The service uses one fixed aggregate query plus one bounded compliance-expiry query. It does not query once per child record and limits expiring compliance output to five records.

## Tests

`tests/test_employee_core7_phase11.py` covers completeness rules, actionable missing data, summaries, expiry output, document counts, route permissions through the admin guard, and UI exposure.

## Next Step

Proceed to Phase 12 only after review. Phase 12 should add server-side search, combined filters, pagination, sorting, permission-aware export masking, and export audit.
