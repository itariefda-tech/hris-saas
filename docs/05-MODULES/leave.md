---
title: Leave
document_type: canonical
status: ACTIVE
module: leave
owner: leave
last_verified: 2026-09-09
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - tests/test_leave_policy_toggle.py
---

# Leave

Leave owns tenant-scoped policies, employee requests, validation, approval/rejection state, and the approved-leave effect consumed by Attendance. Request creation does not itself block attendance; only the approved canonical state does.

Software status is `FUNCTIONAL`: request lifecycle, source-owned approval, Attendance effect, and paid/unpaid Payroll outcomes passed focused certification. Operational rollout remains separate from functional status.
