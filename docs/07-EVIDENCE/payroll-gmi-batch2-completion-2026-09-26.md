---
title: Real GMI Payroll Batch 2 Completion Local Evidence
document_type: evidence
status: HISTORICAL
module: payroll
owner: payroll
last_verified: 2026-09-26
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - migrations/20260926_payroll_compensation_batch2.sql
  - services/payroll_compensation.py
  - services/payroll_components.py
  - services/payroll_readiness.py
  - services/approval_routing/compensation.py
  - services/approval_routing/registry.py
  - tests/test_payroll_compensation_batch2.py
  - tests/test_payroll_batch2.py
---

# Penyelesaian teknis Batch 2 — local evidence

User authorized “lanjut Penyelesaian Batch 2”. Baseline dev eb11c6c with existing
uncommitted Batch 1/Batch 2 work preserved. This records engineering delivery of
compensation foundation/resolver/adapter/readiness, not acceptance of unresolved
company/statutory policy or production cutover. The
[active roadmap](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#penyelesaian-teknis-batch-2--implementation-checkpoint-2026-09-26)
remains the execution source. Earlier Batch 2 evidence describes the preceding
read-only checkpoint and is retained as history.

## Implemented scope

Seven additive tables, FK/scope/immutability/state/overlap guards; explicit schema
installer/reapply verifier; typed rate/Employee exception material revisions;
server catalogue snapshots; create/revise/cancel/submit/approve/reject; deterministic
request receipts; domain/routing atomic transaction and audit. Resolver reads dated
Assignment/Employment, approved baseline and exception, explicit supersession and
approval provenance. Readiness exposes only compensation revision/status, not rates.

Two compensation adapter registry types use existing admin_direct routing and
approve_requests plus approval.routine.decide. No permission/role grant added.
Compensation APIs are default-off under PAYROLL_COMPENSATION_ENABLED; submit/decision
also preserve APPROVAL_ROUTING_ENABLED. Policy missing/nonactive, routing legacy
fallback, unaccepted metadata, self/beneficiary approval and stale sources fail closed.
GET cannot create schema. No workbook/current-profile backfill to approved salary.

## Verification results

All mutation tests use isolated synthetic SQLite under workspace `.tmp/` through
`C:\Users\Administrator\.venv-presensi\Scripts\python.exe`.

- First foundation tests: **3 PASS, 0 FAIL, 0 SKIP** (17.98s).
- Extended domain gate: **5 PASS, 0 FAIL, 0 SKIP** (29.38s).
- First API/routing integration gate: **24 PASS, 1 FAIL, 0 SKIP** (147.47s).
  Root cause: new API fixture incorrectly inserted positions.code/status; canonical
  Position schema uses name/is_active. Fixed fixture and corrected existing
  readiness Position active check to is_active. No assertions weakened.
- Focused API rerun: **1 PASS, 0 FAIL, 0 SKIP** (14.58s).
- Extended foundation/concurrency/migration gate: **8 PASS, 0 FAIL, 0 SKIP** (57.72s).
- Combined regression command:
  `python -m pytest tests/test_payroll_compensation_batch2.py tests/test_payroll_batch2.py tests/test_payroll_batch1_safety.py tests/test_payroll_source_ds5.py tests/test_approval_routing_phase2_foundation.py tests/test_approval_routing_phase7_employee_movement.py -q`
  **43 PASS, 0 FAIL, 0 SKIP** (222.81s).

- Final changed-scope rerun: compensation foundation suite + API test with actual
  Flask test-client HTTP GET and independent routing-off guard:
  **9 PASS, 0 FAIL, 0 SKIP** (66.21s). No unresolved test failures remain.
- Python AST: **7 files PASS**. `git diff --check` PASS. Scoped Payroll documentation
  validation PASS; global validator retains 14 pre-existing violations in unrelated
  documents. Global documentation validation is not claimed green.

Counts across runs overlap; they are not summed as unique test cases.

Proven scenarios include immutable amount/history; same-key equivalent decimal
replay; same-key changed payload denial; default-off/schema-missing API behavior;
exact tenant/Site denial; pending cancel/invalidation and rejected revision retry;
approved baseline and per-Employee exception; historical source retained across
supersession; stale exception baseline and resolver revision; query_only resolution;
explicit zero-OT lock; self/beneficiary denial and revoked approver; no legacy fallback;
crash after domain write rolls back routing and domain; two connections approving
conflicting rates result in exactly one approval; raw overlap guard still blocks
when service overlap preflight is deliberately bypassed in a disposable test;
migration apply/reapply and index drift detection; integrity_check/foreign_key_check;
existing Payroll snapshot/tenant/action controls and DS5 authority regressions.

## Limits and next batch

This is backend/API delivery. No new browser UI or browser UAT is claimed; Payroll
Matrix/authoring is Phase G in Batch 3. Default catalogue remains PROPOSED and real
submit cannot accept it. Synthetic accepted metadata is injected server-side only in
tests; HTTP payload cannot approve a component or replace catalogue policy. Foundation
supports positive IDR MONTHLY rate; other treatment fails POLICY_REQUIRED instead of
inventing a business default. Daily source slices are not prorata/net calculation.
Readiness BASE check is not full run component selection or formula certification.

Schema was applied only to disposable fixture databases; no operational database,
real payroll import, live migration, push, deployment or production data mutation.
Existing uncommitted work remains intact. Full business-phase completion remains
1/15 until remaining policy acceptance/exclusion gates are satisfied; this does not
require another P1 documentation loop. Next requested delivery is **Batch 3**:
G1/read-only Matrix blueprint and synthetic calculation reference cases; statutory
formula activation remains gated by unresolved policy.
