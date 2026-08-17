---
title: Duty Coverage Phase 6.5 Canonical Naming
document_type: evidence
status: ACTIVE
module: shift-work-mode
concern: duty-coverage
owner: scheduling
last_verified: 2026-08-16
verified_against_commit: worktree
code_references:
  - app.py
  - services/duty_coverage.py
  - scripts/run-dev.sh
  - scripts/run-flask.sh
  - scripts/run-dev.cmd
  - scripts/run-flask.cmd
  - templates/dashboard/owner_console.html
  - templates/dashboard/admin_rosters.html
  - tests/test_duty_coverage_phase65_naming.py
  - docs/06-EXECUTION/active-roadmaps/duty-coverage.md
---

# Duty Coverage — Phase 6.5 Canonical Naming

Execution date: 2026-08-16
Implementation actor: Codex
Authorization: user instruction to execute Phase 6.5

## 1. Outcome

The active naming contract is now:

| Surface | Canonical value |
| --- | --- |
| User-facing child tab | `Penggantian` |
| User-facing heading | `Koordinasi Penggantian` |
| Technical domain | `Duty Coverage` |
| Python/JSON identifier | `duty_coverage` |
| Route segment | `duty-coverage` |
| Service | `services/duty_coverage.py` |
| Tables | `duty_coverage_*` |
| Permissions | `duty_coverage.*` |
| Global config/env | `DUTY_COVERAGE_ENABLED` |
| Independent feature key | `duty_coverage` |
| Tenant setting | `independent_feature_duty_coverage` |
| Active roadmap | `docs/06-EXECUTION/active-roadmaps/duty-coverage.md` |

No schema or endpoint rename was needed because service, tables, permissions, and
route already used the accepted Duty Coverage contract. This avoided an
unnecessary data-copy migration and compatibility route.

## 2. Active-Source Inventory and Refactor

The initial scan found 123 naming residues across runtime config, launchers, Owner
Builder, service messages, tests, and active documentation. Phase 6.5 normalized:

- application config and all Mac/Windows launchers;
- independent feature key and tenant setting;
- Owner Builder selectors and state binding;
- service, API error, notification, and UI copy;
- disposable test fixtures and canonical contract assertions;
- active roadmap filename, execution index, canonical status, and evidence docs;
- migration comments without changing the additive schema contract.

The final zero-residue scan covers runtime source, migrations, scripts, templates,
static assets, tests, canonical documents, active execution documents, and
non-archive evidence. Git history and `docs/90-ARCHIVE` remain untouched as audit
history.

## 3. Tenant 19 State Migration

The active tenant 19 entitlement was migrated in one SQLite transaction:

```text
tenant:19:independent_feature_duty_coverage = true
```

The superseded setting was deleted only after the canonical row was inserted.
The final database dump contains no old naming residue. SQLite
`PRAGMA integrity_check` returns `ok` and `PRAGMA foreign_key_check` returns zero
findings. No Employee, Assignment, Roster, Leave, Attendance, Timesheet, Payroll,
or Duty Coverage case row was changed.

## 4. Automated Verification

```text
Duty Coverage Phase 1–6.5:                 32 PASS, 0 FAIL, 0 SKIP in 179.70s
Owner Builder/Leave/Rotation dependencies: 50 PASS, 0 FAIL, 0 SKIP in 355.92s
Planned + emergency browser E2E:             2 PASS, 0 FAIL, 0 SKIP in 59.38s
Python compile / JavaScript syntax:          PASS
Mac launcher shell syntax:                   PASS
Active-source zero-residue regression:       PASS
SQLite integrity / foreign keys:             ok / 0 findings
Jinja template integrity:                     4 PASS, 0 FAIL, 0 SKIP
```

The browser gate uses disposable test databases and proves both planned and
emergency workflows still reach their persisted final states through the unchanged
Duty Coverage API routes.

## 5. Live Tenant 19 Verification

After restarting the development stack with `DUTY_COVERAGE_ENABLED=1`, live
Chromium verification through BrowserSync proved:

- HR Superadmin tenant 19 can open `Penggantian`;
- the heading is `Koordinasi Penggantian`;
- navigation remains `roster_tab=duty-coverage`;
- Owner Builder exposes only feature key `duty_coverage`;
- the tenant 19 toggle is checked and reports `Aktif`;
- feature state resolves `global_enabled=true`, `tenant_enabled=true`, and
  `enabled=true`.

## 6. Residual Boundary

- Git history and archive documents can still contain historical terminology by
  design; rewriting them would destroy provenance.
- Other deployments must set `DUTY_COVERAGE_ENABLED` and migrate their independent
  tenant entitlement before rollout. No compatibility alias is retained.
- PostgreSQL and hosted-environment migration remain unproven.
- The repository documentation validator still reports exactly five pre-existing
  Employee Import evidence-status findings; it reports no Duty Coverage naming,
  metadata, link, or authority finding.
- Phase 7 recovery/downstream enforcement remains not started.
