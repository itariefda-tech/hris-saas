---
title: "Employee Data Tab 6 - Phase 13 Testing and Hardening"
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Employee Data Tab 6 - Phase 13 Testing and Hardening

Date: 2026-07-11

## Hardening Applied

- document uploads now validate file signatures in addition to extension, declared MIME, and size;
- traversal attempts are rejected for both slash styles before private document access;
- CSRF enforcement is regression-tested for multipart employee uploads;
- tenant and permission denial plus default sensitive-data masking are covered;
- directory/expiry indexes were reviewed and contract-expiry and tenant employee-number indexes added idempotently;
- query-plan coverage confirms the contract-expiry index is selected;
- employee filters have accessible names and Employee Data Tab 6 tabs update `aria-selected`;
- mobile breakpoint rendering receives a basic server-rendered smoke check.

## Test Coverage

`tests/test_employee_core7_phase13.py` covers permission, cross-tenant denial, masking, CSRF, MIME-signature spoofing, path traversal, idempotent schema setup, indexes/query plan, accessibility, and mobile markup.

The full Employee Data Tab 6 suite also covers service validation, APIs, document authorization, exports, and legacy employee behavior. Employee dashboard tests are used as the auth and attendance regression suite.

## Known Limitations

- Antivirus remains an asynchronous integration placeholder (`pending`).
- File signature checks identify the allowed container format but do not replace malware scanning or full content decoding.
- Accessibility coverage is a basic automated markup check, not a full assistive-technology audit.
- The pre-existing Employee V2 guardrail remains red because `static/js/employee_v2_pages.js` is 75,495 bytes against a 65,000-byte budget.
- The full Employee V2 dashboard suite has six pre-existing failures outside Employee Data Tab 6 (facility ordering, single-branch site fallback, job-title markup, CSS size budget, and dock CSS expectations). Phase 13 did not modify those surfaces. The targeted login/attendance regression subset passes.

## Verification Result

- Phase 10 + Phase 13 focused security tests: 6 passed.
- Combined Employee Data Tab 6 and Employee V2 run: 66 passed, 6 pre-existing Employee V2 failures.
- Targeted login/attendance regression: 5 passed.

## Next Step

Proceed to Phase 14 documentation and handover only after Phase 13 review.
