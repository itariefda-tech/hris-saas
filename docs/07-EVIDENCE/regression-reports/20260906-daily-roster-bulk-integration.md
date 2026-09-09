---
title: Daily Roster Bulk Integration Verification
document_type: evidence
status: HISTORICAL
module: shift-work-mode
last_verified: 2026-09-06
---

# Daily Roster Bulk Integration

Canonical contract: [Shift and Work Mode](../../05-MODULES/shift-work-mode.md).

Bulk Shift no longer owns a binder tab or separate create form. Daily Roster owns
Per-employee/Bulk selection after Site. Bulk shows Employee name checkboxes within
the selected Client/Site/date, disables the single Employee field, and intersects
each selected Employee's eligible Shift choices. Preview and Apply retain the R1G
batch owner and write individual canonical `employee_rosters`. The old Bulk URL
opens Daily Roster; existing bulk API range/pattern consumers remain supported.

## Scope and environment

All mutations used disposable pytest SQLite fixtures with synthetic Employee and
User data. Chromium used local Flask servers; no operational database, production
infrastructure, deployment, or real employee data was used.

## Verification

Final result: **58 unique PASS, 0 unresolved FAIL, 0 SKIP**.

| Gate | PASS | FAIL | SKIP |
|---|---:|---:|---:|
| `test_shift_bulk_employee_management_r1g.py` + `test_daily_roster_shift_contract.py` | 12 | 0 | 0 |
| `test_daily_roster_bulk_mode.py` | 5 | 0 | 0 |
| Roster readiness UI + Employee R1B + publication P0 + resolver R1D + Attendance R1E | 35 | 0 | 0 |
| Copy progress UI + baseline `test_shift_workmode_phase7b_bulk_ui_markers` | 6 | 0 | 0 |

The HTTP test separately passed its correction rerun; Chromium also passed a final
expanded rerun with incompatible Shift intersection and recovery assertions.
Initial new-suite result was 3 PASS / 2 FAIL; the corrected full suite was 5 PASS.
Compilation, diff whitespace checks, and documentation links passed.

The targeted gates cover:

- Legacy bulk preview/apply, tenant isolation, Employee canonical identity, existing
  roster preservation, idempotent replay, Copy/Import compatibility, and the prior
  daily Shift hierarchy/status/month contracts.
- New daily bulk service/API: Assignment provenance, one common date/Shift/Work Mode,
  enforced Scheduled status, empty/foreign/zero scope and out-of-period rejection,
  Employee Shift overrides, stale setup rejection before apply, CSRF, and old-tab
  handoff to the integrated preview.
- Chromium: default Per-employee layout, mode toggle, disabled single selector,
  Employee-only labels, scoped select-all, Preview -> Apply -> persisted list,
  hard reload, mobile visibility, missing shared Shift rejection, recovery by
  narrowing Employee selection, and clearing stale selection after Client reset.
- Roster publication, Employee R1B, resolver R1D, Attendance compatibility R1E,
  readiness UI, Copy UI, and baseline Work Schedule navigation markers.
- Python compilation, `git diff --check`, and documentation link validation.

Initial new-suite failures were test assumptions: the canonical CSRF guard returns
403 (the test expected 400), and the browser correctly omits a foreign-tenant Client
(the test tried selecting it). Tests now assert 403, assert that foreign Client is
absent, and use clearing the current Client to exercise selection reset. The first
browser run had already completed Preview -> Apply -> reload before that last check.
No authorization or tenant guard was weakened.

Legacy UI assertions were updated to the explicitly requested integrated layout;
Copy/Import/Lock contracts and behavioral bulk tests remain asserted.

## Limits and next checkpoint

Local SQLite/Chromium evidence does not prove PostgreSQL or production rollout.
The integrated UI schedules one selected date and common Shift; legacy range/pattern
API support remains. As with the existing batch owner, apply reports per-row failures;
this change does not introduce a new batch transaction policy.
Next: P2 local operator UAT for mode switching and Employee selection, safe with
synthetic data and without production access.
