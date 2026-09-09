---
title: Documentation Classification
document_type: evidence
status: HISTORICAL
module: documentation-governance
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references:
  - scripts/documentation_audit_inventory.py
---

# Documentation Classification

This classification records every pre-reorganization document exactly once.

| Class | Count | Authority rule |
|---|---:|---|
| CANONICAL | 18 | Superseded by the concise canonical set created in DOC-R5. |
| EXECUTION | 23 | Only Assignment and Rotation external-pilot concerns remain active. |
| EVIDENCE | 52 | Retained for verification; never implementation authority. |
| DECISION | 13 | Accepted portions are extracted into ADR; source files become historical. |
| REFERENCE | 66 | Useful supporting material; code and canonical docs remain authoritative. |
| ARCHIVE | 58 | Historical only; must never drive implementation. |
| DELETE-CANDIDATE | 0 | No tracked file qualified without further value/risk evidence. |

## Per-file classification

| Path | Topic | Class | Status | Replacement / disposition |
|---|---|---|---|---|
| `AGENTS.md` | repository | REFERENCE | ACTIVE | `AGENTS.md` |
| `DOCS_START_HERE.md` | repository | REFERENCE | ACTIVE | `DOCS_START_HERE.md` |
| `README.md` | repository | REFERENCE | ACTIVE | `README.md` |
| `SAAS_TRANSFORMATION_ROADMAP.md` | repository | EXECUTION | SUPERSEDED | `docs/90-ARCHIVE/completed-roadmaps/SAAS_TRANSFORMATION_ROADMAP.md` |
| `architecture.md` | repository | CANONICAL | SUPERSEDED | `docs/90-ARCHIVE/legacy-documentation/root-architecture.md` |
| `docs/README_DOCS_MAP.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/README_DOCS_MAP.md` |
| `docs/assignment/ASSIGNMENT_DEPLOYMENT_CURRENT_STATE_AUDIT.md` | assignment | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/assignment/ASSIGNMENT_DEPLOYMENT_CURRENT_STATE_AUDIT.md` |
| `docs/assignment/ASSIGNMENT_DEPLOYMENT_ROADMAP.md` | assignment | EXECUTION | ACTIVE | `docs/06-EXECUTION/active-roadmaps/assignment-deployment.md` |
| `docs/assignment/TODO-assignment-deployment-live.md` | assignment | EXECUTION | ACTIVE | `docs/90-ARCHIVE/completed-roadmaps/TODO-assignment-deployment-live.md` |
| `docs/attendance-payroll/ATTENDANCE_ARCHITECTURE.md` | attendance | CANONICAL | SUPERSEDED | `docs/90-ARCHIVE/legacy-documentation/attendance-payroll/ATTENDANCE_ARCHITECTURE.md` |
| `docs/attendance-payroll/ATTENDANCE_CORE_ENTERPRISE_ALIGNMENT_AUDIT_2026-08-02.md` | attendance | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/attendance-payroll/ATTENDANCE_CORE_ENTERPRISE_ALIGNMENT_AUDIT_2026-08-02.md` |
| `docs/attendance-payroll/CANONICAL_ATTENDANCE_PAYROLL_CONTRACT.md` | attendance | CANONICAL | SUPERSEDED | `docs/90-ARCHIVE/legacy-documentation/attendance-payroll/CANONICAL_ATTENDANCE_PAYROLL_CONTRACT.md` |
| `docs/attendance-payroll/PAYROLL_ATTENDANCE_CUTOFF_FLOW.md` | attendance | REFERENCE | ACTIVE | `docs/08-REFERENCE/attendance-payroll/PAYROLL_ATTENDANCE_CUTOFF_FLOW.md` |
| `docs/audits/ACCOUNT_TERMINOLOGY_AUDIT.md` | repository | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/audits/ACCOUNT_TERMINOLOGY_AUDIT.md` |
| `docs/audits/TODO_Audit_and_Improvement_Notes.md` | repository | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/audits/TODO_Audit_and_Improvement_Notes.md` |
| `docs/audits/readiness/POST_R1H_DOWNSTREAM_READINESS_AUDIT.md` | repository | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/audits/readiness/POST_R1H_DOWNSTREAM_READINESS_AUDIT.md` |
| `docs/employee/EMPLOYEE_CURRENT_STATE_AUDIT.md` | employee | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/employee/EMPLOYEE_CURRENT_STATE_AUDIT.md` |
| `docs/employee/EMPLOYEE_DATA_MAPPING.md` | employee | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/EMPLOYEE_DATA_MAPPING.md` |
| `docs/employee/EMPLOYEE_DATA_TAB6_DEDICATED_DETAIL_UI.md` | employee | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/EMPLOYEE_DATA_TAB6_DEDICATED_DETAIL_UI.md` |
| `docs/employee/EMPLOYEE_DEPENDENCY_MAP.md` | employee | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/EMPLOYEE_DEPENDENCY_MAP.md` |
| `docs/employee/EMPLOYEE_FIELD_DICTIONARY.md` | employee | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/EMPLOYEE_FIELD_DICTIONARY.md` |
| `docs/employee/EMPLOYEE_FIELD_LOGIC_PERSISTENCE_AUDIT.md` | employee | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/employee/EMPLOYEE_FIELD_LOGIC_PERSISTENCE_AUDIT.md` |
| `docs/employee/EMPLOYEE_MOVEMENT_STATUS_DEEP_AUDIT_2026-07-22.md` | employee | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/employee/EMPLOYEE_MOVEMENT_STATUS_DEEP_AUDIT_2026-07-22.md` |
| `docs/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_HANDOVER.md` | employee | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_HANDOVER.md` |
| `docs/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` | employee | EXECUTION | SUPERSEDED | `docs/90-ARCHIVE/completed-roadmaps/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` |
| `docs/employee/EMPLOYEE_PHASE10_DOCUMENT_MANAGEMENT.md` | employee | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/EMPLOYEE_PHASE10_DOCUMENT_MANAGEMENT.md` |
| `docs/employee/EMPLOYEE_PHASE11_COMPLETENESS_SUMMARY.md` | employee | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/EMPLOYEE_PHASE11_COMPLETENESS_SUMMARY.md` |
| `docs/employee/EMPLOYEE_PHASE12_SEARCH_FILTER_EXPORT.md` | employee | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/EMPLOYEE_PHASE12_SEARCH_FILTER_EXPORT.md` |
| `docs/employee/EMPLOYEE_PHASE13_TESTING_HARDENING.md` | employee | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/EMPLOYEE_PHASE13_TESTING_HARDENING.md` |
| `docs/employee/EMPLOYEE_PHASE14_DOCUMENTATION_HANDOVER.md` | employee | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/employee/EMPLOYEE_PHASE14_DOCUMENTATION_HANDOVER.md` |
| `docs/employee/EMPLOYEE_PHASE2_DATABASE_FOUNDATION.md` | employee | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/EMPLOYEE_PHASE2_DATABASE_FOUNDATION.md` |
| `docs/employee/EMPLOYEE_PHASE3_CORE_SERVICE.md` | employee | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/EMPLOYEE_PHASE3_CORE_SERVICE.md` |
| `docs/employee/EMPLOYEE_PHASE4_PERSONAL_UI_API.md` | employee | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/EMPLOYEE_PHASE4_PERSONAL_UI_API.md` |
| `docs/employee/EMPLOYEE_PHASE5_EMPLOYMENT.md` | employee | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/EMPLOYEE_PHASE5_EMPLOYMENT.md` |
| `docs/employee/EMPLOYEE_PHASE6_EDUCATION_EXPERIENCE.md` | employee | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/EMPLOYEE_PHASE6_EDUCATION_EXPERIENCE.md` |
| `docs/employee/EMPLOYEE_PHASE7_PAYROLL_FINANCE_PROFILE.md` | payroll | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/EMPLOYEE_PHASE7_PAYROLL_FINANCE_PROFILE.md` |
| `docs/employee/EMPLOYEE_PHASE8_LEGAL_COMPLIANCE.md` | employee | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/EMPLOYEE_PHASE8_LEGAL_COMPLIANCE.md` |
| `docs/employee/EMPLOYEE_PHASE9_ADD_ON.md` | employee | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/EMPLOYEE_PHASE9_ADD_ON.md` |
| `docs/employee/EMPLOYEE_VALIDATION_RULES.md` | employee | CANONICAL | SUPERSEDED | `docs/90-ARCHIVE/legacy-documentation/employee/EMPLOYEE_VALIDATION_RULES.md` |
| `docs/employee/EMPLOYEE_WORKFLOW_STAGE11_RUNBOOK.md` | employee | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/EMPLOYEE_WORKFLOW_STAGE11_RUNBOOK.md` |
| `docs/employee/Employee_Management_System_Roadmap.md` | employee | EXECUTION | SUPERSEDED | `docs/90-ARCHIVE/completed-roadmaps/employee/Employee_Management_System_Roadmap.md` |
| `docs/employee/TODO-employee-data-tab6-live.md` | employee | EXECUTION | SUPERSEDED | `docs/90-ARCHIVE/completed-roadmaps/employee/TODO-employee-data-tab6-live.md` |
| `docs/employee/nip/EMPLOYEE_NIP_GENERATOR_API.md` | employee | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/nip/EMPLOYEE_NIP_GENERATOR_API.md` |
| `docs/employee/nip/EMPLOYEE_NIP_GENERATOR_AUDIT.md` | employee | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/employee/nip/EMPLOYEE_NIP_GENERATOR_AUDIT.md` |
| `docs/employee/nip/EMPLOYEE_NIP_GENERATOR_COMPLETION_RECORD.md` | employee | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/employee/nip/EMPLOYEE_NIP_GENERATOR_COMPLETION_RECORD.md` |
| `docs/employee/nip/EMPLOYEE_NIP_GENERATOR_IMPLEMENTATION.md` | employee | REFERENCE | ACTIVE | `docs/08-REFERENCE/employee/nip/EMPLOYEE_NIP_GENERATOR_IMPLEMENTATION.md` |
| `docs/hr/pkwt/PKWT_API_CONTRACT.md` | pkwt | CANONICAL | SUPERSEDED | `docs/90-ARCHIVE/legacy-documentation/hr/pkwt/PKWT_API_CONTRACT.md` |
| `docs/hr/pkwt/PKWT_COMPLETION_RECORD.md` | pkwt | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/hr/pkwt/PKWT_COMPLETION_RECORD.md` |
| `docs/hr/pkwt/PKWT_CURRENT_STATE_AUDIT.md` | pkwt | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/hr/pkwt/PKWT_CURRENT_STATE_AUDIT.md` |
| `docs/hr/pkwt/PKWT_DATA_MAPPING.md` | pkwt | REFERENCE | ACTIVE | `docs/08-REFERENCE/hr/pkwt/PKWT_DATA_MAPPING.md` |
| `docs/hr/pkwt/PKWT_DOCUMENT_DATA_CONTRACT.md` | pkwt | CANONICAL | SUPERSEDED | `docs/90-ARCHIVE/legacy-documentation/hr/pkwt/PKWT_DOCUMENT_DATA_CONTRACT.md` |
| `docs/hr/pkwt/PKWT_IMPLEMENTATION_ROADMAP.md` | pkwt | EXECUTION | SUPERSEDED | `docs/90-ARCHIVE/completed-roadmaps/hr/pkwt/PKWT_IMPLEMENTATION_ROADMAP.md` |
| `docs/hr/pkwt/PKWT_IMPORT_SPECIFICATION.md` | pkwt | REFERENCE | ACTIVE | `docs/08-REFERENCE/hr/pkwt/PKWT_IMPORT_SPECIFICATION.md` |
| `docs/hr/pkwt/PKWT_NOTIFICATION_RULES.md` | pkwt | CANONICAL | SUPERSEDED | `docs/90-ARCHIVE/legacy-documentation/hr/pkwt/PKWT_NOTIFICATION_RULES.md` |
| `docs/integration/ASSIGNMENT_DATA_CONTRACT_IDENTITY_PLAN.md` | assignment | EXECUTION | SUPERSEDED | `docs/90-ARCHIVE/completed-roadmaps/integration/ASSIGNMENT_DATA_CONTRACT_IDENTITY_PLAN.md` |
| `docs/integration/ASSIGNMENT_DATA_QUALITY_REPORT_2026-07-18.md` | assignment | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/regression-reports/integration/ASSIGNMENT_DATA_QUALITY_REPORT_2026-07-18.md` |
| `docs/integration/ASSIGNMENT_INTEGRATION_CURRENT_STATE_AUDIT.md` | assignment | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/integration/ASSIGNMENT_INTEGRATION_CURRENT_STATE_AUDIT.md` |
| `docs/integration/ASSIGNMENT_MOVEMENT_ORGANIZATION_HANDOVER.md` | assignment | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/integration/ASSIGNMENT_MOVEMENT_ORGANIZATION_HANDOVER.md` |
| `docs/integration/ASSIGNMENT_MOVEMENT_ORGANIZATION_INTEGRATION_ROADMAP.md` | assignment | EXECUTION | SUPERSEDED | `docs/90-ARCHIVE/completed-roadmaps/integration/ASSIGNMENT_MOVEMENT_ORGANIZATION_INTEGRATION_ROADMAP.md` |
| `docs/integration/ATTENDANCE_CALCULATION_DRY_RUN_REPORT_2026-07-18.md` | attendance | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/migration-verification/integration/ATTENDANCE_CALCULATION_DRY_RUN_REPORT_2026-07-18.md` |
| `docs/integration/ATTENDANCE_CANONICAL_WRITER_STAGE7_REPORT_2026-07-18.md` | attendance | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/regression-reports/integration/ATTENDANCE_CANONICAL_WRITER_STAGE7_REPORT_2026-07-18.md` |
| `docs/integration/ATTENDANCE_CONTEXT_DATA_QUALITY_REPORT_2026-07-18.md` | attendance | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/regression-reports/integration/ATTENDANCE_CONTEXT_DATA_QUALITY_REPORT_2026-07-18.md` |
| `docs/integration/ATTENDANCE_CORRECTION_APPROVAL_DRY_RUN_LINKAGE_REPORT_2026-07-18.md` | attendance | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/migration-verification/integration/ATTENDANCE_CORRECTION_APPROVAL_DRY_RUN_LINKAGE_REPORT_2026-07-18.md` |
| `docs/integration/ATTENDANCE_DOWNSTREAM_CONTRACT_STAGE8_REPORT_2026-07-18.md` | attendance | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/regression-reports/integration/ATTENDANCE_DOWNSTREAM_CONTRACT_STAGE8_REPORT_2026-07-18.md` |
| `docs/integration/ATTENDANCE_EVENT_DATA_QUALITY_REPORT_2026-07-18.md` | attendance | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/regression-reports/integration/ATTENDANCE_EVENT_DATA_QUALITY_REPORT_2026-07-18.md` |
| `docs/integration/ATTENDANCE_STAGE9_REGRESSION_PARITY_HANDOVER_2026-07-18.md` | attendance | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/integration/ATTENDANCE_STAGE9_REGRESSION_PARITY_HANDOVER_2026-07-18.md` |
| `docs/integration/ATTENDANCE_TIME_SCHEDULING_CURRENT_STATE_AUDIT.md` | attendance | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/integration/ATTENDANCE_TIME_SCHEDULING_CURRENT_STATE_AUDIT.md` |
| `docs/integration/ATTENDANCE_TIME_SCHEDULING_INTEGRATION_ROADMAP.md` | attendance | EXECUTION | SUPERSEDED | `docs/90-ARCHIVE/completed-roadmaps/integration/ATTENDANCE_TIME_SCHEDULING_INTEGRATION_ROADMAP.md` |
| `docs/integration/WORK_PLAN_DATA_QUALITY_REPORT_2026-07-18.md` | reporting | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/regression-reports/integration/WORK_PLAN_DATA_QUALITY_REPORT_2026-07-18.md` |
| `docs/organization/ORGANIZATION_DOMAIN.md` | organization | CANONICAL | SUPERSEDED | `docs/90-ARCHIVE/legacy-documentation/organization/ORGANIZATION_DOMAIN.md` |
| `docs/organization/ORGANIZATION_STRUCTURE_MANAGEMENT_ROADMAP.md` | organization | EXECUTION | IN_REVIEW | `docs/90-ARCHIVE/completed-roadmaps/organization/ORGANIZATION_STRUCTURE_MANAGEMENT_ROADMAP.md` |
| `docs/shift/SHIFT_MANAGEMENT_CURRENT_STATE_AUDIT.md` | shift-work-mode | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/shift/SHIFT_MANAGEMENT_CURRENT_STATE_AUDIT.md` |
| `docs/shift/SHIFT_ROTATION_CREW_MIGRATION_ROLLBACK_RUNBOOK.md` | shift-work-mode | REFERENCE | ACTIVE | `docs/08-REFERENCE/shift/SHIFT_ROTATION_CREW_MIGRATION_ROLLBACK_RUNBOOK.md` |
| `docs/shift/SHIFT_ROTATION_CREW_OPERATOR_GUIDE.md` | shift-work-mode | REFERENCE | ACTIVE | `docs/08-REFERENCE/shift/SHIFT_ROTATION_CREW_OPERATOR_GUIDE.md` |
| `docs/shift/SHIFT_ROTATION_CREW_OUTSOURCE_IMPLEMENTATION_DESIGN.md` | shift-work-mode | EXECUTION | IN_REVIEW | `docs/06-EXECUTION/active-roadmaps/shift-rotation-crew-outsource.md` |
| `docs/shift/TODO-shift-workmode-payroll.md` | payroll | EXECUTION | SUPERSEDED | `docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md` |
| `docs/ui-ux/UI_UX_DEFAULT_ADMIN_DASHBOARD_RULES.md` | ui-ux | CANONICAL | SUPERSEDED | `docs/90-ARCHIVE/legacy-documentation/ui-ux/UI_UX_DEFAULT_ADMIN_DASHBOARD_RULES.md` |
| `docs/work-mode/WORK_MODE_CURRENT_STATE_AUDIT.md` | shift-work-mode | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/work-mode/WORK_MODE_CURRENT_STATE_AUDIT.md` |
| `docs/work-mode/WORK_MODE_R0_CONTRACT.md` | shift-work-mode | DECISION | ACTIVE | `docs/90-ARCHIVE/legacy-documentation/work-mode/WORK_MODE_R0_CONTRACT.md` |
| `docs/work-mode/WORK_MODE_R1_STRICT_RESOLUTION.md` | shift-work-mode | DECISION | ACTIVE | `docs/90-ARCHIVE/legacy-documentation/work-mode/WORK_MODE_R1_STRICT_RESOLUTION.md` |
| `docs/work-mode/WORK_MODE_R2_VERSIONED_POLICY.md` | shift-work-mode | DECISION | ACTIVE | `docs/90-ARCHIVE/legacy-documentation/work-mode/WORK_MODE_R2_VERSIONED_POLICY.md` |
| `docs/work-mode/WORK_MODE_R3_ROSTER_SNAPSHOT.md` | shift-work-mode | DECISION | ACTIVE | `docs/90-ARCHIVE/legacy-documentation/work-mode/WORK_MODE_R3_ROSTER_SNAPSHOT.md` |
| `docs/work-mode/WORK_MODE_R4_ATTENDANCE_SNAPSHOT.md` | attendance | DECISION | ACTIVE | `docs/90-ARCHIVE/legacy-documentation/work-mode/WORK_MODE_R4_ATTENDANCE_SNAPSHOT.md` |
| `docs/work-mode/WORK_MODE_R5_ENFORCEMENT_DECISION_TABLE.md` | shift-work-mode | DECISION | ACTIVE | `docs/90-ARCHIVE/legacy-documentation/work-mode/WORK_MODE_R5_ENFORCEMENT_DECISION_TABLE.md` |
| `docs/work-mode/WORK_MODE_R6_APPROVAL_CAPABILITY_DECISION.md` | shift-work-mode | DECISION | ACTIVE | `docs/90-ARCHIVE/legacy-documentation/work-mode/WORK_MODE_R6_APPROVAL_CAPABILITY_DECISION.md` |
| `docs/work-mode/WORK_MODE_R7_LEGACY_AUTHORITY_RETIREMENT.md` | shift-work-mode | DECISION | ACTIVE | `docs/90-ARCHIVE/legacy-documentation/work-mode/WORK_MODE_R7_LEGACY_AUTHORITY_RETIREMENT.md` |
| `docs/workforce-saas-core/00-product-positioning.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/00-product-positioning.md` |
| `docs/workforce-saas-core/01-saas-package-model.md` | saas-platform | CANONICAL | SUPERSEDED | `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/01-saas-package-model.md` |
| `docs/workforce-saas-core/02-tenant-and-organization-model.md` | organization | CANONICAL | SUPERSEDED | `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/02-tenant-and-organization-model.md` |
| `docs/workforce-saas-core/03-role-and-access-model.md` | repository | CANONICAL | SUPERSEDED | `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/03-role-and-access-model.md` |
| `docs/workforce-saas-core/04-module-access-control.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/04-module-access-control.md` |
| `docs/workforce-saas-core/05-api-key-subscription-model.md` | saas-platform | CANONICAL | SUPERSEDED | `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/05-api-key-subscription-model.md` |
| `docs/workforce-saas-core/06-payment-and-provisioning-flow.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/06-payment-and-provisioning-flow.md` |
| `docs/workforce-saas-core/07-data-model-impact.md` | repository | CANONICAL | SUPERSEDED | `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/07-data-model-impact.md` |
| `docs/workforce-saas-core/08-implementation-readiness-checklist.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/08-implementation-readiness-checklist.md` |
| `docs/workforce-saas-core/09-phase-1-foundation-record.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/09-phase-1-foundation-record.md` |
| `docs/workforce-saas-core/10-tenant-client-mapping-decision.md` | saas-platform | DECISION | ACTIVE | `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/10-tenant-client-mapping-decision.md` |
| `docs/workforce-saas-core/11-phase-2-3-target-data-model.md` | repository | CANONICAL | SUPERSEDED | `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/11-phase-2-3-target-data-model.md` |
| `docs/workforce-saas-core/12-tenant-scope-validation-spec.md` | saas-platform | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/12-tenant-scope-validation-spec.md` |
| `docs/workforce-saas-core/13-organization-hierarchy-spec.md` | organization | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/13-organization-hierarchy-spec.md` |
| `docs/workforce-saas-core/14-phase-2-3-execution-record.md` | repository | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/workforce-saas-core/14-phase-2-3-execution-record.md` |
| `docs/workforce-saas-core/15-phase-4-subscription-execution-record.md` | saas-platform | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/workforce-saas-core/15-phase-4-subscription-execution-record.md` |
| `docs/workforce-saas-core/16-phase-5-payment-execution-record.md` | repository | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/workforce-saas-core/16-phase-5-payment-execution-record.md` |
| `docs/workforce-saas-core/17-phase-6-api-platform-execution-record.md` | saas-platform | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/workforce-saas-core/17-phase-6-api-platform-execution-record.md` |
| `docs/workforce-saas-core/18-phase-8-operational-workforce-execution-record.md` | repository | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/workforce-saas-core/18-phase-8-operational-workforce-execution-record.md` |
| `docs/workforce-saas-core/19-phase-7-enterprise-security-execution-record.md` | security | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/workforce-saas-core/19-phase-7-enterprise-security-execution-record.md` |
| `docs/workforce-saas-core/20-phase-9-enterprise-scaling-execution-record.md` | repository | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/workforce-saas-core/20-phase-9-enterprise-scaling-execution-record.md` |
| `docs/workforce-saas-core/21-phase-9-1-audit-fix-execution-record.md` | repository | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/21-phase-9-1-audit-fix-execution-record.md` |
| `docs/workforce-saas-core/22-phase-10-route-guard-access-enforcement-plan.md` | patrol-ops | EXECUTION | SUPERSEDED | `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/22-phase-10-route-guard-access-enforcement-plan.md` |
| `docs/workforce-saas-core/23-phase-10-route-guard-access-enforcement-execution-record.md` | patrol-ops | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/workforce-saas-core/23-phase-10-route-guard-access-enforcement-execution-record.md` |
| `docs/workforce-saas-core/24-platform-owner-management-architecture.md` | saas-platform | CANONICAL | SUPERSEDED | `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/24-platform-owner-management-architecture.md` |
| `docs/workforce-saas-core/25-tenant-administration-architecture.md` | saas-platform | CANONICAL | SUPERSEDED | `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/25-tenant-administration-architecture.md` |
| `docs/workforce-saas-core/26-subscription-and-module-management.md` | saas-platform | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/26-subscription-and-module-management.md` |
| `docs/workforce-saas-core/27-enterprise-security-management.md` | security | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/27-enterprise-security-management.md` |
| `docs/workforce-saas-core/28-platform-management-route-mapping.md` | saas-platform | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/28-platform-management-route-mapping.md` |
| `docs/workforce-saas-core/29-phase-11-enterprise-management-foundation-execution-record.md` | repository | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/workforce-saas-core/29-phase-11-enterprise-management-foundation-execution-record.md` |
| `docs/workforce-saas-core/30-phase-12-legacy-route-guard-rollout-plan.md` | patrol-ops | EXECUTION | SUPERSEDED | `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/30-phase-12-legacy-route-guard-rollout-plan.md` |
| `docs/workforce-saas-core/31-enterprise-scope-validation-model.md` | repository | CANONICAL | SUPERSEDED | `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/31-enterprise-scope-validation-model.md` |
| `docs/workforce-saas-core/32-enterprise-route-audit-logging-model.md` | repository | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/32-enterprise-route-audit-logging-model.md` |
| `docs/workforce-saas-core/33-phase-12-legacy-route-guard-execution-record.md` | patrol-ops | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/workforce-saas-core/33-phase-12-legacy-route-guard-execution-record.md` |
| `docs/workforce-saas-core/34-phase-13-legacy-form-admin-blueprint-hardening-plan.md` | repository | EXECUTION | SUPERSEDED | `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/34-phase-13-legacy-form-admin-blueprint-hardening-plan.md` |
| `docs/workforce-saas-core/35-enterprise-audit-taxonomy-finalization.md` | repository | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/35-enterprise-audit-taxonomy-finalization.md` |
| `docs/workforce-saas-core/36-strict-scope-validation-hardening.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/36-strict-scope-validation-hardening.md` |
| `docs/workforce-saas-core/37-phase-13-hardening-execution-record.md` | repository | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/workforce-saas-core/37-phase-13-hardening-execution-record.md` |
| `docs/workforce-saas-core/38-enterprise-permission-matrix.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/38-enterprise-permission-matrix.md` |
| `docs/workforce-saas-core/39-role-module-scope-governance.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/39-role-module-scope-governance.md` |
| `docs/workforce-saas-core/40-support-access-and-impersonation-policy.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/40-support-access-and-impersonation-policy.md` |
| `docs/workforce-saas-core/41-subscription-and-api-key-governance.md` | saas-platform | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/41-subscription-and-api-key-governance.md` |
| `docs/workforce-saas-core/42-phase-14-permission-governance-execution-record.md` | repository | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/workforce-saas-core/42-phase-14-permission-governance-execution-record.md` |
| `docs/workforce-saas-core/43-phase-15-saas-admin-console-plan.md` | repository | EXECUTION | SUPERSEDED | `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/43-phase-15-saas-admin-console-plan.md` |
| `docs/workforce-saas-core/44-platform-owner-console-ui-map.md` | saas-platform | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/44-platform-owner-console-ui-map.md` |
| `docs/workforce-saas-core/45-tenant-admin-console-ui-map.md` | saas-platform | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/45-tenant-admin-console-ui-map.md` |
| `docs/workforce-saas-core/46-phase-15-admin-console-execution-record.md` | repository | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/workforce-saas-core/46-phase-15-admin-console-execution-record.md` |
| `docs/workforce-saas-core/47-saas-onboarding-lifecycle.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/47-saas-onboarding-lifecycle.md` |
| `docs/workforce-saas-core/48-organization-type-and-package-recommendation.md` | organization | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/48-organization-type-and-package-recommendation.md` |
| `docs/workforce-saas-core/49-tenant-provisioning-foundation.md` | saas-platform | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/49-tenant-provisioning-foundation.md` |
| `docs/workforce-saas-core/50-basic-trial-lifecycle-foundation.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/50-basic-trial-lifecycle-foundation.md` |
| `docs/workforce-saas-core/51-phase-16-1-onboarding-orchestration-execution-record.md` | repository | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/workforce-saas-core/51-phase-16-1-onboarding-orchestration-execution-record.md` |
| `docs/workforce-saas-core/52-end-to-end-demo-flow.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/52-end-to-end-demo-flow.md` |
| `docs/workforce-saas-core/53-regression-and-smoke-test-plan.md` | repository | EXECUTION | SUPERSEDED | `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/53-regression-and-smoke-test-plan.md` |
| `docs/workforce-saas-core/54-demo-readiness-summary.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/54-demo-readiness-summary.md` |
| `docs/workforce-saas-core/55-phase-16-2-final-stabilization-execution-record.md` | repository | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/workforce-saas-core/55-phase-16-2-final-stabilization-execution-record.md` |
| `docs/workforce-saas-core/56-tenant-registration-flow.md` | saas-platform | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/56-tenant-registration-flow.md` |
| `docs/workforce-saas-core/57-platform-tenant-request-core-update.md` | saas-platform | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/57-platform-tenant-request-core-update.md` |
| `docs/workforce-saas-core/57-tenant-registration-ui-map.md` | saas-platform | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/57-tenant-registration-ui-map.md` |
| `docs/workforce-saas-core/58-tenant-registration-execution-record.md` | saas-platform | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/completion-records/workforce-saas-core/58-tenant-registration-execution-record.md` |
| `docs/workforce-saas-core/59-package-tier-refactor-roadmap.md` | saas-platform | EXECUTION | IN_REVIEW | `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/59-package-tier-refactor-roadmap.md` |
| `docs/workforce-saas-core/60-package-tier-phase-0-audit-record.md` | saas-platform | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/60-package-tier-phase-0-audit-record.md` |
| `docs/workforce-saas-core/61-package-tier-phase-1-decision-options.md` | saas-platform | DECISION | ACTIVE | `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/61-package-tier-phase-1-decision-options.md` |
| `docs/workforce-saas-core/62-package-tier-phase-2-experience-profile.md` | saas-platform | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/62-package-tier-phase-2-experience-profile.md` |
| `docs/workforce-saas-core/63-package-tier-phase-3-dashboard-menu-masking.md` | saas-platform | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/63-package-tier-phase-3-dashboard-menu-masking.md` |
| `docs/workforce-saas-core/64-package-tier-phase-4-tool-builder-refactor.md` | saas-platform | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/64-package-tier-phase-4-tool-builder-refactor.md` |
| `docs/workforce-saas-core/65-package-tier-phase-5-route-guard-tightening.md` | saas-platform | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/65-package-tier-phase-5-route-guard-tightening.md` |
| `docs/workforce-saas-core/66-package-tier-phase-6-onboarding-recommendation-refactor.md` | saas-platform | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/66-package-tier-phase-6-onboarding-recommendation-refactor.md` |
| `docs/workforce-saas-core/67-package-pricing-alignment-decision-note.md` | saas-platform | DECISION | ACTIVE | `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/67-package-pricing-alignment-decision-note.md` |
| `docs/workforce-saas-core/68-package-tier-phase-8-optional-cutover.md` | saas-platform | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/68-package-tier-phase-8-optional-cutover.md` |
| `docs/workforce-saas-core/69-hris-core-authority-hierarchy-decision.md` | repository | DECISION | ACTIVE | `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/69-hris-core-authority-hierarchy-decision.md` |
| `docs/workforce-saas-core/70-vertical-add-on-patrol-guard-tour-decision.md` | patrol-ops | DECISION | ACTIVE | `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/70-vertical-add-on-patrol-guard-tour-decision.md` |
| `docs/workforce-saas-core/71-operational-workflow-continuity-audit-roadmap.md` | ui-ux | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/71-operational-workflow-continuity-audit-roadmap.md` |
| `docs/workforce-saas-core/72-operational-workflow-route-map.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/72-operational-workflow-route-map.md` |
| `docs/workforce-saas-core/73-outsource-enterprise-jinja-workflow-audit.md` | repository | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/73-outsource-enterprise-jinja-workflow-audit.md` |
| `docs/workforce-saas-core/74-production-readiness-hardening-followup.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/74-production-readiness-hardening-followup.md` |
| `docs/workforce-saas-core/75-production-cutover-hardening-execution.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/75-production-cutover-hardening-execution.md` |
| `docs/workforce-saas-core/76-employee-v2-performance-ux-audit-plan.md` | employee | EVIDENCE | HISTORICAL | `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/76-employee-v2-performance-ux-audit-plan.md` |
| `docs/workforce-saas-core/77-staff-ho-roadmap.md` | repository | EXECUTION | SUPERSEDED | `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/77-staff-ho-roadmap.md` |
| `docs/workforce-saas-core/78-tenant-company-profile-roadmap.md` | saas-platform | EXECUTION | SUPERSEDED | `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/78-tenant-company-profile-roadmap.md` |
| `docs/workforce-saas-core/79-shift-workmode-payroll-roadmap.md` | payroll | EXECUTION | IN_REVIEW | `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/79-shift-workmode-payroll-roadmap.md` |
| `docs/workforce-saas-core/80-documentation-classification-index.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/80-documentation-classification-index.md` |
| `docs/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md` | employee | EXECUTION | SUPERSEDED | `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md` |
| `docs/workforce-saas-core/README_WORKFORCE.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/workforce-saas-core/README_WORKFORCE.md` |
| `docs_lama/ADVANCED_REPORTING.md` | reporting | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/ADVANCED_REPORTING.md` |
| `docs_lama/API_SPEC_ENTERPRISE.md` | integration | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/API_SPEC_ENTERPRISE.md` |
| `docs_lama/ARCHITECTURE-Security_Guard System-HRIS_Enterprise.md` | patrol-ops | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/ARCHITECTURE-Security_Guard System-HRIS_Enterprise.md` |
| `docs_lama/AUDIT_LOG_POLICY.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/AUDIT_LOG_POLICY.md` |
| `docs_lama/AUDIT_PERFORMANCE_UIX.md` | ui-ux | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/AUDIT_PERFORMANCE_UIX.md` |
| `docs_lama/Attendance_Anti-Fraud_Audit_Scope.md` | attendance | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/Attendance_Anti-Fraud_Audit_Scope.md` |
| `docs_lama/CHECKIN_SUCCESS_STATUS.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/CHECKIN_SUCCESS_STATUS.md` |
| `docs_lama/DEBUG_CHECKIN.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/DEBUG_CHECKIN.md` |
| `docs_lama/DEPLOYMENT_CHECKLIST.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/DEPLOYMENT_CHECKLIST.md` |
| `docs_lama/ERD_ENTERPRISE.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/ERD_ENTERPRISE.md` |
| `docs_lama/FINAL_PRODUCTION_AUDIT.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/FINAL_PRODUCTION_AUDIT.md` |
| `docs_lama/MIGRATION_SQLITE_TO_MYSQL.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/MIGRATION_SQLITE_TO_MYSQL.md` |
| `docs_lama/PERSISTENT_STATE.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/PERSISTENT_STATE.md` |
| `docs_lama/RBAC_MATRIX.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/RBAC_MATRIX.md` |
| `docs_lama/README.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/README.md` |
| `docs_lama/README_DEV.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/README_DEV.md` |
| `docs_lama/RETENTION_POLICY.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/RETENTION_POLICY.md` |
| `docs_lama/ROADMAP — PHASE 15 (ENTERPRISE BILLING & CONTRACT).md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/ROADMAP — PHASE 15 (ENTERPRISE BILLING & CONTRACT).md` |
| `docs_lama/ROADMAP_AUDIT_INCIDENT_EMERGENCY_PATROL_OPS.md` | patrol-ops | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/ROADMAP_AUDIT_INCIDENT_EMERGENCY_PATROL_OPS.md` |
| `docs_lama/ROADMAP_Operational-Communication.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/ROADMAP_Operational-Communication.md` |
| `docs_lama/ROADMAP_PATROL_OPS_PRODUCTION_FIX.md` | patrol-ops | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/ROADMAP_PATROL_OPS_PRODUCTION_FIX.md` |
| `docs_lama/ROADMAP—PHASE16_HARDENING-SCALE.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/ROADMAP—PHASE16_HARDENING-SCALE.md` |
| `docs_lama/Roadmap_advance-reporting.md` | reporting | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/Roadmap_advance-reporting.md` |
| `docs_lama/agents.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/agents.md` |
| `docs_lama/architecture.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/architecture.md` |
| `docs_lama/audit_2_karena-lemot_v2.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/audit_2_karena-lemot_v2.md` |
| `docs_lama/domain-model.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/domain-model.md` |
| `docs_lama/employee_dashboard_v2_phase0_audit.md` | employee | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/employee_dashboard_v2_phase0_audit.md` |
| `docs_lama/employee_dashboard_v2_phase3_6_incremental_plan.md` | employee | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/employee_dashboard_v2_phase3_6_incremental_plan.md` |
| `docs_lama/employee_dashboard_v2_phase7_8_incremental_plan.md` | employee | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/employee_dashboard_v2_phase7_8_incremental_plan.md` |
| `docs_lama/employee_v2_frontend_boundary.md` | employee | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/employee_v2_frontend_boundary.md` |
| `docs_lama/glosarium.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/glosarium.md` |
| `docs_lama/patrol_test_matrix.md` | patrol-ops | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/patrol_test_matrix.md` |
| `docs_lama/push_deploy.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/push_deploy.md` |
| `docs_lama/qr_secret.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/qr_secret.md` |
| `docs_lama/register_issue.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/register_issue.md` |
| `docs_lama/roadmap-Fix_Guardtur_audit-FINALPRODUCTION.md` | patrol-ops | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/roadmap-Fix_Guardtur_audit-FINALPRODUCTION.md` |
| `docs_lama/roadmap-fix_temuan-audit-employee-v2.md` | employee | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/roadmap-fix_temuan-audit-employee-v2.md` |
| `docs_lama/roadmap-v2_rombak1group1dom.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/roadmap-v2_rombak1group1dom.md` |
| `docs_lama/roadmap.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/roadmap.md` |
| `docs_lama/roadmap_Guardt.md` | patrol-ops | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/roadmap_Guardt.md` |
| `docs_lama/roadmap_ai_analysis.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/roadmap_ai_analysis.md` |
| `docs_lama/roadmap_api_access_addon.md` | integration | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/roadmap_api_access_addon.md` |
| `docs_lama/roadmap_attendance_anti_fraud.md` | attendance | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/roadmap_attendance_anti_fraud.md` |
| `docs_lama/roadmap_audit_attendance_payroll.md` | attendance | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/roadmap_audit_attendance_payroll.md` |
| `docs_lama/roadmap_calender.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/roadmap_calender.md` |
| `docs_lama/roadmap_employee_dashboard_v2_security_first.md` | employee | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/roadmap_employee_dashboard_v2_security_first.md` |
| `docs_lama/roadmap_fix-patroli_ops.md` | patrol-ops | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/roadmap_fix-patroli_ops.md` |
| `docs_lama/roadmap_patroli_Ops.md` | patrol-ops | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/roadmap_patroli_Ops.md` |
| `docs_lama/roadmap_upgrade_hris.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/roadmap_upgrade_hris.md` |
| `docs_lama/root__README.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/root__README.md` |
| `docs_lama/tech_stack.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/tech_stack.md` |
| `docs_lama/template_investigasi.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/template_investigasi.md` |
| `docs_lama/templates__README.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/templates__README.md` |
| `docs_lama/tools__README.md` | repository | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/tools__README.md` |
| `docs_lama/ui_style-palet-color.md` | ui-ux | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/ui_style-palet-color.md` |
| `docs_lama/ui_style-table-default.md` | ui-ux | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/ui_style-table-default.md` |
| `docs_lama/upgrade_payroll.md` | payroll | ARCHIVE | ARCHIVED | `docs/90-ARCHIVE/legacy-documentation/upgrade_payroll.md` |
| `progress_updated_moudul_HRIS_Enterprise_outsource.md` | repository | EVIDENCE | HISTORICAL | `docs/07-EVIDENCE/regression-reports/progress_updated_moudul_HRIS_Enterprise_outsource.md` |
| `tutorial_prompt_audit.md` | repository | REFERENCE | ACTIVE | `docs/08-REFERENCE/audit/tutorial_prompt_audit.md` |
