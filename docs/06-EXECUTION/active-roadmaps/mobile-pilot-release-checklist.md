---
title: Mobile HRIS Pilot Release Checklist
document_type: execution
status: ACTIVE
module: mobile
title_slug: mobile-pilot-release-checklist
concern: release-governance
owner: release-manager
last_verified: 2026-09-15
verified_against_commit: dev
---

# Mobile HRIS Pilot Release Checklist

## Purpose

This execution checklist converts the successful local mobile UAT into a controlled pilot decision. It is intentionally narrower than full production rollout and is designed to protect the release boundary while preserving momentum.

## Decision outcome

Current status after validation:

- UAT login success on a real Android device was achieved using the validated local staging path.
- Smoke flow and the relevant mobile API regression suite passed in local verification.
- The safe decision is `GO FOR LIMITED PILOT` and `HOLD FULL PRODUCTION ROLLOUT`.

This is not a production-wide release approval. It is a controlled pilot gate.

## Evidence used for this decision

Relevant proof captured during this cycle:

- Local backend/mobile regression suite: `13 passed in 73.52s`
- Focused mobile API file: `tests/test_mobile_api_a1.py`
- Device validation: Redmi / Android 13 test flow reached login and bootstrap successfully after URL and backend compatibility fixes
- Remaining boundary: pilot scope must remain limited to approved user set and approved environment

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

## Go / No-Go policy

### Go for pilot when all are true

- smoke tests pass on approved device(s)
- backend auth/mobile contract remains stable
- no critical auth or session errors are observed during pilot window
- monitoring and rollback are ready
- no unapproved config drift exists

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

- Limited pilot: `APPROVED`
- Full production rollout: `HOLD`

The project has passed the required UAT and regression gate for a narrow pilot. The team should proceed with controlled pilot usage and keep production-wide launch gated until the pilot observation period closes without critical findings.
