---
title: Leave
document_type: canonical
status: ACTIVE
module: leave
owner: leave
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references:
  - app.py
  - tests/test_leave_policy_toggle.py
---

# Leave

Leave owns tenant-scoped policies, employee requests, validation, approval/rejection state, and the approved-leave effect consumed by Attendance. Request creation does not itself block attendance; only the approved canonical state does.

Status is `PARTIAL` because the runtime lifecycle and tests exist while full operational/manual rollout evidence is not a repository-local fact.
