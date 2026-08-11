---
title: Testing and Verification Governance Roadmap
document_type: execution
status: ACTIVE
module: testing
concern: testing-verification-governance
owner: quality-engineering
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references:
  - tests/
  - scripts/test_groups.py
  - scripts/validate_docs.py
  - tests/test_validate_docs.py
  - .github/workflows/attendance-payroll-canonical.yml
---

# Testing and Verification Governance Roadmap

## Purpose

This execution document is the single active plan for making repository testing portable, diagnosable, cost-aware, and explicit about what each result proves. It does not replace canonical domain rules and does not authorize business-logic changes.

## Why GitHub Actions usage can reach its limit

GitHub Actions has two distinct runner models:

- **GitHub-hosted runner**: GitHub supplies a fresh virtual machine. Standard runners are free and unlimited for public repositories. Private repositories receive a plan-dependent monthly allowance; usage beyond it is billed or blocked when no valid payment method/budget is available.
- **Self-hosted runner**: the repository owner supplies and maintains the machine. GitHub does not charge Actions minutes for the runner, but electricity, hardware, internet, security, updates, and availability remain the owner's responsibility.

Current official allowance examples are 2,000 minutes/month for GitHub Free and Free organizations, 3,000 for GitHub Pro and Team, and 50,000 for Enterprise Cloud. The allowance resets at the start of the billing cycle. Usage belongs to the repository/account owner, not the person who clicked Run.

Official references:

- [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)
- [GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
- [Self-hosted runners](https://docs.github.com/en/actions/concepts/runners/self-hosted-runners)
- [Viewing job execution time](https://docs.github.com/en/actions/how-tos/monitor-workflows/view-job-execution-time)

### Repository-specific consumption pattern

`.github/workflows/attendance-payroll-canonical.yml` currently defines two separate `ubuntu-latest` jobs:

1. `canonical-backend`, timeout 15 minutes;
2. `canonical-browser`, timeout 15 minutes, started after backend succeeds.

Each eligible push to `main` and each pull request that changes a listed path can start the workflow. Both jobs check out the repository, create a fresh Python environment, and install dependencies. The browser job additionally installs Playwright and Chromium with operating-system dependencies before running one E2E test.

GitHub rounds billable execution time per private-repository hosted job. Repeated pushes, manual reruns, failed dependency installations, browser downloads, and multiple jobs therefore accumulate usage. `concurrency.cancel-in-progress: true` reduces overlapping obsolete runs but does not refund work already executed.

A `startup_failure` before jobs/logs is different from a pytest failure. It indicates the hosted workflow did not reach application test execution; billing eligibility, budget, account/runner availability, or platform state must be checked before changing test code.

## Free and low-cost verification paths

### 1. Local pytest — primary free backend path

Run pytest on the existing development machine. There is no GitHub Actions minute charge; the cost is only local CPU, electricity, storage, and time.

Advantages:

- uses the actual checkout and installed tools;
- supports isolated `tmp_path` SQLite fixtures;
- failure can be diagnosed immediately;
- no external quota or repository visibility change.

Boundary: a local pass does not prove a clean Linux runner, hosted CI, or production deployment.

### 2. Local Playwright with installed Chrome — primary free browser path

Playwright can start the installed Chrome/Edge binary, run real clicks and network assertions, and verify database/reload persistence against a disposable local database.

Boundary: it proves the local browser/server environment, not all physical devices or deployed infrastructure.

### 3. Local subprocess rehearsal

Run Flask CLI/worker commands in a separate OS process against disposable data. This is appropriate for scheduler/auto-checkout retry, idempotency, and machine-readable CLI output.

Boundary: subprocess success does not prove that a production scheduler or worker has been registered.

### 4. GitHub public repository standard runner

Standard GitHub-hosted runners are free and unlimited for public repositories. This is not an acceptable cost workaround when source code, credentials, business rules, customer data, or commercial IP must remain private. Repository visibility is a product/security decision and requires owner approval.

### 5. GitHub self-hosted runner

A private repository can retain Actions orchestration while executing on an owner-managed Windows/Linux machine without GitHub-hosted minute charges.

Tradeoffs and controls:

- machine must be online and connected to GitHub over HTTPS;
- operating system, Python, browser, patches, logs, and cleanup are owner responsibilities;
- persistent workspaces can retain secrets or test data unless cleaned;
- use only for trusted private-repository code;
- isolate the runner account and working directory;
- do not expose a personal workstation to untrusted public pull requests;
- runner registration and workflow changes require explicit owner approval.

Self-hosted is free from GitHub minute billing, not zero-cost operations.

### 6. Other CI free tiers

Other providers may offer temporary free quotas, but they also have limits, policy changes, setup cost, and external-secret risk. They are not the default while local pytest/Playwright can provide stronger, self-contained evidence for this repository.

## Current repository test baseline

Verified locally on 2026-08-10:

- 101 `test_*.py` files;
- 737 tests collected;
- no central `pytest.ini`, `pyproject.toml` pytest section, or root `conftest.py`;
- 71 test files use `monkeypatch`;
- 64 use `tmp_path`;
- 61 call `create_app`;
- 54 call `_init_db`;
- 48 use SQLite connections;
- 7 contain Playwright browser flows.

The largest files include 130 tests in `test_workforce_saas_phase2_3_baseline.py`, 38 in `test_employee_dashboard_v2.py`, 38 in `test_work_mode_r0_observability.py`, and 30 in `test_operational_workflow_continuity.py`.

The full command collected 737 tests but exceeded a 20-minute local command limit without a pytest summary. This is `INCOMPLETE`, not a pass and not an assertion failure.

The focused governance/domain gate produced 48 passes and one environment failure. `tests/test_pkwt_domain.py::test_reference_workbook_is_readable` reads `/Users/ariefda/Downloads/pkwt.xlsx`, so it cannot run from this Windows checkout. The remaining PKWT tests passed when that external-file case was deselected.

An absolute-path audit also found `sys.path.insert(0, '/Users/ariefda/Documents/hris-saas')` in `tests/test_employee_field_mapping.py`. It may appear harmless when the repository root is already importable, but it is developer-specific, unnecessary environment coupling and must be removed or replaced with a repository-relative import setup under TEST-1.

## Evidence taxonomy

### Static/structural

Examples: Python compile, documentation links/metadata, Jinja references, `url_for`, duplicate route-method pairs, and JavaScript syntax.

Proves structure and wiring exist. Does not prove a business workflow or persistence.

### Unit/domain

Calls service/domain functions with in-memory or isolated fixtures. Proves validation, lifecycle, calculation, and transition rules inside that boundary.

Does not prove Flask route, permission, template, browser, or deployed infrastructure.

### Integration/API/database

Exercises Flask test client or CLI through service and temporary SQLite, then queries persisted state. Proves cross-layer contracts and tenant/permission behavior represented in the fixture.

Does not automatically prove browser JavaScript, reload UI, or production database parity.

### Browser E2E

Starts a real server/browser, authenticates, clicks UI, inspects network/console, verifies reload and database state, and asserts final domain authority.

This is required for claims that a user-visible critical flow works end to end.

### Subprocess/rehearsal

Runs the real CLI/worker process with isolated data and retry assertions. Proves process-level behavior, not platform registration.

### External/manual

Physical GPS/camera, real mobile/browser matrix, production scheduler, PostgreSQL/staging, proxy, secrets, and deployment evidence. These cannot be replaced by source assertions.

## Target execution groups

The goal is to run all 737 tests in diagnosable groups, not to reduce coverage.

### Group 1 — fast governance and structure

- documentation validator and its test;
- `py_compile`;
- Jinja/template integrity;
- static UI/route contract checks.

### Group 2 — employee and organization core

- Employee Core/lifecycle/movement/rehire;
- Organization;
- Assignment;
- PKWT, using repository-owned fixtures.

### Group 3 — scheduling

- Shift master and assignment migration;
- Work Mode R0-R8;
- roster and work-plan resolution;
- Rotation/Crew RCR1-RCR5.

### Group 4 — attendance-to-payroll

- Attendance event/calculation/correction/auto-checkout;
- Leave;
- Timesheet;
- Overtime;
- Payroll source/cutoff/report contracts.

### Group 5 — SaaS platform and optional operations

- tenant/package/module/access;
- onboarding/company profile;
- platform/operational readiness;
- reporting, communication, Patrol Ops, and API access.

### Group 6 — browser E2E

- Attendance-to-Payroll canonical browser flow;
- Employee V2/outsource browser smoke;
- Rotation/Crew UI/persistence flows;
- local device emulation.

Browser jobs run only after relevant backend groups pass.

### Group 7 — external verification

- deployment database and migration rehearsal;
- scheduler/worker registration;
- physical device and target-browser matrix;
- production observability and rollback evidence.

## Execution roadmap

### TEST-0 — Inventory and baseline

- [x] Count test files and collected tests.
- [x] Identify repeated setup mechanisms and browser tests.
- [x] Record full-suite timeout conservatively.
- [x] Isolate the PKWT external workbook dependency.
- [x] Document GitHub-hosted billing and free alternatives.

Status: **COMPLETE — 2026-08-10**.

Verification:

```text
python -m pytest --collect-only -q
737 tests collected in 0.84s

tracked test files: 101
presensi.db SHA-256 before/after collection: unchanged
B9A70EB5EB14895A80744670540E1E8621F9AB6BB091582FAFA3C4422D603F18
```

Recommendation / what's next: execute TEST-1 by replacing the two developer-specific absolute paths with a generated disposable XLSX fixture and repository-relative import setup, then run both affected test files in full.

### TEST-1 — Portable fixture foundation

- [x] Replace developer Downloads-path dependency with a generated `tmp_path` workbook.
- [x] Keep real customer workbook rehearsal separate from automated parser contract.
- [x] Search for other absolute personal paths: PKWT workbook and Employee Field Mapping `sys.path` were identified.
- [x] Remove or replace both developer-specific absolute paths without changing business expectations.
- [x] Ensure the generated fixture contains fictional data only and no customer secrets or personal data.

Status: **COMPLETE — 2026-08-10**.

Changes:

- `tests/test_pkwt_domain.py` now creates a minimal XLSX ZIP/XML fixture inside `tmp_path` and asserts the complete parsed row contract.
- `tests/test_employee_field_mapping.py` resolves the repository root from `__file__` and gives every `unittest.TestCase` a temporary patched `DB_PATH`.
- Search across `tests/test_*.py` reports zero `/Users/...` or Windows user-profile absolute paths.

Verification:

```text
python -m pytest tests/test_pkwt_domain.py tests/test_employee_field_mapping.py -q --tb=short
12 passed in 19.27s

absolute personal test paths: 0
repository-root presensi.db hash during isolated rerun: unchanged
```

Incident record:

- The first pre-isolation run passed 12 tests but changed the hash of repository-root `presensi.db` because Employee Field Mapping used the default `DB_PATH`.
- `presensi.db` is ignored/untracked, so Git has no baseline from which to reconstruct its exact prior binary state; no unsafe overwrite was attempted.
- After the fixture patch, the same 12 tests used disposable databases and the root database hash remained stable for the duration of the command.
- TEST-2 must check root-database hash around every group and treat any change as an isolation failure.

Recommendation / what's next: execute TEST-2 by generating a deterministic manifest for all 101 test files, reject missing/duplicate assignments, then run each group with timing and root-database hash guards.

### TEST-2 — Timing and split execution

- [x] Run each target group with `--durations=25` and `--tb=short`.
- [x] Record collected/passed/failed/skipped counts and duration per group (6 of 6 deterministic groups complete; 737 passed in total).
- [x] Stop on the first concrete failure in each group, fix only within approved scope, then rerun the group.
- [x] Confirm tests use disposable databases and do not modify repository-root `presensi.db` (all runs stable).

Status: **COMPLETE — 2026-08-12**.

Deterministic manifest:

```text
python scripts/test_groups.py --check
101 test files; every file assigned exactly once

fast:                  6 files /  18 tests
employee_organization: 39 files / 198 tests
scheduling:            19 files / 161 tests
attendance_payroll:    17 files /  90 tests
platform_operations:   14 files / 255 tests
browser:                6 files /  15 tests
total:                101 files / 737 tests
```

Group results:

```text {title="Group: Fast (Complete)"}
Fast
18 passed in 16.20s
repository-root presensi.db hash: unchanged during the command
```
```text {title="Group: Employee/Organization (Complete)"}
Employee/Organization
39 files / 198 passed / 0 failed / 0 skipped / 2 warnings
198 passed, 2 warnings in 821.75s (0:13:41)
repository-root presensi.db SHA-256 before/after:
08C6B179653F54CD7F506815D1A29E41587C2895C077B1E64C7B7EF017CAE1F2
root database stable: true
```

Repairs verified by the complete group:

- Employee CSV/XLSX actions and export-filter parity were restored through the canonical Employee page and routes.
- Employee list/create binder, accessibility labels, active-create lifecycle, Dashboard V2 policy/roster/navigation contracts, and asset/cache assertions were aligned with current runtime behavior.
- Employee employment-period indexes were restored to schema initialization, and the Stage 11 runbook assertion now targets its governed documentation location.
- ORG6 movement assertions now preserve Organization versus Assignment ownership: placement accepts `site_id`, while `job_title` is derived from the canonical employment position.
- Movement apply now checks the recorded Assignment baseline before mutation; a changed assignment fails instead of being overwritten. The focused ORG6 file passed `4 passed in 6.29s` before the complete-group rerun.
- Assertions were retained or made more specific; no failing behavior was hidden by deleting coverage.

Non-blocking warning:

- Two Phase 10 document tests report Python's `datetime.utcnow()` deprecation at `services/employee/core_service.py:4015`. This is technical debt, not a correctness failure in the verified group.

```text {title="Group: Scheduling (Complete)"}
Scheduling
19 files / 161 passed / 0 failed / 0 skipped
161 passed in 283.30s (0:04:43)
repository-root presensi.db SHA-256 before/after:
08C6B179653F54CD7F506815D1A29E41587C2895C077B1E64C7B7EF017CAE1F2
root database stable: true
```

Scheduling repairs verified by the complete group:

- SHIFT-R1C migration now resolves a tenant-scoped Work Mode Policy and writes its immutable version snapshot, resolution provenance, and publication timestamp into every migrated roster. A missing/invalid policy becomes a blocker finding instead of a partially valid roster.
- SHIFT-3 roster fixtures now use the canonical roster writer, preserving explicit policy/version snapshots while still verifying resolver provenance and tenant isolation.
- Stage 3 work-plan tests now select the ONSITE policy explicitly; canonical employee overlap remains rejected.
- Focused reruns passed: SHIFT-R1C `7/7`, SHIFT-3 `9/9`, and work-plan Stage 3 `4/4`.

```text {title="Group: Attendance/Payroll (Complete)"}
Attendance/Payroll
17 files / 90 passed / 0 failed / 0 skipped
90 passed in 223.83s (0:03:43)
repository-root presensi.db SHA-256 before/after:
08C6B179653F54CD7F506815D1A29E41587C2895C077B1E64C7B7EF017CAE1F2
root database stable: true
```

Attendance/Payroll repairs verified by the complete group:

- Stage 7 regression now proves the retired `ATTENDANCE_CANONICAL_WRITER_ENABLED=0` setting cannot disable mandatory canonical event writing; the legacy attendance row remains only as a compatibility projection.
- DS-9 runtime and test evidence now reference active ADR-005 instead of the archived legacy contract.
- ADR-005 records retirement contract `ds9.legacy_retirement.v1`: canonical writer mandatory, legacy Payroll preview/read-only, and retired controls cannot restore legacy authority.
- Focused reruns passed: Attendance Writer Stage 7 `4/4` and DS-9 legacy retirement `3/3`.

```text {title="Group: Platform/Operations (Complete)"}
Platform/Operations
14 files / 255 passed / 0 failed / 0 skipped
duration: 873.47s (14m 33s)
repository-root presensi.db SHA-256 before/after:
08C6B179653F54CD7F506815D1A29E41587C2895C077B1E64C7B7EF017CAE1F2
root database stable: true
```

Platform/Operations repairs verified by the complete group:

- stale fixtures now satisfy the canonical Company Profile onboarding prerequisite before testing unrelated dashboard behavior;
- tenant request approval tests follow direct trial provisioning, initial-admin creation, tenant persistence, and canonical provisioning audit events;
- dashboard assertions follow the current Organization and HR Management binder information architecture;
- single-branch policy UI no longer renders the outsourcing Client selector, while backend normalization remains tenant/site scoped;
- legacy Payroll V2 cutover controls remain retired and cannot restore work-plan or attendance-summary authority;
- the complete baseline file passed `132/132` before the full group run.

```text {title="Group: Browser (Complete)"}
Browser
6 files / 15 passed / 0 failed / 0 skipped
duration: 424.27s (7m 04s)
repository-root presensi.db SHA-256 before/after:
08C6B179653F54CD7F506815D1A29E41587C2895C077B1E64C7B7EF017CAE1F2
root database stable: true
```

Browser repairs and coverage verified by the complete group:

- leave and attendance-regularization lifecycle dates are relative to the execution date, so native HTML date validation no longer makes the test expire;
- Employee V2/outsource navigation, admin holiday/break CRUD, and lifecycle persistence passed in a real installed browser;
- fake camera/QR, denied GPS/camera, outside-geofence rejection, browser restart/session persistence, and local device emulation passed;
- canonical Attendance-to-Payroll browser flow revalidated final authority and persistence;
- Rotation/Crew preview, apply, retry, keyboard/theme, hard refresh/history, duplicate-submit protection, client-admin transfer, reload, and downstream payroll flows passed.

TEST-2 totals: `737 passed`, `0 failed`, `0 skipped` across six deterministic groups. Every group used disposable test data and preserved the repository-root database hash.

Recommendation / what's next: execute TEST-3 by classifying measured tests with explicit pytest markers before adding any central fixture or parallel execution. Priority: **medium**, because the suite is now green and isolated, while classification will make future local gates faster and more intentional. Marker-only classification is safe to implement directly; shared fixtures or parallelism still require a separate isolation review.

### TEST-3 — Test classification infrastructure

- [ ] Propose `pytest.ini` markers for `unit`, `integration`, `browser`, `external`, and `slow` based on measured behavior.
- [ ] Add central fixtures only where they preserve isolation and semantics.
- [ ] Do not enable parallel execution until global `DB_PATH`, ports, environment variables, and Flask state are proven isolated.

### TEST-4 — Local free release gate

- [ ] Define a repeatable PowerShell command/script that runs Groups 1-5 locally.
- [ ] Run Group 6 with installed Chrome/Edge and disposable databases.
- [ ] Store reports under `docs/07-EVIDENCE/regression-reports/`.
- [ ] Keep external/manual boundaries explicit.

### TEST-5 — Optional self-hosted Actions

- [ ] Obtain owner approval for runner registration and security model.
- [ ] Use a dedicated account/machine or isolated VM, not an unrestricted personal session.
- [ ] Route trusted private-repository jobs with explicit `self-hosted` labels.
- [ ] Add cleanup, log retention, secret protection, and offline behavior.
- [ ] Keep GitHub-hosted jobs disabled or narrowly scoped when budget is exhausted.

### TEST-6 — Completion and governance

- [ ] Demonstrate every collected test is assigned to exactly one primary group.
- [ ] Complete all local groups with recorded evidence.
- [ ] Publish browser and subprocess evidence separately.
- [ ] Update canonical module status only for behavior actually proven.
- [ ] Move this roadmap to completion evidence when no active testing-governance work remains.

## Acceptance criteria

- All 737 currently collected tests are mapped and runnable in bounded groups.
- A failed group identifies a concrete test/file within its time budget.
- No automated test depends on a developer-specific absolute path.
- Fast, backend, browser, subprocess, and external evidence are reported separately.
- Local backend/browser gates work without GitHub-hosted minutes.
- No test writes to tracked production-like data.
- Optional self-hosted runner has explicit approval and security controls.
- GitHub billing state is never presented as an application-test result.

## Next action

Execute TEST-3 by introducing explicit pytest classification markers from the measured six-group manifest, validating marker selection against all 737 collected tests, and avoiding shared global fixtures or parallel execution until their isolation is separately proven. Business expectations, workflow YAML, real-data mapping, physical-device checks, and runner registration still require separate explicit approval.
