---
title: Android Mobile Implementation Roadmap
document_type: execution
status: ACTIVE
module: android-mobile
concern: native-android-companion
owner: mobile-program
last_verified: 2026-09-16
verified_against_commit: worktree
supersedes: []
code_references:
  - docs/05-MODULES/android-mobile-blueprint.md
  - app.py
  - services/
  - migrations/
  - tests/
---

# Android Mobile Implementation Roadmap

## 1. Purpose and execution contract

This is the single active execution plan for the future native Android companion app.
It translates the canonical [Android Mobile Blueprint](../../05-MODULES/android-mobile-blueprint.md)
into gated work that AI coding agents can execute without Android Studio. It does not
authorize production mutation, deployment, Play publication, creation of the Android
repository, or implementation of any phase by itself.

Current readiness (lightweight review, 2026-09-16; GPS follow-up in Section 37):

```text
Backend domain readiness: PARTIAL
Mobile API readiness: A1 FOUNDATION COMPLETE LOCALLY / DEFAULT-OFF
Phase A0 technical contract: COMPLETE LOCALLY / EXTERNAL SIGN-OFF HOLD
Phase A1 backend foundation: COMPLETE LOCALLY / INDEPENDENT SECURITY REVIEW RECOMMENDED
Android implementation readiness: A5 FOREGROUND GPS WIRED / CURRENT-BUILD DEVICE UAT PENDING
Attendance limited pilot: prior A5 acceptance retained for its tested build; new GPS/build gate remains
Offline Attendance and full production roadmap exit: HOLD until A4 and applicable release gates pass
```

### Deadline checkpoint — target use on 2026-09-16

Source: existing execution records, a narrow read of the Android implementation, and
the user's 2026-09-15 confirmation that A5 UAT was fixed and successful. No test suite,
device UAT, or deep audit was repeated for this review. The user's acceptance applies
to the tested A5 flow; it does not establish every offline, QR, or fleet scenario.

- **A0:** technical contract complete; external release sign-offs remain separate.
- **A1:** backend foundation complete locally; existing regression evidence available.
- **A2:** repository/build/install foundation complete on the tested device; wider
  device coverage is not claimed.
- **A3:** auth/bootstrap implemented and device login/bootstrap success recorded in
  the pilot checklist. The older Section 26 live-login HOLD is historical; the full
  session/reinstall matrix is not inferred from login success.
- **A4:** implementation complete for the bounded delivery contract: encrypted outbox,
  automatic account-scoped delivery, stable retry ID, and terminal receipt status.
  Target-device offline/restart acceptance remains pending.
- **A5:** implementation and user-reported UAT accepted for the tested Attendance
  flow. Section 37 replaces the later dashboard GPS mock with device acquisition;
  focused permission/GPS/receipt UAT on the current build remains pending.
  The original phase's complete offline/lifecycle matrix remains dependent on A4.
- **A6:** scanner and server validation for signature, expiry, Site, action, method,
  and selfie policy are implemented. Physical QR acceptance remains pending.
- **A7:** schedule, Leave, regularization, sanitized notifications, encrypted drafts,
  submission receipts, histories, and capability-aware Android tabs are implemented.
  Target-device workflow acceptance remains pending.
- **A8:** assigned Supervisor inbox/detail/history and revision-safe online decisions are implemented.
  A8 refers to the separate `supervisor` role/workspace. The newer DANRU/Chief
  requirement keeps the Employee dashboard and is tracked in the
  [Field Supervisor Employee Android roadmap](field-supervisor-employee-android.md);
  its F1–F7 phases are not counted as A8 completion.
- **A9:** Employee-self approved canonical payslip list/detail is implemented as an in-app read-only projection.
- **A10:** candidate hardening for screenshots, backup, Keystore failure, production
  cleartext denial, sensitive-response caching, and role isolation is implemented;
  device/Play policy acceptance remains skipped.
- **A11:** one Employee V2-derived palette, typography, shapes, cards, status colors,
  touch targets, and consistent Employee/Supervisor/Auth presentation are implemented;
  visual/device acceptance remains skipped.
- **A12:** local Play release preparation is implemented for `1.0.0-rc1` (build 8):
  API 36, protected URL/signing injection, fail-closed readiness task, release AAB/lint,
  Data Safety inventory, listing copy, and upload checklist. Approved release URL,
  owner-held signing, legal/Play form approval, and Play upload remain HOLD.
- **A13:** controlled-pilot matrix, issue log, rollback runbook, and device smoke tooling
  are prepared. Prior A5 UAT and Redmi install/launch evidence remain valid only for
  their tested scope; signed distribution and broader workflow acceptance remain HOLD.
- **A14:** local release-evidence tooling and staged rollout controls are implemented;
  UAT and production execution remain pending. See Section 33.

**Acceleration recommendation, not an executed scope/release approval:** prioritize
an online Attendance pilot on the accepted devices. Freeze the accepted A5 behavior;
defer new ESS, Supervisor, payslip, advanced QR, and offline-sync delivery. This is a
narrower delivery scope than the full A0–A14 roadmap and must not be marked as full
roadmap completion.

Before distributing the candidate, identify the accepted APK/backend versions, use
the intended reachable HTTPS target, set a truthful build version and stable signing
identity, and retain the accepted fallback/rollback path and a support owner. The
current blank release URL means `assembleRelease` alone is not a usable delivery.
Prefer the accepted candidate and a small approved employee/device group. Run one
short final-build smoke check (login, today context, check-in/out, reload/server
receipt); reuse the existing test evidence unless code changes justify targeted
regression. Production activation, signing-key use, and external distribution still
require explicit authorization. The six existing documentation-governance violations
are separate cleanup work and should not trigger another broad audit before this pilot.

For every future task, the task owner must record `INPUT`, `SCOPE`, `ALLOWED PATHS`,
`FORBIDDEN PATHS`, `DEPENDENCIES`, `API CONTRACT`, `BUILD COMMAND`, `MANUAL ACCEPTANCE`,
and `OUTPUT`. “Phase complete” means every exit criterion and required evidence passes;
it never means source was merely written.

## Accelerated A4/A6/A7 implementation checkpoint — 2026-09-15

This record supersedes the capability-only checkpoint below for implementation status.
User explicitly authorized pushing/promoting both repositories before continuation and
again afterward, without running tests. Publication is source promotion, not deployment
or evidence that phase exit/UAT has passed.

- A4: encrypted durable Attendance payloads, transactional enqueue, account-bound
  WorkManager delivery, shared serialized auth refresh, same-ID retries, lease recovery,
  terminal receipt/error retention, private cached today context, and an Antrean screen
  are implemented. Accepted/rejected/processing responses are distinguished; recovery
  can reconstruct a receipt after the canonical event committed.
- A6: mobile check-in/out now invoke the canonical signed QR validator for expiry,
  Site and action, enforce method/selfie policy, and digest the complete QR payload.
  The existing scanner is retained. Physical scan/expiry/replay acceptance is pending.
- A7: dedicated bearer Employee endpoints provide Leave request/history, regularization
  request/history, bounded schedule, and sanitized recipient-only notifications/ack.
  Leave validation is shared with web; correction and Leave use canonical writers.
  A callback commits creation receipts in the same domain transaction. Android has
  capability-aware tabs, encrypted per-account drafts, bounded attachments, online
  submission with retained IDs on uncertain responses, status lists/cache and paging.

Important delivery boundaries:

- No production flag, endpoint, signing identity, data, or deployment was changed.
- Offline acceptance remains controlled by `MOBILE_ATTENDANCE_OFFLINE_MAX_AGE_SECONDS`.
  With its default zero, the new delivery guard permits only the short 60-second
  transport window. Older captures or a changed business date are rejected for
  correction; arbitrary multi-day offline attendance is not implemented.
- Attendance time remains server-authoritative; queued capture time is audit metadata,
  not a silently substituted paid-work time. Changing this policy needs a separate
  explicit decision. Android force-stop recovery still requires reopening the app;
  WorkManager timing is subject to Android scheduling.
- Notifications intentionally expose generic sanitized update text, not legacy HTML
  or sensitive payloads. Leave/correction submissions are online-first; drafts are local.
- The previous Android checkpoint built successfully. Before the no-test instruction,
  two focused backend cases passed and the QR case failed due to a wrong test helper
  name; that helper reference was corrected but was not rerun. No final test/build or
  device acceptance is claimed for the subsequent changes.
- A4/A6/A7 full roadmap exit remains HOLD for targeted device acceptance and unresolved
  scope boundaries above. Preserve the user's successful A5 UAT as historical acceptance
  of its tested build; it does not certify the newly modified delivery path.

Next priority: one focused device acceptance covering queued send/restart, valid and
expired QR, and one Leave/correction submission plus refresh. This is not permission
for a broad suite or production rollout.

## 2. Program dependency gates

```mermaid
flowchart LR
    A0[A0 Contract freeze] --> A1[A1 Backend Mobile foundation]
    A0 --> A2[A2 Android repository foundation]
    A1 --> A3[A3 Auth + bootstrap]
    A2 --> A3
    A3 --> A4[A4 Local data + sync]
    A1 --> A4
    A4 --> A5[A5 Employee Attendance]
    A1 --> A5
    A5 --> A6[A6 QR advanced capture]
    A5 --> A7[A7 Employee self-service]
    A3 --> A8[A8 Supervisor field app]
    A4 --> A8
    A7 --> A9[A9 Payslip/read-only HR]
    A3 --> A10[A10 Security hardening]
    A5 --> A10
    A5 --> A11[A11 UX/accessibility]
    A8 --> A11
    A9 --> A11
    A10 --> A12[A12 Play readiness]
    A11 --> A12
    A12 --> A13[A13 Manual acceptance/closed rollout]
    A13 --> A14[A14 Production release]
```

Hard rules:

1. A1 server idempotency and replayable receipts must exist before A4 enables mutation
   retry.
2. A4 kill/reboot/response-loss recovery must pass before A5 Attendance production
   flow.
3. A0 auth and OpenAPI decisions must be frozen before A1/A2 implementation.
4. Basic security is mandatory in A1–A5; A10 is additional hardening, not postponed
   fundamentals.
5. A8 cannot expose an approval type that the server Supervisor allowlist and exact
   assigned-step authorization do not support.
6. A9 cannot begin until Payroll owns a published payslip/document contract.
7. A12 official policy recheck and signed release ownership must pass before A13.
8. No phase may treat Android as a dependency for unrelated HRIS Web/Core work.

## 3. Parallelism and HRIS critical-path isolation

Safe parallel tracks:

| HRIS work | Mobile impact | Can continue while Android progresses? |
|---|---|---|
| Admin/Owner/Client web UI, CSS, templates | M0 | Yes |
| Payroll/tax/organization/reporting internals with unchanged Mobile contract | M1 | Yes |
| Additive optional Mobile response field | M2 | Yes after OpenAPI compatibility gate |
| Attendance/Roster/Assignment/Leave behavior | M3 | Yes with Mobile Compatibility Review |
| Breaking contract or new device capability | M4/M5 | No silent merge; version/product gate required |

Android must never block ordinary Web roadmap work unless that work changes a contract
or behavior actually consumed by supported app versions.

## 4. Phase A0 — Discovery and Contract Freeze

**Status:** `TECHNICALLY_COMPLETE_LOCAL / EXTERNAL_SIGN_OFF_HOLD` on 2026-08-31.
The frozen decision register, endpoint/DTO boundary, auth/session lifecycle, V1 scope,
offline/evidence policy, OpenAPI governance, compatibility rules, and A1 fixtures are in
the blueprint Appendix A. Package/publisher, legal/privacy/Play ownership, device-fleet
evidence, pilot scope, and named external sign-offs remain HOLD. No implementation or
runtime authority is implied.

**Goal:** turn the blueprint's deferred decisions into an approved, testable Mobile V1
contract. No Android or Mobile API implementation.

**Prerequisites:** canonical docs/ADRs read; repository metadata refreshed; named
Product, Backend, Security, HR/Operations, and Mobile owners.

**Scope:** anonymized device/OS survey; Employee/Supervisor V1 scope; User→Employee
identity; authentication/token/device-session decision; OpenAPI ownership; DTO/error/
receipt/idempotency/version/capability contracts; outbox/recovery semantics; evidence
retention; QR decision; performance targets; Play/package/legal ownership.

**Allowed changes:** blueprint/roadmap refinement and at most one future canonical
machine-readable OpenAPI contract after governance placement is approved.

**Forbidden changes:** Android repository/source, endpoints, database/schema, auth or
business logic, deployment, production data inspection.

**Dependencies:** Employee, Platform/Auth, Assignment, Scheduling, Attendance, Leave,
Approval Routing, Payroll owners.

**Deliverables:** signed decision register; frozen V1 capability matrix; reviewed
OpenAPI proposal; threat model; data classification/retention; M0–M5 process; API
support window; measured `minSdk` decision; explicit deferred list.

**CLI verification:** `python scripts/validate_docs.py`; OpenAPI lint/diff command once
the contract exists; `git diff --check`; link and terminology scan.

**Manual acceptance:** owners can explain who owns each datum, what works offline, what
“pending” means, how duplicate/lost-response/reboot works, and which Supervisor actions
are excluded.

**Risks:** scope inflation, hidden legacy dependency, token choice without revocation,
and unmeasured low-end fleet.

**Exit criteria:** every Architecture Ready criterion in the blueprint is either
technically frozen or explicitly assigned to a named A1/A2/external gate with no
Attendance-critical ambiguity. **Result:** PASS for technical freeze; HOLD for external
business/legal/release sign-off.

**Rollback/containment:** documentation-only; revert only these planning changes if the
decision is rejected. No runtime state exists.

**Agent recommendation:** one architecture-heavy/backend-domain agent, one independent
security/audit reviewer. High reasoning; context includes canonical docs, relevant
runtime/services/migrations/tests, not the archive.

## 5. Phase A1 — Backend Mobile Foundation

**Status:** `COMPLETE_LOCALLY / DEFAULT_OFF`; external enablement and deployment are
not authorized. See Section 25.

**Goal:** add the smallest versioned Mobile API foundation inside HRIS without changing
domain ownership.

**Prerequisites:** A0 signed; disposable database; OpenAPI V1 frozen; auth and evidence
retention decisions approved.

**Scope:** `/api/v1/mobile`; standard envelope/correlation ID; access + rotating refresh
token/device session; bootstrap/me; compatibility metadata; capability projection;
idempotency store/receipt replay/status query; FCM device registration only if needed by
the first release; audit/log redaction; rate limits.

**Allowed changes:** scoped backend routes/adapters, Platform/Auth service, additive
reviewable migration, backend OpenAPI, tests, canonical docs.

**Forbidden changes:** Android source, browser-session regression, weakening CSRF/web
auth, copying business rules into route handlers, destructive migration, real token or
employee mutation, production deployment.

**Dependencies:** Platform/Auth, Employee provisioning relation, tenant/permission
guards, Assignment/Roster projections.

**Deliverables:** versioned endpoints; token rotation/reuse revocation; standardized
errors/receipts; bootstrap; request/version headers; idempotency primitives; audit and
support diagnostics.

**CLI verification:** targeted unit/domain/API/database/security tests; concurrent
idempotency tests; token rotation/reuse/logout/password-reset/disabled-account/cross-
tenant tests; migration apply/rerun/rollback rehearsal on disposable SQLite; relevant
Employee/Assignment/Attendance/Approval regression; `python scripts/validate_docs.py`.

**Manual acceptance:** API can be exercised from PowerShell/curl with synthetic data;
secrets are never printed in reports; old web login/logout and Employee/Supervisor web
flows still work.

**Risks:** auth family race, token leakage, User/Employee conflation, oversized
bootstrap, breaking browser routes.

**Exit criteria:** all A1 tests green with PASS/FAIL/SKIP counts; OpenAPI matches
responses; mobile token cannot call unauthorized tenant/resource; receipt replay is
transactional; migration recovery is proven.

**Rollback/containment:** feature/capability default-off; additive schema retained if
safe; application rollback documented; token issuer can be disabled without affecting
web sessions.

**Agent recommendation:** one backend-heavy agent plus independent security reviewer;
high reasoning and full relevant auth/tenant/domain test context.

## 6. Phase A2 — Android Repository Foundation

**Goal:** create the separate CLI-only Android repository and a deterministic empty app
shell, without business-heavy features.

**Prerequisites:** explicit authorization to create repository; A0 stack/JDK/SDK
decisions; A1 OpenAPI snapshot available or stable mock contract; and the decided
immutable application ID `id.my.feira.app.hris.mobile`. The A2 standard decision policy
is in Blueprint Section 52. Physical device-fleet evidence remains mandatory before
pilot/release, but does not block the repository foundation.

**Scope:** Gradle Wrapper, version catalog, Kotlin/Compose/Material 3, minimal layered
package/module boundaries, debug/release build types, environment injection without
secrets, network security configuration, baseline lint, README, `AGENTS.md`, CI/local
scripts, artifact naming/checksum.

**Allowed changes:** future `hris-android` repository only; optional backend OpenAPI
artifact synchronization with reviewed provenance.

**Forbidden changes:** HRIS domain logic, committed credentials/base URLs for
production, Attendance implementation, hidden IDE configuration, unnecessary modules/
DI frameworks.

**Dependencies:** supported JDK and Android SDK command-line components, stable Gradle/
Android Gradle Plugin/Kotlin versions verified from official sources.

**Deliverables:** clean clone builds on Windows PowerShell; debug APK installs; app
renders a non-sensitive shell; dependency inventory/license record; agent task template.

**CLI verification:** `.\gradlew.bat --version`; `.\gradlew.bat clean assembleDebug`;
`.\gradlew.bat lintDebug`; `adb devices`; `adb install -r <apk>`; clean-clone repeat on
another shell/device.

**Manual acceptance:** app launches on oldest/mid/current physical devices without
Android Studio and displays build/environment metadata safe for support.

**Risks:** incompatible toolchain, hidden local SDK assumptions, module overengineering,
debug production connectivity.

**Exit criteria:** `BUILD SUCCESSFUL`, lint has no unexplained blocker, reproducible
artifact checksum/process, every mandatory workflow is CLI documented, and the
application ID is the legal-publisher-approved immutable value—not a placeholder.

**Rollback/containment:** repository can be archived/deleted only with owner approval;
no backend dependency or production registration exists.

**Agent recommendation:** one Android foundation/build agent; high reasoning; context is
the approved A0 contract and CLI rules, not the entire HRIS repository.

## 7. Phase A3 — Authentication and App Bootstrap

**Goal:** establish secure sign-in, refresh, logout, identity, role/capability state,
and cached startup.

**Prerequisites:** A1 token/bootstrap APIs and A2 repository both green.

**Scope:** login UI; serialized refresh; Keystore-backed refresh storage; session
revocation response; optional local biometric unlock foundation; bootstrap cache;
loading/offline/expired/update-required states; role-aware navigation shell.

**Allowed changes:** Android auth/bootstrap layers and targeted backend contract fixes
that preserve A0/A1 decisions.

**Forbidden changes:** browser cookie emulation, tokens in DataStore/Room/plain logs,
feature authorization based only on flags, Employee-email identity inference.

**Dependencies:** Mobile auth/OpenAPI, User→Employee mapping, app compatibility policy.

**Deliverables:** login/refresh/logout; revoked/disabled/password-reset/new-device/
reinstall flows; cached usable startup; server-driven role/capability navigation.

**CLI verification:** clean build/lint; JVM/unit tests for state/refresh concurrency and
redaction; backend auth regression; ADB install/clear-data/reinstall commands.

**Manual acceptance:** valid/invalid login, expired access, rotated refresh, revoked
session, offline cached launch, forced update, logout, reinstall, and dual-role menus.

**Risks:** refresh stampede, stale capability leakage, account mix-up, backup restoring
credentials.

**Exit criteria:** one refresh attempt serves concurrent 401s; revoked credentials fail
closed; account-bound cache clears correctly; no secret appears in logs/backup.

**Rollback/containment:** server can revoke/disable app sessions; app can force logout
without deleting unrelated server data.

**Agent recommendation:** one Android integration agent with a security review pass;
high reasoning; context includes A1 auth contract and threat model.

## 8. Phase A4 — Local Data and Sync Engine

**Goal:** prove durable local-first mutation, retry, and reconciliation before any
production Attendance UX.

**Prerequisites:** A1 idempotency/receipt/status API and A3 account/session state green.

**Scope:** Room schema/migrations, outbox state machine, private evidence references,
WorkManager unique work, leases, retry/backoff/jitter, connectivity trigger, status
reconciliation, logout/account isolation, retention/cleanup, debug support view.

**Allowed changes:** generic Android sync foundation and synthetic server operation;
backend fixes strictly inside frozen idempotency/reconciliation contract.

**Forbidden changes:** real Attendance enablement, blind retry with new IDs, background
Location, always-on service, cross-account outbox upload, destructive cleanup of pending
events.

**Dependencies:** A1 receipts/status, Room/WorkManager, secure account identifier.

**Deliverables:** deterministic states `LOCAL_SAVED/PENDING_SYNC/SYNCING/RETRYING/
SYNCED/REJECTED/CONFLICT/EXPIRED`; recovery after process kill/reboot; response-loss
replay; bounded worker; migration/retention tests.

**CLI verification:** build/lint; local database migration tests; worker/state unit and
integration tests; ADB scripts for force-stop/reboot/network toggle/log capture; backend
concurrent replay tests.

**Manual acceptance:** save synthetic mutation offline, swipe/kill/reboot, restore
network, receive exactly one receipt; lose response after server acceptance and recover;
logout with pending event shows safe policy.

**Risks:** duplicate mutation, stuck lease, OEM battery killing work, evidence deletion,
cross-account upload.

**Exit criteria:** every lifecycle/reconciliation case passes on oldest/mid/current and
one aggressive-OEM device; no unexplained loss/duplicate/stuck state.

**Rollback/containment:** sync capability remote-disabled; pending local events export
only through a privacy-approved support path; Room migrations never drop unsynced rows.

**Agent recommendation:** one Android offline/sync specialist plus independent failure-
injection reviewer; very high reasoning; context includes exact state/idempotency
contracts.

## 9. Phase A5 — Employee Attendance

**Goal:** deliver production-candidate Employee Attendance using canonical server rules
and the proven sync engine.

**Prerequisites:** A1 and A4 hard gates pass; physical device/site test environment and
synthetic Employees/Assignments/Rosters are authorized; Attendance capability default-
off.

**Scope:** Home/today context; readiness; foreground Location; policy-driven CameraX
selfie; check-in/out; private compression/evidence lifecycle; pending/verified receipt;
recent history; permission/error/retry/conflict states; accessibility and Bahasa
Indonesia.

**Allowed changes:** Android Attendance feature; dedicated Mobile Attendance adapter;
canonical service extraction only when necessary and regression-proven.

**Forbidden changes:** Kotlin lateness/geofence/business-date authority, direct table
access, Assignment fallback schedule, Payroll mutation, continuous Location, face
recognition, production tenant rollout without approval.

**Dependencies:** Employee identity, dated Assignment, canonical Roster/publication,
Work Mode/Attendance policy, Leave effect, canonical Attendance writer.

**Deliverables:** online/offline check-in/out, accurate status/receipt, Site/policy
guidance, camera/location denial UX, evidence cleanup, history and support correlation.

**CLI verification:** Android build/lint/unit/sync tests; backend Attendance domain/API/
database/idempotency/tenant/security tests; Attendance→Calculation→Timesheet→Overtime→
Payroll regression per ADR-005; disposable migration/recovery if changed.

**Manual acceptance:** full Attendance/network/lifecycle/reconciliation matrix in
Section 20 on physical devices, including poor GPS, denied permissions, low light,
duplicate tap, overnight checkout, Roster change, and response loss.

**Risks:** false local success, image bandwidth, wrong business date, stale Roster,
physical GPS variance, policy mismatch.

**Exit criteria:** server receipt and exactly-once canonical event proven; no duplicate
Payroll downstream input; real-device matrix green; capability remains controlled for
pilot.

**Rollback/containment:** server killswitch disables new capture but keeps history/
pending reconciliation readable; app version rollback does not orphan accepted events.

**Agent recommendation:** one Android Attendance agent and one backend Attendance owner,
with independent audit/security review at exit; very high reasoning and focused
Attendance-to-Payroll context.

## 10. Phase A6 — QR / Advanced Attendance Capture

**Goal:** add native QR only if operationally required and current token semantics are
approved.

**Prerequisites:** A5 stable; A0 QR decision closed; server token version, expiry, Site/
action binding, and replay policy frozen.

**Scope:** CameraX + ML Kit scanner, signed token parsing as opaque client input,
expiration UX, server validation, idempotent Attendance submission, scan accessibility.

**Allowed changes:** QR feature and versioned server token validation; removal of demo
naming only through compatible migration.

**Forbidden changes:** trusting decoded payload, embedding signing secret, accepting
expired QR offline, bypassing Roster/Assignment/Attendance rules.

**Dependencies:** Attendance event contract, QR issuer/display operator flow.

**Deliverables:** scan/cancel/permission/invalid/expired/wrong-Site/wrong-action/replay
flows and operator QR lifecycle documentation.

**CLI verification:** build/lint; QR parser fixtures; backend signature/time/replay/
scope tests; Attendance regression.

**Manual acceptance:** real camera scans on low/mid/current devices and degraded light;
screen/photo replay attempt; QR expires during offline capture.

**Risks:** replay, screen capture, clock window, camera autofocus, ambiguous legacy
payload.

**Exit criteria:** server rejects all invalid/replayed/wrong-scope cases and valid scans
produce one standard Attendance receipt.

**Rollback/containment:** disable QR capability while GPS Attendance remains available.

**Agent recommendation:** one Android device-integration agent plus backend security
review; high reasoning; narrow QR/Attendance context.

## 11. Phase A7 — Employee Self-Service

**Resumed checkpoint (2026-09-15):** `IN_PROGRESS / CAPABILITY_FOUNDATION_ONLY`.
The Android implementation in `D:\Github\hris-android` currently parses bootstrap
capabilities. Its interrupted JVM verification used Android JSON stubs; the resumed
fix wires a test-only JSON implementation and verifies malformed/missing capability
input alongside session-refresh regression. This does not complete A7's ESS flows.
Current backend `_mobile_bootstrap_payload` still disables `leave` and
`notifications` with `NOT_RELEASED_IN_A1`; dedicated Leave, regularization, and
notification Mobile adapters remain pending. Android's signed-in `MainActivity`
currently renders Attendance, so capability text in `AuthRoot` does not establish an
accessible ESS screen. Full phase exit and device/manual acceptance remain HOLD.

Local checkpoint verification on 2026-09-15:

- Android targeted parser/refresh tests: 5 PASS / 0 FAIL / 0 SKIP.
- Android full JVM suite: 14 PASS / 0 FAIL / 0 SKIP; `assembleDebug` passed.
- `lintDebug` initially failed on the local SDK path's unescaped Windows drive
  separator. After correcting ignored `local.properties`, a forced
  `lintDebug --rerun-tasks` passed. No lint baseline or suppression was added.
- Backend `tests/test_mobile_api_a1.py` and `tests/test_mobile_api_attendance.py`:
  17 PASS / 0 FAIL / 0 SKIP on disposable fixture databases (128.77 seconds).
- `git diff --check` passed in both repositories. Documentation validation reports
  6 existing violations in the Phase 5 handoff, pilot checklist, and A5 evidence;
  an in-memory comparison against the HEAD roadmap confirmed zero new violations.
- No device/E2E acceptance, production enablement, publication, or deployment was
  performed. Next A7 slice: define and implement the backend-owned Leave
  request/status adapter before connecting its Android workflow.

**Goal:** add Schedule, Leave, regularization, and notifications without expanding
domain ownership.

**Prerequisites:** A3/A4 stable; each Mobile API domain contract and self-scope approved.

**Scope:** schedule detail; Leave draft/attachment/submit/status; Attendance
regularization draft/submit/status; sanitized notification feed/ack. Timesheet/Overtime
is a separately approved V1.x slice.

**Allowed changes:** Android Employee features and dedicated scoped Mobile adapters;
additive server capability projections.

**Forbidden changes:** local balance/approval calculation, broad Admin endpoints,
automatic Leave approval, Payroll effect computation, unbounded attachment cache.

**Dependencies:** Leave policy/workflow, correction owner, notification outbox/feed,
optional Timesheet/Overtime decision.

**Deliverables:** complete loading/empty/error/offline/retry/reload states, idempotent
submission receipts, attachment retention, status history.

**CLI verification:** build/lint/unit; backend Leave/correction/notification API,
permission, tenant, attachment, idempotency, Attendance-effect regression.

**Manual acceptance:** drafts survive restart; online/offline submission behavior is
truthful; approval/rejection updates after refresh; forbidden type/scope is hidden and
server-denied.

**Risks:** sensitive attachment leakage, stale policy, notification treated as truth,
scope expansion.

**Exit criteria:** each included domain has named server owner, full contract tests, and
manual matrix; deferred domains are not represented by placeholder menus.

**Rollback/containment:** capability-by-capability server disable; local drafts retained
or safely exportable/deletable per policy.

**Agent recommendation:** one Employee-feature Android agent per bounded slice, serially
using shared foundations; medium-high reasoning and only the relevant domain context.

## 12. Phase A8 — Supervisor Field App

**Goal:** deliver a field-centric, exact-scope approval experience—not a mini Admin
dashboard.

**Prerequisites:** A3/A4 stable; Supervisor tenant permission and Approval Routing
rollout approved; Mobile API allowlist frozen.

**Scope:** summary/list/detail/history/decision for server-allowed task types; stale/
blocked/delegated/taken-over states; Team Today/missing/late read projections only if
new sanitized contracts are approved; scoped notifications.

**Allowed changes:** Android Supervisor features; dedicated Mobile projection around
`SupervisorApprovalInbox`; additive task types only with owner adapter and negative
tests.

**Forbidden changes:** global Employee/Attendance lists, reuse of Admin approval routes,
client-supplied scope authority, offline blind approval, policy/Roster/Payroll authoring.

**Dependencies:** exact assigned approval step, routing/domain revisions, request-key
idempotency, Client/Site scope, role permission.

**Deliverables:** field dashboard, assigned inbox, decision receipt, stale reload,
history, unauthorized not-found behavior, accessibility and mobile action layout.

**CLI verification:** build/lint; backend Supervisor inbox/adapter/CAS/idempotency/
tenant/scope tests; cross-role negative tests; relevant Leave/Duty Coverage and any new
owner regression.

**Manual acceptance:** Supervisor sees only assigned tasks/team scope; Admin/Employee/
other Supervisor cannot access; duplicate/retry/stale decisions are safe; offline read
cache never offers unsafe action.

**Risks:** role leakage, stale approval, cross-Site data, expanding legacy broad
approver logic.

**Exit criteria:** every rendered action is server-returned and server-authorized; no
global data leakage; supported types exactly match registry/allowlist.

**Rollback/containment:** tenant/capability default-off; server can disable a task type
without disabling Employee Attendance.

**Agent recommendation:** one Android Supervisor agent plus backend Approval Routing
owner and independent authorization reviewer; very high reasoning.

## 13. Phase A9 — Payslip and Read-Only HR Information

**Goal:** present published Payroll information safely without calculation or broad
local retention.

**Prerequisites:** canonical Payroll publication/document contract exists; Product/
Payroll/Security/Privacy owners approve fields, download, revocation, and retention.

**Scope:** period list, publication status, bounded summary, secure view/download,
expiry/revocation, audit, screenshot decision.

**Allowed changes:** read-only Android/UI and server Employee-self publication adapter.

**Forbidden changes:** Payroll/PPh21/BPJS/allowance/deduction/Overtime calculation or
edit, unpublished draft access, public/shared storage by default.

**Dependencies:** ADR-005 authority, approved Payroll immutability, document storage and
authorization.

**Deliverables:** published list/detail/document, empty/error/revoked states, private
cache cleanup, privacy disclosure.

**CLI verification:** build/lint; backend self-scope/publication/IDOR/download/audit
tests; Payroll authority regression.

**Manual acceptance:** only published own periods appear; logout/reinstall/cache expiry
behave as approved; offline exposure matches policy.

**Risks:** salary leakage, stale downloaded document, IDOR, screenshot/backup exposure.

**Exit criteria:** named Payroll owner signs publication semantics and security tests;
no calculation exists in Android.

**Rollback/containment:** capability disable and document access revocation; local
private cache cleanup without altering server Payroll.

**Agent recommendation:** one Android read-only feature agent plus Payroll/security
review; high reasoning and exact publication contract context.

## 14. Phase A10 — Security Hardening

**Goal:** validate and strengthen the already-secure baseline against the final feature
surface.

**Prerequisites:** A3–A9 candidate scope known; named security/privacy owners; test
accounts/devices authorized.

**Scope:** token/session abuse, Keystore key invalidation, biometric unlock, Play
Integrity challenge/verdict/risk policy, rooted/tampered risk, TLS/pinning decision,
redaction, backup, screenshots, dependency/SBOM scan, retention/remote revocation,
incident support.

**Allowed changes:** bounded security controls, server risk adapter, privacy/logging
hardening, tests/docs.

**Forbidden changes:** security theater, Integrity as sole control, embedded secrets,
unsafe single-certificate pin, weakened accessibility without decision, production
credential tests.

**Dependencies:** Google/Android official APIs and current policy; all sensitive flows.

**Deliverables:** updated threat model, control matrix, abuse tests, incident/revocation
runbook, dependency inventory/SBOM, privacy evidence.

**CLI verification:** build/lint; dependency and secret scans; backend security/tenant/
permission regressions; device tests for biometric/key invalidation/Integrity unavailable.

**Manual acceptance:** stolen/revoked token, biometric fallback, screen lock/change,
offline Integrity, rooted-risk response, and support logs remain safe and usable.

**Risks:** fleet exclusion, false fraud positives, pinning outage, inaccessible secure
screens.

**Exit criteria:** no critical/high unexplained finding; residual risks have named owner
and approved treatment.

**Rollback/containment:** server-controlled enforcement modes (`monitor/review/deny`)
with audit; emergency security disable never accepts unauthorized business mutations.

**Agent recommendation:** independent security-heavy agent/reviewer; very high
reasoning; source access limited to auth/sync/sensitive features and backend adapters.

## 15. Phase A11 — Premium UX, Accessibility, and Performance

**Goal:** make the proven workflows calm, fast, professional, and usable on low-end
devices without changing business semantics.

**Prerequisites:** A5/A8 and any A7/A9 release scope functionally stable.

**Scope:** navigation polish; skeleton/loading/empty/error/retry; touch targets; haptic
receipts; motion restraint; typography/font scaling; TalkBack semantics; contrast;
dark/light; offline indicators; low-memory/startup/upload profiling; Indonesian copy and
future localization resources.

**Allowed changes:** Android presentation/performance and payload optimization that
preserves contract.

**Forbidden changes:** hiding errors, shrinking information to fit, color-only status,
business-rule changes, analytics on sensitive content.

**Dependencies:** measured A0 performance targets and real device matrix.

**Deliverables:** UX checklist, accessibility audit, measured before/after budgets,
localized copy review, low-end optimization evidence.

**CLI verification:** build/lint; unit snapshot/state tests where useful; CLI-accessible
performance/profile reports; no required IDE profiler.

**Manual acceptance:** font scaling, TalkBack, keyboard/switch access where applicable,
dark/light, rotation, low-memory, weak network, one-hand primary actions.

**Risks:** polish masking truth, animation cost, OEM layout differences, translation
ambiguity.

**Exit criteria:** no critical accessibility/usability blocker and measured targets are
met or explicitly revised with owner approval.

**Rollback/containment:** presentation changes are independently revertible; domain and
outbox state unaffected.

**Agent recommendation:** one Android UX/accessibility agent and human Indonesian copy/
manual tester; medium-high reasoning.

## 16. Phase A12 — Google Play Readiness

**Goal:** produce a compliant, signed, release-candidate AAB and operational Play
configuration.

**Prerequisites:** A10/A11 pass; legal Play developer/package owner named; privacy and
account lifecycle approved.

**Scope:** official target SDK/policy recheck; AAB; release signing and Play App Signing;
package/developer verification; privacy policy/Data Safety; account deletion;
permissions/disclosures; content rating/store listing/assets; internal/closed tracks;
Integrity project; release/version/minimum-support policy; crash/ANR monitoring.

**Allowed changes:** release configuration/docs/store assets and compliance-driven
application changes.

**Forbidden changes:** publishing production, exposing signing keys, adding unnecessary
permissions/background Location, claiming unverified data practices.

**Dependencies:** official Android/Google Play documentation checked at execution date.

**Deliverables:** signed AAB through protected process, checksum, policy evidence,
completed draft listing/forms, internal testing release plan, support/rollback plan.

**CLI verification:** `.\gradlew.bat clean bundleRelease`; signing verification command;
lint/release build; dependency/license scan; Play pre-launch checks where available.

**Manual acceptance:** permission disclosures match actual behavior; install/upgrade
from internal track; account deletion/revocation path; store copy and screenshots
accurate.

**Risks:** policy drift, signing-key exposure, Data Safety mismatch, package ownership
conflict.

**Exit criteria:** all official checks green as of release date; no production rollout
performed; owner authorizes A13 closed distribution.

**Rollback/containment:** keep prior signed build supported; do not promote closed build;
revoke test sessions/tokens as needed.

**Agent recommendation:** one release/compliance agent with human legal/Play owner;
high reasoning and official-source-only policy context.

## 17. Phase A13 — Manual Acceptance and Closed Rollout

**Goal:** prove real operations with a controlled, reversible Employee/Supervisor group.

**Prerequisites:** A12 signed internal/closed build; named pilot tenant/group, operators,
support/incident/backend/database owners, backup/recovery and consent/privacy approval.

**Scope:** physical device matrix, real network/lifecycle/reconciliation scenarios,
controlled Roster/Attendance/Leave/Supervisor workflows, monitoring, feedback, support,
version compatibility, rollback drill.

**Allowed changes:** approved non-production or tightly controlled pilot data; bounded
bug fixes that repeat all relevant gates.

**Forbidden changes:** broad production release, real Payroll mutation, undeclared data
capture, destructive reset, bypassing failed acceptance.

**Dependencies:** stable backend target, feature flags, monitoring/correlation, support
runbook.

**Deliverables:** completed manual matrix with device/build/operator/date; issue log;
server/client metrics; reconciliation proof; operator sign-off; go/no-go recommendation.

**CLI verification:** release build checksum, backend health/contract/regression,
read-only observability queries, version compatibility check. Every fix reruns its phase
gate.

**Manual acceptance:** all Section 20 scenarios plus real shift windows, low-end device,
Supervisor scope, and rollback/kill-switch drill.

**Risks:** operational disruption, pilot data sensitivity, physical-device variance,
support overload.

**Exit criteria:** zero critical/high unresolved issue; no lost/duplicate Attendance;
named owner sign-offs; rollback proven; A14 explicitly authorized.

**Rollback/containment:** server feature kill switch, stop closed rollout, support prior
build, reconcile pending/accepted events, preserve evidence/audit, never delete domain
facts to “reset” pilot.

**Agent recommendation:** one audit/review agent for evidence and one bounded fix owner;
human operators perform functional acceptance. High reasoning.

## 18. Phase A14 — Production Release

**Implementation status (2026-09-16):** local release controls implemented in the
Android repository. UAT deferred at user request; production phase exit remains HOLD.
See Section 33 for the implemented scope and verification boundary.

**Goal:** staged, observable, recoverable production availability.

**Prerequisites:** A13 signed; explicit user/business authorization; production change
window; backend/app/store/support/security/data owners; verified backups and rollback;
current policy recheck.

**Scope:** staged percentages/groups, monitoring, support communications, version floor,
incident response, reconciliation dashboards, post-release review.

**Allowed changes:** authorized production rollout and preapproved operational controls.

**Forbidden changes:** immediate 100% rollout without staged evidence, destructive data
cleanup, unreviewed schema/business/security changes, external communication outside
approved plan.

**Dependencies:** Play staged rollout, backend capacity/health, token/session and feature
flags, support/on-call.

**Deliverables:** immutable release record; build/API/backend versions; staged metrics;
incident/rollback decisions; known issues; final acceptance and next supported version.

**CLI verification:** signed AAB checksum/signature; backend release/health/contract
regression; read-only event/duplicate/error/reconciliation metrics; documented counts.

**Manual acceptance:** smoke on supported device categories after each stage; Employee
receipt and Supervisor exact scope; update/rollback behavior.

**Risks:** fleet-wide auth/sync outage, duplicate/pending backlog, backend capacity,
unexpected OEM/Play behavior.

**Exit criteria:** staged rollout metrics within approved thresholds, no critical issue,
support/owners accept, and post-release review is recorded.

**Rollback/containment:** halt Play rollout, server kill switch/new minimum-version
policy only when safe, restore compatible backend app version, keep receipt/status
reconciliation online, and never roll back accepted Attendance facts.

**Agent recommendation:** audit/monitoring agent supports named human release owner;
production actions require explicit authorization. Very high reasoning.

## 19. Agent assignment summary

| Phase | Primary capability | Reviewer | Context boundary |
|---|---|---|---|
| A0 | Architecture + backend domain | Security/audit | Canonical docs + focused runtime/tests |
| A1 | Backend/Auth/API | Security | Auth/tenant/domain adapters/OpenAPI |
| A2 | Android build/foundation | Audit | A0 contract + CLI/toolchain only |
| A3 | Android integration/auth | Security | A1 auth/bootstrap contract |
| A4 | Android offline/sync | Failure-injection audit | Idempotency/outbox/reconciliation |
| A5 | Android + backend Attendance | Independent domain/security | Attendance→Payroll chain |
| A6 | Device QR + backend security | Security | QR/Attendance only |
| A7 | Employee feature slice | Domain owner | One domain per task |
| A8 | Supervisor + Approval Routing | Authorization audit | Scoped inbox/adapters only |
| A9 | Read-only Payroll presentation | Payroll/security | Published payslip contract only |
| A10 | Security hardening | Human security owner | Sensitive surfaces |
| A11 | UX/accessibility/performance | Human manual tester | Stable feature surface |
| A12 | Release/compliance | Human Play/legal owner | Official current policy |
| A13 | Audit/evidence + bounded fixes | Human operators | Pilot scope only |
| A14 | Monitoring/audit | Human release owner | Authorized production scope |

Default staffing is two active agents at a time: one bounded implementer and one
independent reviewer. Add a separate backend/Android owner only where paths do not
overlap and the contract is frozen. This minimizes context cost and shared-foundation
merge risk.

## 20. Mandatory manual acceptance matrix

Every row records build, API/backend version, device/OS, operator, network condition,
expected/actual result, server reference/correlation ID where safe, and PASS/FAIL.

### Install and upgrade

- Fresh install, supported upgrade, process-preserving upgrade, clear-data, reinstall.
- Upgrade with cached bootstrap, pending outbox, rejected event, and old API-compatible
  response.

### Login and session

- Valid/invalid password; inactive/revoked account; expired access/refresh; refresh
  reuse; new device; minimum/recommended version; logout; password reset.

### Attendance

- Check-in/out online; foreground GPS; poor accuracy; outside Site; Location denied/
  revoked; camera denied; required/optional selfie; low-light/image failure; QR valid/
  invalid/expired/wrong Site; rapid duplicate tap; overnight checkout; approved Leave;
  Roster missing/changed/publication drift.

### Network

- Offline before capture; network drops before send/during upload/after server commit;
  429/5xx retry; captive/no-internet connection; Wi-Fi↔mobile handover.

### Lifecycle and storage

- Background; swipe; force-stop/process kill before/during/after upload; phone reboot;
  battery saver; low memory; low storage; evidence cleanup; account switch/logout with
  pending event.

### Reconciliation

- Server accepted but response lost; status query; same-key/same-digest replay;
  same-key/different-digest conflict; already checked-in/out; stale Roster/policy;
  terminal reject and corrected new event.

### Supervisor

- Exact assigned task/scope; empty/blocked/overdue/delegated/taken-over; approve/reject;
  required reason; duplicate decision; stale revision; another Supervisor/Admin/
  Employee/cross-tenant/cross-Site denial; offline read with action disabled.

### Security/privacy

- Keystore/key invalidation; biometric success/fallback/cancel; rooted/Integrity
  unavailable policy; token revocation; app backup/reinstall; screenshot policy;
  lock-screen notification privacy; support logs contain no secret/PII/evidence.

### Accessibility/performance

- TalkBack labels/order; font scale; contrast/dark/light; touch target; icon plus text;
  no color-only state; Indonesian wording; cold/warm startup; low-end capture/local save/
  upload; no ANR during compression/sync.

## 21. Verification reporting template

Each phase evidence must state:

```text
Commit/build/API version:
Environment and disposable target:
Commands run:
PASS / FAIL / SKIP:
Failures and root cause:
Fix and rerun result:
Automated coverage proven:
Manual devices/scenarios proven:
External or unverified boundary:
Contract/OpenAPI diff classification:
Security/privacy findings:
Rollback/containment proof:
Exit decision: PASS / HOLD / BLOCKED
```

An unexplained failure or an unexecuted mandatory gate is `HOLD`, never `DONE`.

## 22. Program-level risk register

The canonical risk register is in the blueprint. During execution, every phase must
update likelihood/impact/mitigation/owner/status for at least: Flask-session coupling,
browser endpoint reuse, contract drift, duplicates, offline conflict, stale Roster,
clock/GPS/QR manipulation, storage/image leakage, V1 scope, agent boundary drift, Play
policy, low-end performance, bandwidth, background execution, role leakage, payslip
publication, and documentation/schema drift.

Any new `Critical` or `High` unresolved risk blocks exit. Risks outside the active phase
are recorded and assigned; they are not implemented “sekalian.”

## 23. Program completion definition

The Android program is production-ready only after A0–A14 gates relevant to the
approved release scope pass, backend and Android version compatibility is proven,
offline transactions survive kill/reboot/response loss without duplicates, Employee
and Supervisor boundaries remain tenant/permission safe, sensitive data retention is
verified, real low-end devices pass, Google Play requirements are current, staged
rollback is proven, and named Product/HR/Operations/Payroll/Security/Release owners sign
off.

## 24. A0 completion record and next gate

| A0 deliverable | Result | Canonical location |
|---|---|---|
| Domain/legacy boundary | PASS | Blueprint Sections 3–7 |
| V1 Employee/Supervisor scope | PASS — technical freeze | Blueprint Appendix A.3 |
| Mobile API resource/method boundary | PASS — technical freeze | Blueprint Appendix A.4 |
| Envelope/bootstrap metadata | PASS — technical freeze | Blueprint Appendix A.5–A.6 |
| Opaque token/device session lifecycle | PASS — technical freeze | Blueprint Appendix A.7 |
| Offline/outbox/evidence/logout behavior | PASS — technical freeze | Blueprint Appendix A.8 |
| OpenAPI/version compatibility governance | PASS — technical freeze | Blueprint Appendix A.9 |
| A1 acceptance fixtures | PASS — frozen | Blueprint Appendix A.10 |
| Package/publisher/Play/privacy owner | HOLD | Blueprint Section 52 |
| Device fleet and pilot scope | HOLD | Blueprint Section 52 |

A0 changed documentation only. It created no OpenAPI file, endpoint, migration, token,
Android repository, Android source, external account, deployment, or production data
mutation. A1 was subsequently authorized and completed locally as recorded below.

## 25. A1 local completion record and next gate

| A1 deliverable | Result | Evidence |
|---|---|---|
| Default-off Mobile API V1 composition | PASS | `app.py`, `MOBILE_API_ENABLED=0` default |
| Backend-owned OpenAPI/runtime parity | PASS | `contracts/mobile/openapi-v1.yaml`; SHA-256 `a5ed569efb486d8597e286266656575881fe5ead0845f2f2045b7527107693ce` |
| Opaque token/device-session lifecycle | PASS | `services/mobile_api.py`; session-bound rotation/logout, reuse/expiry/session-limit tests |
| Additive repeatable persistence | PASS | `migrations/20260831_mobile_api_foundation.sql`; disposable rerun/FK test |
| Current identity/tenant/credential guard | PASS | disabled/password/canonical/missing/inactive/cross-tenant tests |
| Bootstrap/me/compatibility | PASS | current/future/expired Assignment, missing Roster, version-state tests |
| Generic idempotency/receipt status | PASS | replay/conflict/concurrency/lost-response/foreign-scope tests |
| Relevant browser/domain regression | PASS | Employee account, Assignment, Attendance, Supervisor suites |
| Android repository/source | CREATED | Private `itariefda-tech/hris-android`, commit `85b33f7`; no backend/domain change |
| Deployment/external enablement | NOT AUTHORIZED / NOT PERFORMED | Feature remains default-off |

A1 added no Mobile business mutation and did not change canonical domain ownership.
A2 now has a standard decision policy: the individual legal publisher uses a Personal
Play Console account, closed-test-first, with the immutable application ID
`id.my.feira.app.hris.mobile`, Play App Signing/least-privilege recovery controls, and
`minSdk 26`/`targetSdk 36`. The explicitly authorized private repository was created
at `itariefda-tech/hris-android` (commit `85b33f7`) with wrapper, version catalog,
Compose shell, lint/CI/local scripts, and no business feature. On Windows PowerShell,
Temurin JDK 17.0.17 plus Android SDK Platform 36, Build Tools 36.0.0, and platform-tools
passed `clean assembleDebug lintDebug` (49 tasks: 23 executed, 26 cached) and produced
debug APK SHA-256 `13e5e685da48170a65a3b0c6376b389d51c0524eca60474c9a3f0abb1a2e1b46`.
After explicit USB-debug authorization, the authorized Xiaomi 2201116SG Android 13/API 33
device installed that exact APK and cold-launched `MainActivity` twice in 2.582s and
2.223s. UI automation confirmed the non-sensitive `HRIS Mobile` shell and
`0.1.0-a2-debug` metadata. The MIUI UI-automation command emitted a missing internal
theme-compatibility-file warning but still returned the complete shell hierarchy; it is
device/OEM noise, not an application crash. A fresh Windows PowerShell clone from
`origin/main` at `1108b08a2dbad64478eaf634f1e405e04fe82113` also passed the same gate
in 22s (49 tasks: 22 executed, 26 cached, 1 up-to-date), generated both lint reports,
and reproduced the same APK SHA-256. The API 26/current-device matrix remains the A2
exit gate; fleet evidence is never substituted with an unsafe package decision.
The supplementary GitHub Actions workflow was manually invoked once but had
`startup_failure` before any job/log was created; it is not counted as build evidence
and no GitHub account/runner setting was changed.

## 26. A3 local implementation record and remaining acceptance

On 2026-09-01, the separately authorized `hris-android` repository gained A3's local
authentication/bootstrap foundation without changing the backend contract or enabling
the Mobile API. The app accepts only an HTTPS debug base URL; it keeps access tokens in
memory only and encrypts the rotating refresh credential, device-session identifier, and
bootstrap cache with an Android Keystore AES-GCM key. Refresh calls are serialized; a
revoked/non-retryable refresh clears local credentials and cached account state. Bootstrap
projects identity/roles as presentation state, supports cached/offline startup, and stops
the normal shell for `UPDATE_REQUIRED`; it does not use browser cookies, DataStore/Room
tokens, email-derived identity, or client flags as authorization.

| A3 verification | Result | Evidence |
|---|---|---|
| Android auth unit tests | PASS | 2 PASS / 0 FAIL / 0 SKIP: concurrent refresh rotates once; rejected `REFRESH_TOKEN_REUSE` clears credential and bootstrap cache |
| Android build and lint | PASS | `testDebugUnitTest assembleDebug lintDebug`; lint has 0 errors (policy/version notices remain) |
| Backend Mobile API regression | PASS | disposable SQLite fixture: `tests/test_mobile_api_a1.py` = 12 PASS / 0 FAIL / 0 SKIP in 63.29s |
| Debug artifact/device launch | PASS, limited | SHA-256 `3d6e023f7dfa097f876093d4501ccf0603368aceac386df07a52d2055cfd7ddc` installed and `MainActivity` cold-launched in 3.060s on authorized Xiaomi 2201116SG Android 13/API 33 |
| Live login/refresh/logout/reinstall acceptance | DEFERRED | No locally configured HTTPS test endpoint; `MOBILE_API_ENABLED=0` remains. Device was locked during post-install UI dump, so launch is not UI acceptance. |

A3 is therefore implementation-verified locally but remains `PARTIAL`: it is not a
license to enable the Mobile API, deploy, use real employee credentials, or proceed to
A4. The next gate is a separately authorized disposable HTTPS test environment with a
test account and an unlocked authorized device, proving successful login, concurrent
401 refresh, server-side revocation fail-closed, logout, clear/reinstall, and no secret
logs/backup. The A2 API 26/current-device matrix remains independently pending.
A focused local A1 security review is complete: forwarding-header rate-limit bypass,
cross-device refresh/logout, stale security-state sessions, permissive metadata, and
unbounded/cross-scope receipt completion were remediated and reverified. The next
action is an **external security/release review**, priority **Security / data
integrity**, before any environment enables the feature. This review needs a named
security/release owner. A2 repository creation plus deterministic local build/lint are
complete; the remaining A2 gate is physical-device install/launch evidence, not a
package/publisher decision.

The local security gate result is 12 PASS / 0 FAIL / 0 SKIP. Dependency coverage
contains 34 collected Employee-account, Assignment, Attendance, and Supervisor cases;
one combined-run Phase L setup hit a transient disposable SQLite WAL lock, and its
exact isolated browser test reran at 2 PASS. This is recorded as environment noise, not
an unresolved product failure.

## 27. Accelerated A4-A8 implementation checkpoint

On 2026-09-15 the user explicitly skipped the remaining device UAT for A4, A6, and
A7 to continue the deadline path. Their source implementations remain available, but
that decision is recorded as `UAT SKIP`, not as physical-device acceptance.

A8 now adds a dedicated bearer-only Mobile Supervisor projection over the canonical
`SupervisorApprovalInbox`. It exposes summary, assigned inbox, task detail, history,
and online decision routes only for `leave_absence` and `duty_coverage_planned`.
The server continues to enforce tenant, role, domain permission, exact assigned current
step, routing/domain revision, and request-key idempotency. Cached Android inbox/history
remain read-only while offline; action buttons require a freshly loaded online detail.

Focused verification: Python syntax and `git diff --check` passed; Android
`:app:compileDebugKotlin` passed. Per the user's deadline instruction, no broad test
suite and no device UAT were run. A8 is therefore **IMPLEMENTED / UAT SKIP**; deployment,
production enablement, and operational acceptance are outside this checkpoint.

## 28. Accelerated A9 implementation checkpoint

A9 defines publication without introducing a new Payroll state: only the owning
Employee's `approved` record with `approved_at` and canonical
`approved_timesheet_and_overtime` authority is exposed. Mobile receives an opaque,
sanitized list/detail projection; draft, legacy-source, cross-Employee, and cross-tenant
records remain unavailable. Detail access is audited. Android renders the slip in-app,
uses encrypted account-scoped cache, avoids public downloads, and clears feature cache
on logout.

Focused verification is limited to Python syntax, OpenAPI structure, `git diff --check`,
and Android Kotlin compilation. Broad suites and device UAT are skipped under the active
deadline instruction. A9 is **IMPLEMENTED / UAT SKIP**; Payroll operator policy approval,
deployment, and production enablement remain separate release gates.

## 29. Accelerated A10 implementation checkpoint

The A10 candidate enables `FLAG_SECURE`, excludes all app data from cloud backup and
device transfer, deletes unreadable Keystore-encrypted cache entries, clears all
account-scoped feature cache on logout, and denies cleartext in the main/release network
configuration. Local HTTP allowlisting now exists only in the debug resource variant.
Attendance fetch/poll/sync work no longer starts for a Supervisor without the server
Attendance capability. Mobile API responses explicitly use private no-store headers.

The Android repository `SECURITY.md` records the threat/control matrix, direct dependency
inventory, residual decisions, and incident/revocation runbook. Single-certificate
pinning is rejected without a backup-pin rotation process. Biometric gating and Play
Integrity enforcement remain inactive until named Product/Security owners approve fleet,
fallback, and false-positive policy; neither is claimed as protection.

Focused verification is limited to resource/XML structure, secret-pattern review,
dependency resolution, Python syntax, `git diff --check`, and Android Kotlin compilation.
Broad security suites and device scenarios are skipped under the active deadline
instruction. A10 is **IMPLEMENTED / EXTERNAL POLICY AND DEVICE UAT SKIP**; production
enablement is not implied.

## 30. Accelerated A11 implementation checkpoint

Android now uses one Compose theme derived from the active Dashboard Employee V2
tokens: background `#EEF3F1`, white surface, navy `#112437`, green `#15936B`, blue
`#2870BD`, gold `#C7922E`, and red `#D93F3C`. Auth, Attendance, Employee self-service,
Supervisor approvals, and payslip surfaces share the same typography, rounded shapes,
cards, semantic status colors, and minimum action sizing. Employee lists and sensitive
payslip detail use scan-friendly cards; Supervisor raw summary JSON is replaced with
human-readable fields; deprecated Material tab containers were replaced.

Focused verification: `:app:compileDebugKotlin` and `git diff --check` pass. Broad tests,
performance profiling, TalkBack, font-scale, and physical-device visual UAT are skipped
under the active deadline instruction. A11 is **IMPLEMENTED / VISUAL AND DEVICE UAT
SKIP**. The next gate is A12 release packaging/signing/compliance; production rollout is
not implied.

## 31. Accelerated A12 implementation checkpoint

The Android release candidate is frozen as `1.0.0-rc1` (`versionCode 8`), application
ID `id.my.feira.app.hris.mobile`, `minSdk 26`, and `targetSdk 36`. Release API URL and
all four signing values are accepted only from protected Gradle properties or
environment variables. Partial signing configuration is rejected, signing material is
ignored by Git, and `verifyReleaseReadiness` fails unless the URL is HTTPS, signing is
complete, and the keystore exists.

The repository now contains an owner checklist, engineering Data Safety inventory,
Indonesian store-listing draft, and checksum/signature verification script. The server
already supplies environment-controlled minimum/recommended SemVer compatibility; no
new backend owner or release business rule was added.

Focused release verification on 2026-09-16: the negative readiness gate correctly
rejected missing protected inputs; `clean lintRelease bundleRelease` passed in 2m52s
(55 tasks) using the non-production placeholder `https://release.invalid`; release
lint reported no build-blocking error and the generated AAB checksum was recorded
as `46be2332f45ccd07a67165aae1ea2ad9d4d7e64d078c499c1035803e266e25bd`.
Signature inspection correctly identified that local bundle as unsigned. The final
task graph now makes `bundleRelease` depend on `verifyReleaseReadiness`, preventing a
new bundle when the protected release inputs are absent.
No unit suite, device UAT, Play pre-launch test, or upload was run under the active
deadline instruction.

A12 is **LOCAL RELEASE PREPARATION COMPLETE / SIGNED DISTRIBUTION HOLD**. Exit requires
the approved HTTPS release endpoint, owner-controlled signing/Play App Signing,
privacy/Data Safety/legal approval, verified listing assets, and the same build gates
against the actual signed candidate. A13 closed distribution must not start from the
unsigned placeholder bundle.

## 32. Accelerated A13 preparation checkpoint

A13 now has a bounded acceptance matrix for Employee, Supervisor, lifecycle,
reconciliation, version compatibility, monitoring, and rollback; a severity-preserving
gate log; a containment runbook that prohibits deletion of canonical domain facts; and
a non-mutating device metadata/cold-launch script. The existing release checklist now
preserves the successful A5 device UAT while explicitly separating it from later A4,
A6–A9, A12, and rollout evidence.

The Redmi `2201116SG` accepted the updated `1.0.0-rc1-debug` package with `adb install
-r`. The corrected A13 smoke script confirmed Android 13/API 33, version code 8,
focused `MainActivity`, visible UI root, and a 1,807 ms cold launch. APK SHA-256 was
`16a673c1487061b3184db2b150457a03c50313684c7a38b19d497c1768373060`. No pilot data,
production configuration, Play track, or domain fact was mutated.

A13 is **PREPARED / CLOSED DISTRIBUTION NO-GO**. Its prerequisite signed A12 build is
still missing, and the named pilot scope/owners, API 26/current API/low-memory device
matrix, real workflow reconciliation, monitoring, rollback drill, and sign-offs remain
open. A14 is not authorized by this checkpoint.

## 33. A14 local implementation checkpoint — 2026-09-16

**Status:** `LOCAL_CONTROLS_IMPLEMENTED / UAT_DEFERRED / PRODUCTION_EXIT_HOLD`.

**INPUT:** user authorized Phase 14 implementation and deferred manual UAT; the Redmi
was available for debug installation. **SCOPE:** local release packaging guard and
staged production evidence controls. **ALLOWED PATHS:** Android build configuration,
scripts, release documentation, and this backend roadmap/canonical blueprint.
**FORBIDDEN PATHS:** production configuration/data, Play publication, signing material,
domain/schema/permission changes. **DEPENDENCIES:** existing A12 protected signing,
A13 acceptance/rollback evidence and backend-owned OpenAPI V1.
**API CONTRACT:** unchanged; its checksum is bound into the release evaluation.
**BUILD COMMAND:** `./gradlew.bat testDebugUnitTest assembleDebug lintDebug`.
**MANUAL ACCEPTANCE:** deferred by user; install/launch smoke is not workflow UAT.
**OUTPUT:** reviewable local controls and release-owner runbook; no production rollout.

Implemented in `D:\Github\hris-android`:

- `scripts/a14_release_gate.py`: standard-library offline evidence validator, exact
  AAB/contract SHA-256 binding, app/API/backend/source identities, named gate evidence,
  owner-approved count thresholds, strictly increasing rollout stages, minimum sample
  and observation windows, zero-tolerance integrity/security counters, and final review.
  Missing or invalid evidence returns HOLD/nonzero. Output snapshots use exclusive
  creation and preserve input hashes; external immutable retention remains owner-owned.
- `docs/release/a14-release-record.example.json` and `A14_RELEASE_RUNBOOK.md`: pending
  template, explicit operational metrics, stage decisions, incident/rollback response,
  support ownership and supported-version handoff. Percentages are proposals until
  approved; sign-off references are owner attestations, not independently authenticated.
- Both `assembleRelease` and `bundleRelease` depend on release readiness. URL validation
  parses HTTPS with a hostname and rejects embedded credentials/query/fragment.
  Source contains no new release endpoint, signing material or production activation.

Verification:

- Release gate regression: **15 PASS / 0 FAIL / 0 SKIP**, including malformed inputs,
  pending UAT, missing telemetry, changed artifact/contract, unsafe stage sequence,
  threshold breaches, and refusal to overwrite an existing snapshot.
- Android JVM: **14 PASS / 0 FAIL / 0 SKIP**; `assembleDebug` and `lintDebug` PASS.
  Initial Kotlin DSL compilation failed because the Gradle `java` accessor shadowed
  a fully-qualified URI reference; explicit URI import fixed it and the gate reran green.
- `verifyReleaseReadiness`: expected rejection of missing HTTPS release configuration.
  `assembleRelease --dry-run` confirms the readiness dependency; this is not signed
  release build evidence. Owner-signed release AAB verification remains pending.
- Redmi `2201116SG`, Android 13/API 33: `adb install -r` succeeded; the existing device
  smoke script reported PASS for launch of `1.0.0-rc1-debug`. No cold-launch duration
  was returned, so no timing/performance claim is made. APK SHA-256:
  `69a68126212c12b53ec155bf9f398854a3095d7924aafc25447b71f54385162d`.
- `git diff --check`: PASS in both repositories. Documentation validator still reports
  the six previously recorded governance violations in Phase 5/pilot documentation
  (metadata and duplicate Android canonical authority); no new violation was introduced.

Next priority: focused A13 UAT against the accepted signed candidate when the user
resumes acceptance, then release-owner completion of the production evidence record.
UAT is deliberately deferred, not reported PASS. Actual staged production execution,
observed fleet metrics, legal/policy/signing approvals and post-release acceptance are
external exit criteria; Phase A14 overall is not marked DONE by local tooling alone.

## 34. Android login design checkpoint — 2026-09-16

**Status:** `UI_SOURCE_IMPLEMENTED / BUILD_AND_CONNECTION_DEFERRED / MANUAL_UAT_PENDING`.

**INPUT:** user requested professional Android auth/login matching HRIS SaaS, with
business registration hidden; no system tests, build or launch in this step.
**SCOPE:** native login presentation only. **ALLOWED PATHS:** Android auth Compose UI,
local drawable assets and Android documentation. **FORBIDDEN PATHS:** backend auth,
registration endpoints, production, signing, workspace UI, build/install/launch.
**DEPENDENCIES:** existing `AuthState` and email-login callback.
**API CONTRACT:** unchanged; no new phone/signup/reset connection.
**BUILD COMMAND:** deferred by user, do not execute in this checkpoint.
**MANUAL ACCEPTANCE:** user will review after a separate build/install/launch step.
**OUTPUT:** source UI with design-time previews, no new APK.

Implementation in the Android repository:

- `HrisLoginScreen.kt` implements the branded card, logo/date/clock header, gold or
  silver divider, theme toggle, rounded fields, email/phone selector, password
  visibility, gradient primary action, Employee registration and recovery actions.
- `AuthLoginTheme.kt` scopes web-derived light/dark tokens to authentication; existing
  Employee/Supervisor themes are unchanged. The logo is the first frame of the existing
  web GIF, converted losslessly to a local PNG; no new brand illustration is invented.
- The layout scrolls around the keyboard and supports a bounded reading width without
  a fixed card height. Controls have minimum 48 dp targets; notices expose polite
  accessibility announcements. Button text uses dark ink for gradient contrast.
- Loading preserves form composition, blocks duplicate submit and hides the password.
  Credentials use memory-only state, never `rememberSaveable`. Display-only theme
  preference can survive recreation. The clock is local device time, not Attendance
  business-date authority.
- `AuthView.kt` remains the existing email adapter. Optional phone/Employee signup/
  recovery callbacks default to disabled; no fake success or new backend route exists.
  Business signup has no Android control or entry point. Web login is unchanged.
- Preview declarations cover light, dark, narrow/error, loading, and unavailable state.
  They are source fixtures only and have not been rendered or executed.

No automated tests, lint, build, device installation, launch, or system UAT were run
for this UI change, per the user's explicit instruction. Earlier A14 APK/build evidence
in Section 33 applies to the earlier source and does not verify this design. Exact
rendering, large-font/keyboard layout, accessibility and device behavior remain pending.
Next authorized step is a separate build/install/launch request, followed by manual
UAT; new authentication-action integration remains a separate implementation step.

### Authorized debug launch follow-up

The user subsequently authorized launching on the connected Redmi. `assembleDebug`
passed in 48 seconds; installation with `adb install -r` succeeded without clearing
application data. Android reported `Status: ok`, `LaunchState: COLD`, and `MainActivity`
for `id.my.feira.app.hris.mobile.debug`, with a 2,009 ms launch. APK SHA-256:
`b29737749f2b225f020d0883007d214727b85af0262deb758ceaaeefa78f7d24`.
Current checkpoint: `DEBUG_BUILT_INSTALLED_LAUNCHED / MANUAL_UAT_PENDING`.
No automated suite, lint, account operation, or business-workflow UAT was executed.
The user reviews the visual design on-device; phone/signup/recovery integration remains deferred.

## 35. Reference-image login redesign and launch — 2026-09-16

**INPUT:** user supplied the pastel geometric GMI login reference and authorized
redesign followed by launch on Redmi. **SCOPE / ALLOWED PATHS:** Android auth UI,
local icons and Android documentation. **FORBIDDEN PATHS:** production, backend auth,
new registration/session policy, signing changes. **DEPENDENCIES / API CONTRACT:**
existing email login and AuthState remain unchanged. **BUILD COMMAND:**
`./gradlew.bat assembleDebug`. **MANUAL ACCEPTANCE:** user-owned, pending.
**OUTPUT:** updated source and installed/launched debug APK.

The previous cream-card/clock layout is superseded by a pastel geometric background,
centered GMI company identity, translucent rounded login card, gradient HRIS heading,
Employee Login subtitle, pill method selector, white rounded fields, green/blue primary
button with arrow, Employee registration action, and reference footer/taglines.
Native Canvas facets replace any screenshot background dependency. Scroll/keyboard
handling, password visibility, in-memory credentials and loading/error states remain.
Business registration stays omitted per the prior explicit instruction. The reference's
Remember me checkbox is represented by the existing-session "Sesi aman" indicator;
no unsupported session preference or password persistence is introduced. Phone,
registration and recovery actions remain disabled until their separate integration.

`assembleDebug` PASS (31 seconds). `adb install -r` succeeded without clearing app data.
Launch returned `Status: ok`, `LaunchState: COLD`, `MainActivity`, 2,500 ms.
APK SHA-256: `9a30316fd9f88942d3a1b32b345a35322031bdea4573467ec90e3ea6b2d71810`.
No automated tests, lint, screenshots, or business-workflow UAT were run; visual parity
and usability are for the user's manual review on Redmi. Checkpoint:
`REFERENCE_DESIGN_BUILT_INSTALLED_LAUNCHED / MANUAL_UAT_PENDING`.

### Internal card ornament follow-up

User requested square grid lines and constellation polygons inside the login form.
`authFormPattern` now draws cached square-grid geometry, outlined offset squares,
constellation nodes and polygon edges at 0.45/0.9/1.5 dp behind the form content.
A soft central veil preserves text contrast. Decoration is clipped to the existing
card, noninteractive, static, and introduces no new dependency or auth behavior.

`assembleDebug` PASS (30 seconds); Redmi update install succeeded without clearing data.
Launch returned `Status: ok`, `COLD`, 2,427 ms. APK SHA-256:
`80cceed5a72da53ceced3564bfd765d9d8af9d6f65596582ce2c6b61bb6dfc0d`.
No automated suite/lint or business UAT ran. Visual acceptance remains user-owned.

### Cream-gold card and compact title follow-up

User requested a brighter cream/gold card, a combined `HRIS EMPLOYEE LOGIN` title
at 30% below the former 44 sp heading, and exact single-row description
`Akses layanan kepegawaian anda`. The card and central decorative veil now use warm
cream tones with a subtle gold border. Title retains its bold gradient at a 30.8 sp
maximum; measured width shrinks text only as needed to keep both text elements on
one row without truncation. Form behavior and grid/constellation ornaments are unchanged.

`assembleDebug` PASS (29 seconds); Redmi update installation succeeded without clearing
data. Launch returned `Status: ok`, `COLD`, 2,896 ms. APK SHA-256:
`c7c69bf842ac5182d8281907de9e4ba0cf2ab4a2455a84c511acbce23179cf98`.
No automated suite or lint ran; visual UAT remains with the user.

### Brighter panel and gray/green ornament follow-up

Panel and center veil retain cream with a 15% white color blend for the requested
brightness lift. Internal grid/constellations use only palette gray and green; former
blue/gold ornament accents are replaced. Stroke widths increased 20% to
0.54/1.08/1.8 dp with slightly stronger opacity. Controls and auth behavior are unchanged.
`assembleDebug` PASS (29 seconds); Redmi update install succeeded without clearing data.
Launch: `Status: ok`, `COLD`, 2,188 ms. APK SHA-256:
`ba85cd539dd42670224747f06902ad21e1069ae8015a71b45901cdf8d88bcbdf`.
No automated tests/lint ran; visual acceptance remains manual.

### Identity and tagline alignment follow-up

The company slogan `People Empower Business Forward` now stays on one row beside the
raised logo. `PEOPLE • PROCESS • A BETTER TOMORROW` is 9 sp (one point larger than
before). The panel security line was replaced with the supplied reference text:
`Take the right solution for your business with GROUP MITRA INDONESIA`; the footer is
now a forced single row: `Together We Build a Brighter Tomorrow`.

`assembleDebug` PASS (29 seconds); Redmi update installation preserved app data.
Launch returned `Status: ok`, `COLD`, 5,053 ms. APK SHA-256:
`3088210a7f9d22a7168adbf363769a67802a76f34abc657ef1c6496945245a8b`.
No automated tests/lint ran; visual acceptance remains manual.

## 36. Reference-image Attendance dashboard — 2026-09-16

**INPUT:** user supplied the Attendance dashboard reference and requested existing
actions remain connected, with mocks for unavailable features. **SCOPE / ALLOWED
PATHS:** native Attendance presentation, existing Employee navigation integration,
and Android documentation. **FORBIDDEN PATHS:** backend business rules, schema,
permission model, production, release signing and publication. **DEPENDENCIES / API
CONTRACT:** existing Attendance context, camera/QR capture, presenter/outbox and
capability-filtered Employee destinations. **BUILD COMMAND:** `./gradlew.bat
assembleDebug`. **MANUAL ACCEPTANCE:** user-owned, pending. **OUTPUT:** updated
source and debug APK installed/launched on the previously authorized Redmi.

The dashboard now has the GMI identity, Site header, navy/teal duty banner, shortcut
tiles, schedule/readiness/radius cards, capture panel, Masuk/Pulang actions, and daily
report. Native Canvas waves and architectural lines follow the reference palette;
no reference screenshot is embedded. Secondary services retain their existing
navigation with a Presensi entry to return to the dashboard.

Camera, policy-allowed QR scanning, Refresh, Izin, Notifications and Antrean use
existing callbacks/routes. Full Attendance history, language selection, GPS capture
and connectivity measurement are explicitly labelled mocks. Mock dialogs do not
submit or persist data. Time is labelled device time, not verified server sync.
Runtime roster, duty/readiness and receipt data come from the existing server/cache
contract; synthetic data appears only in a labelled Compose design preview.

Source inspection found the old GPS adapter had no actual coordinate capture and
substituted Site coordinates. This fallback is removed: GPS submission is disabled
until genuine device coordinates can be captured. QR submission remains connected
to server validation and may be rejected if additional location proof is required.
Required selfie, readiness, duty state and loading still guard submission. This is
a UI checkpoint with incomplete GPS functionality, not completed Attendance UAT.

`assembleDebug` PASS; final invocation reports 39 tasks up-to-date and BUILD
SUCCESSFUL in 1 second. `git diff --check` passed. Redmi update installation
(`adb install -r`) succeeded without clearing application data. Launch returned
`Status: ok`, `LaunchState: UNKNOWN (0)`, `MainActivity`, `WaitTime: 3029` ms.
APK SHA-256: `13fbe93d92d1ac8027e2ff5e70a29ff4f4e25af9370c422edad73775e78f1f27`.
No automated test suite, lint, login, attendance submission or visual/device UAT was
performed. Launch confirmation does not prove the authenticated dashboard was
visually reviewed. Checkpoint: `DESIGN_BUILT_INSTALLED_LAUNCHED / MANUAL_UAT_PENDING`.

## 37. Foreground GPS integration after roadmap audit — 2026-09-16

**Status:** `SOURCE_WIRED / STRUCTURE_PASS / COMPILE_PASS / DEVICE_UAT_PENDING`.

**INPUT:** user authorized the recommended next work with accelerated, lightweight
structural verification. **SCOPE / ALLOWED PATHS:** Android foreground GPS, Attendance
UI/presenter wiring and related canonical/execution documentation. **FORBIDDEN PATHS:**
backend business rules, schema, production, signing/publication and real-data UAT.
**DEPENDENCIES:** existing foreground permissions, Android LocationManager, server
Attendance context and encrypted outbox. **API CONTRACT:** existing `lat`, `lon`,
`accuracy`, `device_timestamp`; no new endpoint. **BUILD COMMAND:** attempted
`./gradlew.bat :app:compileDebugKotlin --console=plain`; stopped during stalled Gradle
daemon startup, before compiler output. **MANUAL ACCEPTANCE:** not run. **OUTPUT:**
reviewable source replacing the section 36 GPS mock; no new APK/install claim.

`ForegroundLocation.kt` requests precise device GPS only after a user action, with
fine/coarse permissions requested together, a 15-second timeout, permission/disabled
GPS/error feedback and retry. Listener cleanup runs on success, failure, timeout and
cancellation. Leaving the screen/backgrounding cancels acquisition. Captured fixes
expire after 60 seconds using monotonic time; Site/date changes and backgrounding
clear the fix. This is client capture freshness, not a change to offline-delivery,
geofence or paid-work policy. Android performs no spoof-resistance certification.

Dashboard GPS controls now invoke capture and display its real availability/accuracy.
Submit rechecks permission/freshness and forwards device coordinates, accuracy and
capture time through MainActivity → AttendancePresenter → AttendanceSubmitRequest →
the existing encrypted outbox. Site coordinates are never used as device evidence.
Readiness, duty status and required selfie still guard the action; server acceptance
and receipt remain authoritative. QR behavior and unrelated mock features remain
separate. When returning from external camera capture, acquire GPS again.

Verification: focused structural/payload/manifest checks PASS; `git diff --check`
PASS. An initial structural-check script needed explicit UTF-8 on Windows; rerun PASS.
The initial compile attempt was UNVERIFIED because Gradle startup stalled; only that task's verified
wrapper/child processes were stopped. No unit/integration suite, lint, device GPS,
API submission or UAT was run under the accelerated instruction. Documentation
validation retains the six known violations; they are not a new GPS regression.

Next gate (P1): focused device acceptance with denied/
approximate/precise permission, GPS off/timeout/retry, selfie then GPS, expiry and
background cancellation, followed by check-in/out and server receipt verification in
an authorized disposable environment. Prior A5 acceptance remains historical; this
checkpoint does not close A5/A13 or authorize production release.

### Authorized compile follow-up — 2026-09-16

The user requested compilation of the current Android source.
`./gradlew.bat :app:compileDebugKotlin --console=plain` completed with
**BUILD SUCCESSFUL in 2m 23s**, exit code 0; 8 actionable tasks (2 executed,
6 up-to-date). The earlier startup blocker did not recur. No source correction
was required. Compiler warnings concern deprecated ZXing `IntentIntegrator`, the
existing `Locale(String)` constructor, and unnecessary safe calls; no compile error.
No test suite, lint, APK packaging, installation or device UAT was run. GPS source
now has compile evidence; permission/capture/check-in/out/receipt acceptance remains
pending on an authorized device/environment.

### Device UAT attempt — 2026-09-17

**Status:** `DEVICE_UAT_PARTIAL / REAL_GPS_FIX_PENDING`.
The owner authorized UAT. A byte-identical source snapshot was built as a separate
`.debug.gpsuat` package against a local disposable backend, preserving the existing
app/session. Build passed in 3m 1s; Redmi API 33 installation succeeded after owner
confirmation; cold launch took 2,586 ms and the login form was visible.
The initial MIUI `INJECT_EVENTS` restriction was resolved after owner action.
Device login/bootstrap, session restart, GPS timeout/retry, GPS-off feedback,
permission-denied feedback, background cancellation UI and no-fix submission guards
passed. Approximate-only permission remains inconclusive. Real GPS repeatedly timed
out, so successful capture, expiry, check-in/out and delivery receipts remain pending.
The empty report also displays literal `null` (P2 UI issue). The disposable database
still has zero Attendance events and clean integrity/FK checks. Full evidence is in the
[device UAT record](../../07-EVIDENCE/regression-reports/20260917-android-gps-device-uat.md).

## 38. GPS acquisition repair after repeated online UAT failure — 2026-09-17

The owner reports repeated native GPS failure while browser capture succeeds.
Inspection confirms section 37 selected only `LocationManager.GPS_PROVIDER` and
stopped after 15 seconds. Browser code requests high-accuracy geolocation through
the browser service rather than restricting capture to the satellite provider.

The native adapter now requests Google Play services Fused Location current fixes
with high accuracy and zero historical cache age. A concurrent platform fused/GPS/
network fallback starts after 3 seconds, within one 30-second acquisition deadline.
Missing/disabled providers are skipped without abandoning other available providers.
Precise foreground permission, coordinate/accuracy validity, original sensor timestamp,
60-second capture expiry, background cancellation and server-owned geofence remain.
Incoming samples older than 15 seconds are rejected. No Site coordinates, synthetic
coordinates or new backend policy are used.

Scope is Android capture/dependency/presentation, focused tests and documentation.
The previous authorization to install the online debug build persists; installation
must preserve the app's data. No automated Attendance submission is part of this repair.
Verification results are recorded in the device UAT evidence linked above.

**Result:** `GPS_CAPTURE_PASS / ONLINE_ATTENDANCE_MANUAL_UAT_PENDING`. Six focused
tests passed (0 failed/skipped); online APK built in 2m 43s and update-installed.
Redmi capture and recapture produced visible accuracy ±20 m. Backgrounding cancelled
active acquisition and cleared an acquired fix. No automated production Attendance
submission was performed. Check-in/out and receipts remain owner-manual acceptance.

The owner subsequently confirmed success (`oke berhasil`) and explicitly authorized
publication of all pending changes in both repositories and promotion from dev to main.
This accepts the GPS repair; it does not imply deployment or signed release distribution.
