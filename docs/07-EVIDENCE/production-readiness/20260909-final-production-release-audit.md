---
title: Final Production Release Audit 2026-09-09
document_type: evidence
status: HISTORICAL
module: saas-platform
last_verified: 2026-09-09
verified_against_commit: 5e3724f
supersedes: []
code_references:
  - docs/00-CURRENT-APPLICATION-MAP.md
  - docs/07-EVIDENCE/documentation-audit/20260909-documentation-consolidation.md
  - docs/07-EVIDENCE/authority-audit/20260909-core-authority-writer-audit.md
  - docs/07-EVIDENCE/functional-certification/20260909-core-hris-functional-certification.md
  - docs/07-EVIDENCE/production-readiness/20260909-production-readiness-audit.md
  - docs/07-EVIDENCE/production-readiness/20260909-operational-release-conditions.md
  - deploy.sh
  - Dockerfile
---

# Final Production Release Audit — 2026-09-09

Repository: `hris-saas`

Branch/HEAD: `dev` / `5e3724f` plus uncommitted audited worktree

# FINAL DECISION — GO WITH CONDITIONS

The certified Core HRIS is functionally and architecturally ready. No later Task 4
change altered its business calculations, authority chain, approval rules, lifecycle,
or schema. Production operations tooling is implementation-ready and locally verified.

The release cannot receive unconditional GO because there is no owner-signed Manual
Operational UAT record, the release changes are not yet a clean immutable `main`
commit, and target-host preflight, remote backup, timers, and the new health contract
have not been evidenced on the actual host. These are finite activation conditions;
they do not require reopening Core HRIS implementation.

## 1. Final status matrix

| Gate | Result | Evidence | Blocker? |
|---|---|---|---|
| Documentation | PASS | Consolidation evidence; final validator 389 files/0 violations | No |
| Canonical Authority | PASS | Task 2: 21 concepts, 0 dangerous parallel authorities after remediation | No |
| Core Functional | PASS | Task 3: eight core domains and three golden flows certified | No |
| Manual UAT | INCOMPLETE | No final owner/operator acceptance artifact found | **Condition** |
| Production Env | IMPLEMENTATION READY / TARGET PENDING | Safe template and explicit preflight; no actual-server PASS output | **Condition** |
| Persistence | CONTRACT PASS / TARGET UNPROVED | `/data` paths and mount contract verified in code; no host mount evidence | **Condition** |
| Backup | COMMAND READY / REMOTE PENDING | SQLite-safe DB+file snapshot and remote verification rehearsal pass | **Condition** |
| Restore | READY | Disposable restore and operator procedure pass; live destructive restore not required | No |
| Scheduler | UNITS READY / HOST PENDING | Allowlisted locked wrapper and systemd timers; no target `systemctl` evidence | **Condition** |
| Health | SOURCE PASS / PUBLIC OLD RELEASE | Local `/healthz` covered; public `/healthz` returned 404 | **Condition** |
| Proxy/TLS | PARTIAL PASS | HTTPS/root 200, certificate verification clean, HTTP 301 to HTTPS; backend binding/upload/headers unproved | **Condition** |
| Security | SOURCE PASS / DEPLOY CONDITION | New preflight and redacted health ready; public old `/health` still exposes operational keys | **Condition** |
| Rollback | PASS | Immutable image rollback separated from DB and file restore | No |

## 2. Core and authority continuity

The accepted production chain remains:

```text
Employee -> Assignment -> employee_rosters
-> attendance_events -> attendance_calculations
-> approved/locked Timesheet
-> approved Overtime + locked period
-> Payroll
```

| Domain | Final software status | Manual qualifier |
|---|---|---|
| Employee | FUNCTIONAL | Owner lifecycle acceptance pending only if not already completed |
| Assignment | FUNCTIONAL | Owner dated-placement acceptance pending only if not already completed |
| Roster | FUNCTIONAL | Manual operator/publication UAT pending |
| Attendance | FUNCTIONAL | Physical GPS/camera/QR/device UAT pending |
| Leave | FUNCTIONAL | Owner UAT evidence not supplied; include attachment persistence scenario |
| Timesheet | FUNCTIONAL | Owner review/lock acceptance not supplied |
| Overtime | FUNCTIONAL | Owner policy/approval acceptance not supplied |
| Payroll | FUNCTIONAL | Manual operator/policy acceptance pending |

Task 4A changed only health, persistent file placement, logging/config guards, and
authenticated file delivery. The Leave attachment path moved to persistent storage;
status/approval/calculation behavior did not change. Task 4B changed only operational
templates/scripts/tests/docs. No Task 3 certification scenario is invalidated.

## 3. UAT evidence gate

Classification: **INCOMPLETE**.

The evidence tree contains historical/local UAT for individual older concerns and an
excluded Project Workspace UAT, but no 2026-09-09 owner acceptance covering the intended
release matrix: Roster, physical Attendance/GPS/selfie/QR, Leave, Timesheet, Overtime,
Payroll, and representative role/access behavior. Those scenarios are not promoted to
PASS by inference.

Required closure evidence is one owner record stating either `ACCEPTED` or
`ACCEPTED WITH MINOR ISSUES`, with material failures explicitly absent or resolved.

## 4. Target host and public runtime observation

Read-only public observation at 2026-09-09 16:09 WIB:

| Probe | Observed result |
|---|---|
| `https://app.feira.my.id/` | HTTP 200; TLS verification result 0; login application reachable |
| `http://app.feira.my.id/` | HTTP 301 to HTTPS |
| Public security headers | `nosniff`, frame deny, referrer and permissions policies present |
| `https://app.feira.my.id/healthz` | HTTP 404 |
| `https://app.feira.my.id/health` | HTTP 200 with old operational key set including `database_path` |
| Edge/proxy | Cloudflare observed; origin loopback binding and upload limit not externally proved |

Conclusion: DNS, HTTPS, redirect, proxy reachability, and login surface work for the
currently deployed version. The 404/redaction mismatch proves the new release has not
yet replaced that public runtime. It must be deployed before the public health and
security conditions can pass.

No credential, authenticated session, production data mutation, server shell, DNS,
proxy, container, systemd unit, or remote backup was used in this observation.

## 5. Release scope lock

### Included core scope

- Authentication and session controls;
- Organization, Employee, Assignment;
- Work Rules, Roster, Attendance;
- Leave, Timesheet, Overtime, Payroll;
- PKWT and Basic Reporting only when owner-approved for this rollout.

### Controlled/default-off

- Mobile API;
- Approval Routing;
- Duty Coverage;
- Employee Import unless explicitly enabled with cleanup timer;
- advanced/non-core add-ons and optional monitor/SLA/report jobs.

### Excluded

- Project Workforce / Project Workspace WIP.

Presence in code, tests, or historical evidence does not grant rollout approval.

## 6. Release blockers

These conditions must close before changing the decision to GO:

1. **Create the release artifact:** stage only intended Task 1–5 files, review the dirty
   worktree, commit to `dev`, promote through the repository's `dev -> main` process,
   and prove production checkout is clean/equal to `origin/main`.
2. **Owner UAT acceptance:** record `ACCEPTED` or `ACCEPTED WITH MINOR ISSUES` for the
   critical UAT matrix. Any material failure must be resolved before release.
3. **Actual-host preflight:** run `deploy.sh --preflight` against the server `.env` and
   persistent root; retain only the PASS output, never secret values.
4. **Off-host recovery:** run the configured encrypted/durable backup until database,
   files, integrity, transfer, and remote verification all report PASS; record the
   archive/checksum and named restore owner.
5. **Required timers:** enable and prove recent successful runs for auto-checkout and
   effective-date processing when those behaviors are in scope, Employee Import cleanup
   only when Import is enabled, and the off-host backup timer. Unused optional timers
   remain disabled.
6. **Deploy and postflight:** deploy the immutable new image; require container healthy,
   DB integrity/FK-delta PASS, public `/healthz` HTTP 200, `/health` redacted, minimal
   authorized login/upload-download smoke, HTTPS redirect, and proxy upload/header
   checks.

## 7. P0/P1 and post-go-live separation

P0 open: **0**.

P1 software implementation blocker open: **0**.

P1 release/acceptance conditions open: **6**, exactly the finite list above.

Post-go-live P2 hardening, not a blocker for controlled release after conditions close:

1. bind generic private-file delivery to exact tenant/resource authorization;
2. move the container to non-root after target-volume ownership rehearsal;
3. add backup/log/storage capacity alerting and proxy observability;
4. converge remaining legacy Client Portal validation and direct SQL debt;
5. decompose `app.py` only through separately scoped regression-safe work.

Historical Employee-child FK debt and PostgreSQL equivalence remain separately owned;
neither is silently changed or promoted by this release audit.

## 8. Deployment, rollback, and recovery decision

The intended release path is valid:

```text
clean origin/main
-> immutable image
-> container on 127.0.0.1:5010
-> /healthz
-> post-start SQLite integrity/FK-delta
-> public proxy smoke
```

Recovery boundaries remain explicit:

```text
application image rollback != database restore != file restore
```

An image rollback reuses the persistent data mount and never silently restores DB or
files. Database/file restore requires an explicit incident decision and verified
archive.

## 9. Verification used for this gate

Reused without rerunning broad suites:

- documentation consolidation: PASS;
- Core Authority Gate: PASS;
- Core Functional Certification: PASS;
- production readiness focused verification: PASS;
- Task 4B operational tools and deployment-contract tests: 8 PASS, 0 FAIL, 0 SKIP;
- disposable database/file restore rehearsal: PASS;
- Python/Bash/docs/diff validation: PASS at Task 4B handoff.

This final gate added only narrow evidence discovery, repository-state inspection,
public HTTP/TLS probes, final documentation validation, and `git diff --check`. It did
not rerun certification, full pytest, browser automation, or add-ons.

## 10. Release recommendation

Do not deploy the dirty `dev` worktree directly and do not treat the currently public
older runtime as this release. Complete the six conditions in order, attach their
outputs to the release record, and change the decision to **GO** without reopening core
development if all pass.
