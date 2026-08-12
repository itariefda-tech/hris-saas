---
title: "Phase 12 Legacy Route Guard Execution Record"
document_type: evidence
status: HISTORICAL
module: patrol-ops
last_verified: 2026-08-10
verified_against_commit: 92ddc03
authority: evidence-only
---

> Evidence only. Verify current behavior against canonical documentation, code, schema, migrations, and tests.

# Phase 12 Legacy Route Guard Execution Record

## Scope

Phase 12 memperluas guard legacy route untuk payroll, attendance approval/manual correction, employee API, Guard Tour setup, AI/security route foundation, dan sensitive route audit logging.

## File Diubah

- `docs/90-ARCHIVE/completed-roadmaps/SAAS_TRANSFORMATION_ROADMAP.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/README_WORKFORCE.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/08-implementation-readiness-checklist.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/28-platform-management-route-mapping.md`
- `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/30-phase-12-legacy-route-guard-rollout-plan.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/31-enterprise-scope-validation-model.md`
- `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/32-enterprise-route-audit-logging-model.md`
- `docs/07-EVIDENCE/completion-records/workforce-saas-core/33-phase-12-legacy-route-guard-execution-record.md`
- `app.py`
- `tests/test_workforce_saas_phase2_3_baseline.py`

## Route Sudah Guarded

- `/api/payroll/generate`
- `/api/payroll/list`
- `/api/payroll/profile`
- `/api/payroll/latest-input`
- `/api/payroll/<id>`
- `/api/payroll/<id>/update`
- `/api/payroll/<id>/approve`
- `/api/attendance/manual`
- `/api/attendance/approve`
- `/api/attendance/reject`
- `/api/employees`
- `/api/admin/guard_tour/setup/route`
- `/api/admin/guard_tour/setup/checkpoints/create`
- `/api/admin/guard_tour/setup/routes/reset`
- `/api/admin/ai-analysis/summary`
- `/api/admin/ai-analysis/recalculate`
- `/api/admin/ai-analysis/run`

## Route Belum Guarded Penuh

- employee CRUD form legacy `/client/employees/*`;
- admin blueprint tenant configuration routes;
- subscription/API key management route family production;
- AI analysis detail/export/case route family;
- report/export route family;
- all employee create/update/delete audit taxonomy.

## Helper Dibuat/Diperluas

- `_require_permission` sekarang menerima satu atau beberapa permission key.
- `_require_scope` diperluas untuk `branch_id`, `project_id`, dan `site_id`.
- `_require_branch_scope`
- `_require_project_scope`
- `_require_site_scope`
- `_require_self_or_admin_scope`
- `_audit_sensitive_route_event`
- `_require_enterprise_route_guard`

## Permission Digunakan

- `view_payroll`
- `manage_payroll`
- `approve_requests`
- `manage_attendance`
- `manage_employees`
- `manage_employees_view`
- `view_patrol`
- `manage_guard_tour`
- `view_ai_analysis`
- `view_audit`
- `manage_security`
- `manage_subscription`
- `manage_api_keys`

## Scope Digunakan

- TENANT
- CLIENT
- SITE
- SELF/admin foundation
- BRANCH/PROJECT tolerant fallback

## Audit Event Ditambahkan

- `payroll_access`
- `payroll_update`
- `attendance_approval`
- `attendance_correction`
- `guard_tour_setup_change`
- `security_config_change`

## Test Result

- `python -m pytest tests\test_workforce_saas_phase2_3_baseline.py tests\test_api_access_feature.py tests\test_hris_flow_integrity.py tests\test_ai_analysis.py tests\test_phase16_hardening_scale.py -q`
  - Result: `85 passed in 161.77s`
- `python -m py_compile app.py`
  - Result: passed

## Remaining Gap Phase 13

- Rollout guard penuh ke employee CRUD form legacy dan admin blueprint.
- Project/branch scope strict validation setelah data model legacy lebih konsisten.
- Audit event taxonomy untuk employee create/update/delete dan subscription/API key production flow.
- UI messaging untuk denied module/package/permission.
- Threat model tenant isolation dan support access approval workflow.
