---
title: Mobile HRIS Pilot Release Checklist
document_type: execution
status: ACTIVE
module: mobile
title_slug: mobile-pilot-release-checklist
concern: release-governance
owner: release-manager
last_verified: 2026-09-16
verified_against_commit: dev
---

# Mobile HRIS Pilot Release Checklist

## Purpose

This execution checklist converts the successful A5 local UAT into an A13 controlled
pilot gate. It remains narrower than production rollout and now covers the A4–A12
surface without treating earlier Attendance evidence as acceptance of later features.

## Decision outcome

Current status after A13 preparation:

- UAT login success on a real Android device was achieved using the validated local staging path.
- Smoke flow and the relevant mobile API regression suite passed in local verification.
- The A12 source/configuration candidate is `1.0.0-rc1` (`versionCode 8`).
- The safe decision is `NO-GO FOR CLOSED DISTRIBUTION` until signed release, named
  pilot owners/scope, device matrix, reconciliation, monitoring, and rollback gates pass.

The earlier UAT remains valid evidence for its tested A5 flow. It is not acceptance of
offline recovery, QR variants, ESS, Supervisor, payslip, release signing, or rollout.

## Evidence used for this decision

Relevant proof captured during this cycle:

- Local backend/mobile regression suite: `13 passed in 73.52s`
- Focused mobile API file: `tests/test_mobile_api_a1.py`
- Device validation: Redmi / Android 13 test flow reached login and bootstrap successfully after URL and backend compatibility fixes
- Remaining boundary: pilot scope must remain limited to approved user set and approved environment
- Redmi `2201116SG` Android 13/API 33 installed and cold-launched the A12 debug candidate
  `1.0.0-rc1-debug` (`versionCode 8`) on 2026-09-16.
- Signed AAB, approved release endpoint, API 26/API 36/low-memory device coverage, and
  A4–A9 workflow reconciliation remain pending.

## Release gate

### Required before pilot

- [ ] Build version is frozen and recorded.
- [ ] Backend commit hash and API version are recorded.
- [ ] Approved base URL for pilot is pinned to the target environment.
- [ ] `MOBILE_API_ENABLED` remains explicitly enabled only in the approved pilot/staging environment.
- [ ] User role policy is reviewed and documented for employee/admin/mobile access.
- [ ] Device matrix is limited to approved devices only.
- [ ] Rollback plan exists and is tested.
- [ ] Monitoring and alerting are enabled for login/auth/session failures.
- [ ] Data Safety/privacy, support, incident, backend/database, and release owners sign off.
- [ ] A4–A9 workflow evidence proves no lost/duplicate Attendance or approval action.

### Required for each pilot device

- [ ] Android OS version documented.
- [ ] Apk signature and version verified.
- [ ] Network/Wi-Fi or LAN target is confirmed.
- [ ] Cleartext/local HTTP rules match the approved pilot environment.
- [ ] Device session is clean and reinstalled only from approved build.

## Pilot scope

Pilot is limited to:

- approved tenant(s)
- approved users only
- a small number of devices
- a short observation window
- limited business flow (login, me, bootstrap, refresh, logout, basic attendance check)

Pilot does not include:

- unrestricted production rollout
- broad tenant migration
- broad employee cohorts
- unapproved release to all mobile users
- real Payroll mutation or use of unapproved employee/customer data

## Smoke tests to keep as minimum release acceptance

The pilot must pass the following smoke checks before broadening use:

1. Login succeeds with valid account.
2. Invalid credentials return the correct 401 response without exposing internals.
3. Session refresh succeeds and rotates tokens.
4. Logout invalidates the active session.
5. `GET /api/v1/mobile/me` returns the correct identity payload.
6. `GET /api/v1/mobile/bootstrap` returns a valid compatibility and identity envelope.
7. Device session reuse and revocation fail closed.
8. Disabled or invalid employee identity is rejected with the expected error contract.
9. App is stable across cold launch and relaunch on the approved device.
10. No secret tokens or credentials appear in logs, local caches, or error outputs.
11. Offline response-loss retry reconciles one event ID to one server Attendance fact.
12. QR signature, expiry, Site, and action failures are rejected by the server.
13. Leave/correction drafts, histories, schedule, and notifications remain account-scoped.
14. Supervisor inbox/decision is exact-assignment and revision safe.
15. Published payslip is read-only and visible only to its Employee.

## Go / No-Go policy

### Go for closed pilot when all are true

- smoke tests pass on approved device(s)
- backend auth/mobile contract remains stable
- no critical auth or session errors are observed during pilot window
- monitoring and rollback are ready
- no unapproved config drift exists
- signed A12 candidate, privacy/release owners, and device matrix are complete
- no critical/high A13 issue remains open

### No-Go when any of these happen

- login fails for approved users
- token refresh loop or session revocation errors appear
- auth-role mismatch is observed again
- unauthorized user access or wrong tenant scoping occurs
- logs expose tokens, credentials, or sensitive identity data
- there is no owner to monitor the pilot

## Operational monitoring

During pilot, monitor at minimum:

- login success/failure ratio
- refresh success/failure ratio
- session revoke count
- invalid employee identity errors
- 401/403 spikes by tenant and user role
- API timeout or backend error rate
- installer or device-level crash count

## Rollback and containment

Rollback actions must be defined before pilot starts:

- revert app build to previous known-good version
- disable `MOBILE_API_ENABLED` in the approved environment
- revoke active device sessions if needed
- pause expansion of pilot scope until root cause is closed
- maintain auth log records for postmortem analysis

## Exit recommendation

Current release recommendation:

- Local A13 preparation: `COMPLETE`
- Closed distribution: `HOLD / NO-GO`
- Full production rollout: `HOLD`

Proceed next with the owner-signed build and bounded manual matrix. Do not distribute
the unsigned placeholder AAB or treat the installed debug APK as a closed-track release.
