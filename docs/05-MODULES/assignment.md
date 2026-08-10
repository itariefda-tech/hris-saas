---
title: Assignment and Deployment
document_type: canonical
status: ACTIVE
module: assignment
owner: assignment
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes:
  - docs/90-ARCHIVE/superseded-audits/assignment/ASSIGNMENT_DEPLOYMENT_CURRENT_STATE_AUDIT.md
  - docs/90-ARCHIVE/completed-roadmaps/integration/ASSIGNMENT_DATA_CONTRACT_IDENTITY_PLAN.md
code_references:
  - services/assignment.py
  - tests/test_assignment_data_quality_report.py
---

# Assignment and Deployment

Assignment owns tenant-scoped, dated deployment of an employee to client/site/project/operational context, including readiness and history. `services/assignment.py` contains the active repository/service boundary; `assignments` and `pending_employee_assignments` are the current persistence surfaces.

Employee owns identity/lifecycle and Organization owns structure. Movement may initiate assignment effects but does not replace the canonical assignment record. Work-plan and Attendance consumers must resolve through the governed assignment/roster contract.

Status is `PARTIAL`. Phase 0 audit is complete, but lifecycle states, pending convergence, UI/API completeness, consumer migration, and E2E persistence remain in the single active roadmap.

