---
title: PT. PRIMA MAKMUR BITUNG Setup Payroll UAT deployment
document_type: evidence
status: ACTIVE
module: payroll
owner: payroll
last_verified: 2026-10-05
verified_against_commit: 0010126f1a8d
code_references:
  - templates/dashboard/admin_payroll.html
  - templates/dashboard/_payroll_design.html
  - static/js/payroll_setup_configuration.js
  - deploy.sh
---

# UAT deployment, PT. PRIMA MAKMUR BITUNG

## Release

The versioned Setup Payroll implementation and current `dev` changes were tested,
promoted and deployed on 5 October 2026. `dev` and `main` include the same
application commit `0010126f1a8d` at deploy time. The server checkout is clean at
that commit, the running image is `hris-saas-app:0010126f1a8d`, and `/healthz`
returns ready.

Pre-deploy `deploy.sh --preflight` passed Secret, Secure Cookie, Debug, Seed, Demo,
Feature Flags, Persistent Storage and Database checks. Deployment created a
consistent SQLite backup at
`/opt/hris-saas-data/backups/presensi-0010126f1a8d-20261005-142745.db` with
`integrity_check=ok` and zero foreign-key violations. Postflight database
`integrity_check=ok`; foreign-key violations remained zero. The script does not
run schema migrations or restore a database automatically. One connection reset
appeared during the startup wait, then health check passed and container became
healthy; no rollback was needed.

## Available UAT on VPS

**Correction from the subsequent authorized activation:** the source was already
present in the persistent `/data/payroll-setup` directory. This checkpoint checked
the application default directory; the application had not mapped the environment
setting into Flask config. See [storage activation](payroll-pmr-uat-storage-2026-10-05.md)
for the corrected diagnosis, migration, source defaults and later deployment.

After an authorized Payroll user signs in, they can review the shared Project
filter, Setup Payroll tab, title, scope alert and loading/error states. Selecting
the Bitung Site currently returns the fail-closed `PAYROLL_SETUP_NOT_READY`
state because the ignored `instance/private/payroll-setup/2/7.json` source file
is absent from the VPS. The rate form remains hidden, so rate review, saving,
reload persistence and Compensation approval are **not yet testable on VPS**.
Other Sites also remain unprepared.

Read-only postflight confirmed that these tables are absent:
`payroll_compensation_records`, `payroll_setup_configuration_revisions`, and
`payroll_setup_configuration_rate_links`. The release does not install them on
startup. No source rates or employee data were provisioned and no production
database row was changed by this deployment. The earlier read-only Payroll
preflight remains in [the previous checkpoint](payroll-pmr-preflight-2026-10-05.md).

The public Payroll URL returned HTTP 302 to the home/login page without an
authenticated session. No browser surface was available in the operator
environment, so authenticated live-page UAT has not been performed. The running
image is healthy, while the UI statements above are based on deployed templates,
route behavior and the read-only VPS state.

## Automated verification

After integrating both commits that advanced `origin/dev` during release prep:

- Payroll/configuration and dependency regression group: **111 passed**, 0 failed,
  0 skipped.
- Shared Project filter and Payroll browser smoke after the latest filter commit:
  **9 passed**, 0 failed, 0 skipped.
- `git diff --check` passed before publication.

Tests use local disposable fixtures. They do not prove authenticated VPS UI behavior,
install a production migration, approve tariff, validate statutory memberships, or
calculate final payroll.

## Next UAT gate

To test tariff entry and server persistence on VPS, a separate controlled step must
install the additive Compensation/Setup schema and provision the reviewed Site-bound
rate source. That step modifies persistent production resources and is not part of
this application deployment. Until it is authorized and completed, UAT is limited
to page shell, Project scope and fail-closed readiness behavior. Payroll final
calculation remains blocked by the statutory and approved-time findings in the
preflight checkpoint.
