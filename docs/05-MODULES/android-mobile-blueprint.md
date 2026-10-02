---
title: Android Mobile Blueprint
document_type: canonical
status: ACTIVE
module: android-mobile
owner: mobile-architecture
last_verified: 2026-08-31
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/assignment.py
  - services/employee/
  - services/approval_routing/
  - services/account_provisioning.py
  - services/mobile_api.py
  - contracts/mobile/openapi-v1.yaml
  - migrations/20260831_mobile_api_foundation.sql
  - tests/test_mobile_api_a1.py
  - migrations/
  - tests/
  - static/js/employee_v2_pages.js
  - templates/dashboard/employee_v2_page.html
  - templates/dashboard/supervisor_workspace.html
---

# Android Mobile Blueprint

## 1. Executive Summary

This document is the authoritative architecture boundary for a future native Android
companion application for Employees and field Supervisors. A0 began as a planning
artifact; Phase A1 has since added a local, default-off backend Mobile API foundation.
Phase A2 has created the separate private `itariefda-tech/hris-android` repository and
its non-sensitive Compose shell. No deployment, external enablement, or
production/pilot mutation has been created.

**Decision:** build one role-aware native Android application in a separate repository,
connected only through a dedicated, versioned `/api/v1/mobile/*` contract. HRIS Core
remains the single source of truth and the only business-rule authority. Android owns
presentation, device integration, secure local state, a durable transactional outbox,
and reconciliation—not Employee, Assignment, Roster, Attendance validity, approval,
or Payroll rules.

**Readiness:** backend domain foundations are substantial but Mobile API readiness is
`PARTIAL`. The codebase has canonical Employee/Assignment/Roster/Attendance chains,
idempotent Attendance primitives, a default-off Mobile API V1 with opaque
device-session token lifecycle, backend-owned OpenAPI contract, compatibility endpoint,
and receipt/error envelope. The A2 Android shell is present but has no login, API call,
Attendance, device permission, or production configuration. FCM device registration and
all business-heavy Android features remain future gated work.

Two principles govern all future work:

1. Android process death must never discard a locally committed sensitive mutation.
2. Server acceptance—not local capture or HTTP success alone—is the final domain fact.

## 2. Audit Metadata

| Item | Audit value |
|---|---|
| Audit date/timezone | 2026-08-31, Asia/Jakarta |
| Repository | `hris-saas` local checkout |
| Branch | `dev` |
| HEAD | `e183c5cbd4c57fa279d48e5f971540ac26bfa68d` |
| Initial working tree | Clean; `## dev...origin/dev` |
| Uncommitted changes at audit start | None |
| Audit mode | Read-only runtime/schema/test exploration; documentation-only output |

The audit did not switch branches, pull, stash, reset, commit, deploy, or inspect real
employee/payroll row values. Local code, schema initialization, migrations, and tests
were treated as higher authority than stale prose.

## 3. Current HRIS Architecture Observed

**OBSERVED:** the product is a multi-tenant Flask server-rendered application with JSON
APIs and dashboard JavaScript. `app.py:create_app()` is the composition root and still
owns substantial routing, schema initialization, compatibility behavior, and cross-
domain orchestration. Extracted service boundaries exist for Employee, Assignment,
Organization, PKWT, account provisioning, Duty Coverage, Approval Routing, and Work
Time projections.

**OBSERVED:** SQLite is the locally proven store. Hosted PostgreSQL equivalence is not
proven by this checkout. Runtime startup still creates or extends much of the schema
additively in `app.py:_init_db()`; explicit migrations exist for newer domains.

**OBSERVED:** the web deployment unit is a Dockerized Flask application deployed from
`main`; `deploy.sh` performs a native SQLite backup, application-image rollback, health,
integrity, and foreign-key-delta gates. It does not run domain cutovers or restore the
database automatically.

```mermaid
flowchart LR
    WEB[Web dashboards\nAdmin / HR / Owner / Client / Employee / Supervisor]
    API[Recommended Mobile API\n/api/v1/mobile]
    AND[Future native Android\nEmployee + Supervisor]
    CORE[Flask composition root\nCanonical services and guards]
    DB[(HRIS database)]
    FILES[(Private upload/evidence storage)]
    EXT[External services\nFCM / Play Integrity / Play]

    WEB --> CORE
    AND --> API
    API --> CORE
    CORE --> DB
    CORE --> FILES
    AND -. device attestation / notifications .-> EXT
    CORE -. push dispatch / integrity verification .-> EXT
```

The Mobile API is a recommended adapter inside the existing deployable backend at
first. It must call canonical services; it is not a second backend or a reason to split
the system into microservices.

## 4. Relevant Modules Observed

| Module | Observed mobile relevance | Current confidence |
|---|---|---|
| SaaS Platform | Tenant, package/module gates, permission and session infrastructure | PARTIAL |
| Employee | Canonical person/lifecycle; assisted User provisioning relation | PARTIAL but mature local foundation |
| Organization | Position/department masters; not deployment authority | PARTIAL |
| Assignment | Dated Client/Site deployment and eligibility | PARTIAL; Employee-first cutover complete |
| Shift & Work Mode | Shift policy, Work Mode snapshot, canonical daily Roster | PARTIAL; local/runtime foundation broad |
| Attendance | Web capture, GPS/selfie/QR, events, calculations, correction, breaks | PARTIAL; physical-device evidence missing |
| Leave | Request/approval lifecycle and Attendance effect | PARTIAL |
| Timesheet/Overtime | Reviewed/locked time authority and approvals | PARTIAL; external acceptance pending |
| Payroll | Server calculation and read projection | PARTIAL; mobile must remain read-only |
| Approval Routing | Default-off, tenant-scoped, versioned approval tasks and Supervisor inbox | PARTIAL/transitional rollout |
| Reporting | Read-only projections only | PARTIAL |
| Patrol Ops | Optional add-on with device-heavy requirements | PARTIAL; later capability |

Evidence: `docs/03-MODULE_STATUS.md`, `docs/05-MODULES/*.md`, `app.py`, and the
domain-specific tests listed in the front matter.

## 5. Canonical Domain Sources

```mermaid
flowchart TD
    U[User account\nAuthentication identity]
    E[Employee\nPerson and lifecycle]
    EM[Employment / PKWT\nEligibility context]
    A[Assignment\nDated Client/Site deployment]
    R[employee_rosters\nDaily schedule authority]
    AE[attendance_events\nImmutable operational facts]
    AC[attendance_calculations\nDerived result]
    T[Approved + locked Timesheet]
    O[Approved Overtime\nLocked period]
    P[Payroll\napproved_timesheet_and_overtime]
    REP[Reports / mobile projections]

    U -. explicit provisioning relation .-> E
    E --> EM
    E --> A
    EM --> A
    A --> R
    R --> AE
    AE --> AC
    AC --> T
    T --> O
    T --> P
    O --> P
    P --> REP
```

Canonical decisions:

- User identity is not Employee identity. `employee_account_provisionings.user_id ->
  employee_id` is the preferred assisted-account relation; email is not identity
  authority. Evidence: ADR-002, `services/account_provisioning.py`,
  `app.py:_employee_for_user()` and `_get_active_assignment()`.
- Assignment is a separate dated domain, not mutable Employee placement fields.
  Evidence: ADR-003 and `services/assignment.py`.
- `employee_rosters` is the only daily schedule authority. Runtime resolution is
  roster-only; Rotation/Crew and publication tables provide authoring/lifecycle
  evidence. Evidence: ADR-004 and `app.py:_resolve_employee_work_plan_with_conn()`.
- Official time-to-pay authority is `attendance_events -> attendance_calculations ->
  approved/locked Timesheet -> approved Overtime/locked period -> Payroll`. Evidence:
  ADR-005 and `tests/test_payroll_source_ds5.py`.

## 6. Existing Mobile/Web Capabilities

**OBSERVED:** Employee V2 is responsive web UI, not a native application. It currently
uses browser geolocation, `getUserMedia`, multipart selfie upload, browser QR handling,
and existing session-authenticated JSON routes. Evidence:
`templates/dashboard/employee_v2_page.html`, `static/js/employee_v2_pages.js`, and
`tests/test_attendance_local_release_verification.py`.

**OBSERVED:** current Employee-accessible capabilities include Attendance readiness,
proof issuance, check-in/out, breaks, daily/history summaries, Leave request/history,
regularization request, schedule projection, and personal Payroll JSON. Relevant routes
include `/api/attendance/*`, `/api/leave/*`, `/api/employee/dashboard-v2*`, and
`/api/payroll/my`.

**OBSERVED:** a mobile-first Supervisor web workspace exists at `/dashboard/supervisor`
with `/api/supervisor/approvals*`. It is strictly limited to assigned current approval
steps and currently allowlists `leave_absence` and `duty_coverage_planned`. It is not a
global team dashboard. Evidence: `app.py:supervisor_bp()`, `supervisor_api_bp()`, and
`services/approval_routing/supervisor_inbox.py`.

**NOT FOUND:** native Android source, Gradle, Compose, PWA service worker/manifest,
OpenAPI Mobile contract, `/api/v1/mobile/*`, mobile access/refresh tokens, FCM device
registration, Play Integrity verification, and durable Android sync records.

## 7. Legacy/Transitional Findings

| Finding | Classification | Mobile rule |
|---|---|---|
| Browser cookie session + CSRF is current auth | Canonical for web, unsuitable as mobile target | Do not copy; design token/device session in A0/A1 |
| `/api/v1/attendance` is Client/Admin read API; supplied bearer tokens are disabled | Existing non-mobile API | Never treat as Mobile API |
| Legacy `attendance` rows remain in writer bridge | Transitional compatibility | Mobile mutation calls canonical writer adapter; never consume legacy row as Payroll truth |
| `assignments.employee_user_id` remains optional compatibility relation | Transitional | Mobile bootstrap resolves explicit User→Employee relation first |
| Legacy Work Mode keys `MOBILE`/`HYBRID` are read-only | Legacy | Do not expose as authoring truth |
| `employee_rosters.employee_user_id` remains compatibility data while `employee_id` is canonical | Transitional schema | Contract exposes Employee/Roster DTO, not table columns |
| Approval Routing is default-off and not tenant-rollout complete | Transitional capability | Capability returned by server; no hardcoded Supervisor menu |
| Notification API found only for Admin | Capability gap | Employee/Supervisor notification feed requires new server capability |
| Payroll personal endpoint returns records but no dedicated payslip document publication contract was found | Gap | Payslip is later/read-only until publication/authorization contract exists |
| Physical GPS/camera target evidence is absent | Verification gap | Real-device pilot is a hard release gate |

One documentation drift was confirmed: old schema creation blocks in `app.py:_init_db()`
still show User-owned Assignment/Roster base definitions, while migrations/runtime
additive guards and current services establish Employee-first authority. Mobile must
follow the proven service/migration target, never copy those base DDL fragments.

## 8. Android Architectural Decision

**RECOMMENDED:** one native Android application with layered architecture, unidirectional
data flow (UDF), offline-capable repositories, and server-returned entitlements. Keep
the first repository deliberately small: one app module plus focused core/data/feature
modules only when ownership or build isolation justifies them.

```mermaid
flowchart TD
    UI[Compose UI + navigation\nstate, accessibility, Indonesian copy]
    VM[ViewModel + UDF\nStateFlow / effects]
    UC[Use cases\nOnly for meaningful orchestration]
    REPO[Repositories\nSingle interface per domain projection]
    LOCAL[Room + DataStore\ncache, outbox, sync metadata]
    REMOTE[Retrofit + OkHttp\nMobile API DTOs]
    WORK[WorkManager\nDurable sync/reconciliation]
    DEV[Device adapters\nCameraX / Location / QR / Keystore]

    UI --> VM
    VM --> UC
    VM --> REPO
    UC --> REPO
    REPO --> LOCAL
    REPO --> REMOTE
    WORK --> REPO
    REPO --> DEV
```

Domain objects and API DTOs must not leak Room entities into UI or HRIS table names
into Android. Use cases are optional; do not create one class for every trivial read.

## 9. Why Native Android

Native Android is justified by durable offline work, controlled camera capture,
foreground location capture, OS-resilient background retry, encrypted credentials,
biometric credential unlock, QR scanning, FCM, device lifecycle handling, and low-end
device performance. These are operational requirements, not visual preference.

## 10. Why Not WebView/PWA/TWA

The responsive web app remains useful but does not satisfy the required durable local
transaction/outbox and restart/reboot recovery contract. WebView/TWA would preserve
browser-session coupling and add a shell without creating reliable native persistence.
PWA capabilities vary with browser/OS lifecycle and do not provide the desired
deterministic CLI-built native integration. Web surfaces remain independent and must
continue to work.

## 11. Core/Web/Mobile Boundary

| Concern | Core/Web owner | Android owner |
|---|---|---|
| Authentication truth, account revocation | Server | Credential presentation and secure local storage |
| Employee/Employment/Assignment | Server | Read-only projection/cache |
| Roster/Work Mode/Attendance policy | Server | Read-only projection; evidence capture guidance |
| Attendance validity/business date/late result | Server | Durable capture and submission of evidence |
| Leave/regularization/overtime workflow | Server | Draft UI, submission, status display |
| Supervisor scope/decision authorization | Server | Scoped inbox and decision intent |
| Payroll/tax/BPJS/calculation | Server | Published read-only presentation only |
| Offline retry/idempotency key | Shared contract | Durable outbox and stable client event ID |
| Audit receipt | Server signs/returns | Stores and displays bounded receipt |

HRIS Web changes that do not alter Mobile API semantics remain independent:

- **GREEN:** templates, CSS, navigation, web dashboards, internal refactor, or schema
  optimization with unchanged contract.
- **YELLOW:** Attendance/Roster/Assignment/Leave/Supervisor eligibility behavior;
  requires compatibility tests and release notes, ideally server-only.
- **RED:** a new device capability, breaking contract, new evidence requirement,
  background location/patrol, liveness, or new offline mutation.

## 12. Repository Strategy

**Decision:** create a separate future repository, recommended name
`itariefda-tech/hris-android`. Do not place Gradle/SDK artifacts inside `hris-saas`.

Reasons: smaller agent context, isolated build/release lifecycle, independent Git
history and CI, reduced blast radius, no Gradle dependency in the Flask checkout, and
clear Play release ownership. Cross-repository coupling is limited to a versioned
OpenAPI contract and compatibility tests. The backend owns the canonical OpenAPI file;
Android may consume a pinned generated/synchronized artifact but must not share runtime
implementation.

## 13. Target Android Stack

| Layer | Baseline decision |
|---|---|
| Language/UI | Kotlin, Jetpack Compose, Material 3 |
| Architecture | Layered + UDF + ViewModel + repositories; use cases when justified |
| Async | Coroutines + Flow |
| Network | Retrofit + OkHttp + Kotlin Serialization |
| Local | Room for cache/outbox; DataStore for non-secret preferences |
| Durable work | WorkManager with unique work and network constraints |
| Device | CameraX, Fused Location Provider, CameraX + ML Kit Barcode Scanning |
| Notifications | FCM; notification payload is a refresh hint, never truth |
| Secrets | Android Keystore-backed credential encryption |
| Local unlock | Android Biometric API, optional |
| Integrity | Play Integrity risk signal for selected sensitive operations |

**SDK baseline:** `minSdk = 26` is the initial compatibility target because it supports
Android 8-era field devices while avoiding a larger legacy compatibility surface.
It must be confirmed against an anonymized fleet/device survey in A0. `targetSdk = 36`
is the current release baseline. Official Google guidance states that from 31 August
2026 new apps and updates must target Android 16/API 36 or higher; the policy and all
dependency/behavior-change compatibility must be reverified immediately before A2 and
again before release:
[Android target API requirement](https://developer.android.com/google/play/requirements/target-sdk),
[Android 16 behavior changes](https://developer.android.com/about/versions/16/behavior-changes-16).

Do not freeze library versions in this planning document; A2 must select mutually
compatible stable versions from official release notes and commit a dependency lock/
version catalog.

## 14. CLI-First Development Environment

Primary environment: Windows + VS Code + PowerShell + Git + supported JDK + Android
SDK Command Line Tools + Gradle Wrapper + ADB + physical Android devices.

Future repository commands must include:

```powershell
.\gradlew.bat --version
.\gradlew.bat clean assembleDebug
.\gradlew.bat lintDebug
adb devices
adb install -r <debug-apk-path>
adb logcat
.\gradlew.bat bundleRelease
```

Every command, SDK component, JDK version, environment variable, debug base URL, and
device installation step must be documented and reproducible in a clean shell. The
repository must contain `gradlew`, `gradlew.bat`, and `gradle/wrapper/*`; global Gradle
is forbidden as a build prerequisite.

## 15. No-Android-Studio Contract

No required step may say “open Android Studio,” “Sync Project,” “click Run,” “use Device
Manager,” or depend on hidden IDE state. Android Studio may be an optional diagnostic
tool, never a build or release dependency. XML/Compose previews, emulator GUI, and IDE
profilers cannot be phase exit criteria. Equivalent Gradle/ADB commands and text reports
must exist.

## 16. Agent-First Development Model

Future `AGENTS.md` in `hris-android` must define repository authority, allowed paths,
architecture rules, data sensitivity, dependency approval, CLI commands, manual handoff,
and prohibited cross-repository assumptions. Every task brief must contain:

```text
INPUT / SCOPE / ALLOWED PATHS / FORBIDDEN PATHS / DEPENDENCIES
API CONTRACT / BUILD COMMAND / MANUAL ACCEPTANCE / OUTPUT
```

Use one implementation agent per bounded owner plus an independent review pass; avoid
six concurrent agents changing shared foundations. A0 needs one architecture/backend
contract owner and one reviewer. A2–A5 can use one Android foundation owner and one
backend owner, with a security/review specialist at gates. Employee and Supervisor
feature work can split only after shared auth/sync contracts are frozen.

## 17. Employee Mobile Scope

| Priority | Capability | Reason |
|---|---|---|
| MUST HAVE V1 | Login/session, bootstrap, Home, today Assignment/Roster, Attendance check-in/out, offline status, receipt, recent Attendance history, Profile/logout | Operational core and existing canonical sources |
| MUST HAVE V1 | GPS and policy-driven selfie capture | Existing Attendance supports evidence and policy |
| SHOULD HAVE V1 | Schedule, Leave request/status, regularization request/status, notifications inbox | Existing domain routes exist, but mobile contracts must be normalized |
| V1.x | QR attendance | Existing signed/time-windowed/site-bound semantics exist; native scanner and replay review required |
| V1.x | Timesheet read/status and employee Overtime request if product confirms role | Server domains exist; employee-specific mobile UX/eligibility needs contract freeze |
| LATER | Published payslip, document download | Publication/document authorization contract not found |
| OUT OF SCOPE | Payroll calculation, Employee admin editing, Roster authoring, tax/BPJS calculation, Patrol background tracking | Server/admin or separate capability |

## 18. Supervisor Mobile Scope

| Priority | Capability | Reason |
|---|---|---|
| MUST HAVE V1 | Role-aware Home, assigned approval summary/list/detail/decision/history, offline read cache, online-only decision with idempotency | Existing scoped Supervisor inbox is proven |
| SHOULD HAVE V1 | Team-today read projection, missing/late summary, scoped notifications | Useful field workflow but requires new sanitized server projections |
| V1.x | Attendance regularization and Overtime approvals | Current routing adapters exist but Supervisor workspace allowlist does not expose them |
| LATER | Scoped Roster view and manual Attendance | High authority/risk; current Admin routes must not be reused blindly |
| OUT OF SCOPE | Global employee directory, Admin dashboards, Payroll generation, policy authoring, unrestricted Client/Site filters | Would leak Admin/HR authority |

One APK/application serves both roles. Bootstrap entitlements determine navigation;
server authorization remains final. Benefit: one release, shared secure/sync foundation,
and seamless dual-role capability. Risk: accidental role leakage; mitigate with deny-by-
default server scopes, capability allowlists, distinct repositories/use cases, and
cross-role negative tests.

## 19. Mobile API Architecture

Use `/api/v1/mobile` as a dedicated Flask adapter that resolves authenticated User,
canonical Employee, tenant, permissions, and scoped resources before calling existing
domain services. Never call Jinja routes, scrape HTML, or expose database table shapes.

Recommended minimal taxonomy after A0 contract freeze:

```text
/api/v1/mobile/auth/*
/api/v1/mobile/bootstrap
/api/v1/mobile/me
/api/v1/mobile/schedule/today
/api/v1/mobile/attendance/*
/api/v1/mobile/leave/*
/api/v1/mobile/regularizations/*
/api/v1/mobile/notifications/*
/api/v1/mobile/supervisor/approvals/*
/api/v1/mobile/payslips/*            # later, only when publication exists
```

Do not create empty taxonomy endpoints. Timesheet/Overtime paths are added only when a
V1.x UX and authorization contract is approved.

### API candidate matrix

| Capability | Existing source | Candidate endpoint | Mutation | Offline | Idempotent | Release |
|---|---|---|---:|---:|---:|---|
| Login/refresh/logout | Web login + `user_sessions`; mobile tokens NOT FOUND | `/auth/login`, `/auth/refresh`, `/auth/logout` | Yes | Login no; refresh retry | Yes for refresh/logout | A1/A3 |
| Bootstrap | Multiple current resolvers; consolidated endpoint NOT FOUND | `/bootstrap` | No | Cached | N/A | V1 |
| Profile/identity | Employee/provisioning/Assignment services | `/me` | No | Cached | N/A | V1 |
| Today schedule | `_resolve_employee_work_plan*` | `/schedule/today` | No | Cached snapshot | N/A | V1 |
| Attendance readiness | `_attendance_readiness_for_user()` | `/attendance/readiness` | No | Cached guidance, refresh preferred | N/A | V1 |
| Check-in/out | `_create_attendance_record()` + canonical writer | `/attendance/events` | Yes | Durable outbox | Required | V1 |
| Attendance receipt/status | `attendance_events`, calculations | `/attendance/events/{client_event_id}` | No | Reconcile | N/A | V1 |
| Attendance history | current today/summary APIs + canonical source | `/attendance/history` | No | Cached recent window | N/A | V1 |
| Leave request/status | Leave owner routes/helpers | `/leave/requests` | Yes | Draft local; submission queued only after contract proof | Required | V1 |
| Regularization | Attendance correction owner | `/regularizations` | Yes | Draft local; queued | Required | V1 |
| Supervisor approvals | `SupervisorApprovalInbox` + adapters | `/supervisor/approvals/*` | Decision | Read cached; decision online/queued only if safe | Required | V1 |
| Notifications | Admin-only API; employee feed NOT FOUND | `/notifications` | Read/ack | Cache/read ack retry | Ack required | Requires server capability |
| Timesheet | Canonical Timesheet API/domain | `/timesheets/*` | Maybe | Read cache | Mutation required | V1.x decision |
| Overtime | Canonical Overtime API/domain | `/overtime/*` | Maybe | Read cache | Mutation required | V1.x decision |
| Payslip | `/api/payroll/my`; publication document NOT FOUND | `/payslips/*` | No | Metadata only by default | N/A | Later |
| QR | `_build_qr_payload()`, `_validate_qr_data()` | Evidence inside Attendance event | Yes | Token expiry limits offline use | Attendance key | V1.x |

## 20. API Versioning

No breaking change is allowed in `/api/v1/mobile/*` without Mobile Compatibility
Review. Additive optional fields and new endpoints are compatible. Renaming/removing a
field, changing type/meaning/default, tightening required evidence without capability
negotiation, changing error semantics, or changing authorization scope is breaking and
requires `/api/v2/mobile/*` plus a migration window.

The server publishes `api_version`, `minimum_supported_version`,
`recommended_version`, and support dates. V1 remains available until the published
support window ends and active usage is below an approved threshold. Deprecation needs
telemetry, release notes, an in-app warning, and an operational rollback path.

## 21. Authentication

**OBSERVED:** `/api/auth/login` creates a Flask cookie session, CSRF token, and optional
`user_sessions` audit record. Bearer token handling in `/api/v1/attendance` is disabled
for current Client API tokens. This is not a mobile authentication scheme.

**RECOMMENDED:** A0 must choose short-lived access tokens plus rotating, one-time-use
refresh tokens tied to a device session. Store only refresh-token hashes server-side;
rotate on every refresh; detect reuse; revoke the token family on reuse, logout,
password reset, disabled User/Employee, onboarding reset, or administrator revocation.
Return access tokens in response bodies only over TLS; never put tokens in URLs or logs.

Android stores the refresh credential encrypted with a Keystore-backed key. Access
tokens should remain memory-first and short-lived. App reinstall creates a new device
session; restored backups must not restore usable credentials. Password reset and
account revocation force reauthentication.

## 22. Authorization

Every request resolves token → active User → tenant → explicit User/Employee relation →
active Employment/Assignment where required → role/permission → Client/Site/resource
scope. Client-supplied tenant, Employee, Assignment, or Site IDs are never trusted.

Bootstrap capability flags influence presentation only. They cannot authorize an
operation. Supervisor decisions additionally require exact assigned current approval
step, expected routing/domain revisions, request key, and owning adapter. Preserve the
current fail-closed behavior of `SupervisorApprovalInbox`.

## 23. Bootstrap

Recommended response contains only startup-critical projections:

- server time/timezone and compatibility status;
- User ID, Employee ID/business number/name, role and bounded entitlements;
- active Employment/Assignment summary;
- today Roster/Work Mode/readiness summary;
- tenant-scoped feature capabilities;
- notification unread count and sync cursor.

Do not include full Employee profile, large histories, payslip values, or all Roster
months. Render cached state first, refresh bootstrap, then fetch feature detail lazily.
Use ETag/revision/delta cursors where practical.

## 24. Offline-First Model

Attendance uses local-first durable transaction semantics:

```mermaid
sequenceDiagram
    actor Employee
    participant Android
    participant Room
    participant Worker as WorkManager
    participant API as Mobile API
    participant Service as Attendance owner
    participant DB as HRIS DB

    Employee->>Android: Press Check-in
    Android->>Android: Capture GPS/selfie/QR evidence
    Android->>Room: Atomic local event + evidence reference
    Room-->>Android: LOCAL_SAVED receipt
    Android-->>Employee: Saved on device; pending sync
    Worker->>Room: Lease PENDING event
    Worker->>API: POST event + Idempotency-Key
    API->>Service: Revalidate identity/Assignment/Roster/policy
    Service->>DB: Insert/replay canonical event
    DB-->>Service: Server reference
    Service-->>API: Accepted receipt
    API-->>Worker: Receipt + business date/server time
    Worker->>Room: Mark SYNCED, retain bounded receipt
```

Local save is not “attendance accepted.” The UI must show pending versus verified
clearly. Mutations that cannot safely be queued (for example a stale Supervisor
decision) remain online-only unless A0 defines deterministic conflict behavior.

## 25. Local Room Model

Candidate entities, deliberately not a copy of HRIS:

| Local entity | Purpose | Retention |
|---|---|---|
| `session_state` | Non-secret identity/session metadata | Until logout/account switch |
| `bootstrap_cache` | Last safe startup projection/revision | Replace on refresh; clear on logout |
| `schedule_cache` | Today/recent/upcoming Roster DTO | Bounded 45 days; server refresh |
| `attendance_outbox` | Durable client event, state, hashes, retry metadata | Until synced + support window; rejected retained visibly |
| `evidence_file` | Private temporary selfie reference/hash/upload state | Delete after receipt + grace period or explicit terminal cleanup |
| `receipt_cache` | Server reference/status/business date | Recent 90 days by default, product decision |
| `request_draft` | Leave/regularization local drafts | Until submit/cancel/expiry |
| `notification_cache` | Sanitized inbox metadata | Bounded count/age |
| `sync_cursor` | Delta cursors/revisions | Until account reset |

Room encryption at rest is **DEFERRED** pending threat/risk and supported library
selection. Regardless, secrets stay outside Room, sensitive values are minimized, DB
backup is disabled or explicitly excluded, and evidence files live in app-private
no-backup storage.

## 26. Transactional Outbox

Use a compact state machine:

| State | Setter/transition | Retry | User message | Reconciliation |
|---|---|---|---|---|
| `LOCAL_SAVED` | App transaction after evidence file is durable | Immediately becomes pending | “Tersimpan di perangkat.” | Not server truth |
| `PENDING_SYNC` | App/worker | Eligible with network | “Menunggu jaringan.” | Query by client event before ambiguous resend |
| `SYNCING` | Worker lease | Lease timeout returns to retry | “Mengirim…” | Single local lease; server idempotency still required |
| `RETRYING` | Retryable network/5xx/429 | Bounded exponential backoff + jitter | “Akan dicoba otomatis.” | Preserve same event ID and evidence |
| `SYNCED` | Accepted/replayed server receipt | No | “Terverifikasi.” | Receipt is final local projection |
| `REJECTED` | Non-retryable domain rejection | No automatic retry | Human explanation + next action | Server response retained; create a new event only after user correction |
| `CONFLICT` | Stale Roster/revision/already-closed ambiguity | No blind retry | “Perlu ditinjau.” | Fetch authoritative state and show resolution |
| `EXPIRED` | Evidence/token policy expired before acceptance | No | “Bukti kedaluwarsa; lakukan ulang.” | Never rewrite original event |

`DRAFT` is used only before an Attendance action is committed and may be discarded.
There is no separate `SERVER_ACCEPTED` versus `SYNCED` state: once a valid receipt is
atomically persisted, it is `SYNCED`.

## 27. WorkManager Strategy

Use unique per-account sync work and a database lease; do not rely on an always-running
process. Network-constrained work drains the outbox in bounded batches. Backoff is
exponential with jitter and respects `Retry-After`. A periodic reconciliation worker
is a safety net, not the primary trigger. App startup and connectivity changes enqueue
immediate unique work.

Foreground service is not required for basic Attendance. A user-visible foreground
upload may be considered only for unusually large evidence and must be separately
justified. Boot receivers are unnecessary for correctness when WorkManager persists
work; A4 must prove actual reboot behavior on supported devices.

## 28. Idempotency

Choose one canonical UUIDv4 `client_event_id` generated before local commit. Send it in
both the JSON/multipart body and `Idempotency-Key` header. Server uniqueness scope is
`(tenant_id, authenticated_user_id, operation_type, client_event_id)` and the stored
idempotency record binds a canonical request digest. Same key + same digest returns the
original receipt; same key + different digest returns `IDEMPOTENCY_CONFLICT`.

The existing Attendance `source_request_id`/unique `attendance_events.idempotency_key`
is a useful primitive, but A1 must expose a transactionally durable mobile receipt and
handle concurrent retries without depending on the legacy `attendance` projection.
Every sensitive mutation—including Leave submission, approval decision, notification
ack, and logout/refresh rotation—needs an explicit replay contract.

## 29. Recovery & Reconciliation

```mermaid
flowchart LR
    C[Local transaction committed] --> K[App killed / swiped]
    K --> B[Phone reboot or later app launch]
    B --> W[WorkManager resumes unique work]
    W --> Q{Server status by client_event_id}
    Q -->|Accepted| S[Persist receipt; SYNCED]
    Q -->|Unknown| R[Retry same event and digest]
    Q -->|Rejected/conflict| U[Persist terminal state; user action]
    R --> Q
```

Required cases:

- response lost after server commit: status query or replay returns the same receipt;
- stale Roster changed while offline: server evaluates current business rules and
  returns accepted, rejected, or explicit conflict—Android never silently rewrites;
- app/reboot: Room state and private evidence remain; worker resumes;
- logout with pending events: block destructive cleanup until user chooses a defined
  policy. Default: attempt sync, retain encrypted/account-bound pending data, and show
  warning; never upload under another account;
- reinstall: app-local pending events are lost unless device backup was explicitly
  designed, so verified receipts remain retrievable from server. Disable Android backup
  for credential/outbox/evidence storage.

## 30. Attendance Integration

Android sends evidence/context: `client_event_id`, action, capture method, location,
accuracy, capture time, device time/timezone, selfie file/hash when required, QR token,
app/build metadata, and last-known bootstrap/Roster revision. Server re-resolves active
User/Employee, Employment, Assignment, current canonical Roster, publication gate,
Work Mode, policy, Site, approved Leave, duplicate state, and business date.

Time fields are distinct:

- `device_captured_at`: evidence only;
- `server_received_at`: transport arrival;
- `server_processed_at`: decision time;
- `business_date`: server-derived using Site timezone and overnight Roster;
- `timezone`: IANA identifier used for the decision.

Existing code already has Site timezone fallback, overnight checkout handling,
Roster-derived business date, GPS/selfie/QR validation, and canonical event snapshots.
It must be adapted behind Mobile API rather than copied into Kotlin.

The success screen is a digital receipt, not a screenshot of raw evidence:

```text
CHECK-IN TERVERIFIKASI
Tanggal / business date / waktu server / Employee / Site / action
Server reference / sync status
```

Do not show coordinates, selfie, salary, or internal IDs unless operationally required.

## 31. Roster/Assignment Integration

Bootstrap and schedule DTOs expose stable business projections, not table fields.
Assignment remains dated Client/Site context. Roster supplies date, shift, Work Mode,
publication/readiness, and revision. Android may cache a Roster but must send its
revision as context only; server decides against current authoritative state. Android
never manufactures a Shift or uses Assignment as a schedule fallback.

## 32. Leave Integration

The server owns type availability, effective policy, Assignment period containment,
overlap, attachment validation, approval routing, paid/unpaid classification, and
Attendance effect. Android may keep a local draft and private attachment. Submission
uses idempotency and returns request reference/status/revision. Only approved canonical
Leave affects Attendance. Supervisor authority must follow assigned routing scope, not
the broad legacy `_can_approve_leave` route.

## 33. Timesheet/Overtime Integration

V1 should not expose broad Admin Timesheet/Overtime endpoints. V1.x may present the
Employee's reviewed period and create an eligible Overtime request only after a server
contract proves self-scope, canonical Timesheet dependency, revision, and idempotency.
Supervisor approval requires explicit Approval Routing exposure. Locks, calculations,
rates, and Payroll eligibility remain server-owned.

## 34. Payslip Boundary

Android never calculates Payroll, PPh 21, BPJS, allowance, deduction, overtime amount,
or THR. A payslip feature is read-only and requires a canonical publication state,
employee self-authorization, period metadata, secure streaming/download, revocation,
and audit. `/api/payroll/my` alone is insufficient evidence of a published payslip
document contract. Local payslip files should be opt-in, app-private, no-backup, and
cleaned on logout/retention expiry.

## 35. Location/GPS

Request foreground precise location only at a user-initiated capture. Submit latitude,
longitude, accuracy, capture timestamp, and available provider/mock-risk context.
Android may warn about poor accuracy but must not hardcode radius. Server-owned Site/
Work Mode/Attendance policy decides geofence and risk behavior. Do not request
background location for basic Attendance.

Current Android adapter requests high-accuracy current location through Google Play
services Fused Location, with zero historical-cache age requested. After 3 seconds,
available platform fused/GPS/network providers provide a concurrent fallback, including
when Play services is unavailable. Capture has one visible 30-second total timeout;
the first valid device fix wins. Precise/coarse permission is requested together and
precise permission remains required. Samples older than 15 seconds or with invalid
coordinates/accuracy/timestamps are rejected before display. Fused requests and platform
listeners are cancelled on success, failure, timeout or screen/background cancellation.
Device fixes remain memory-only
until submission and expire after 60 seconds using the monotonic device clock; Site/
business-date changes and backgrounding invalidate them. This freshness bound concerns
the capture UI only, not server offline-delivery or paid-work policy.
The existing Mobile V1 `lat`, `lon`, `accuracy`, and `device_timestamp` fields carry
device evidence through the encrypted outbox; Site coordinates are never substituted.
GPS accuracy is displayed without making a local geofence acceptance decision.
Redmi capture/recapture and foreground invalidation were verified on 2026-09-17;
the owner subsequently confirmed GPS success. Broader permission/device matrices and
Attendance receipt acceptance remain separate from this focused GPS acceptance.

## 36. Camera/Selfie

CameraX captures into app-private, no-gallery/no-backup storage. Normalize orientation,
strip unnecessary EXIF, recompress to a server-negotiated maximum dimension/quality,
hash the final upload bytes, and atomically link the file to the outbox event. Never log
or index the image. Delete after server receipt plus a short recovery grace period;
retain rejected evidence only for a bounded, disclosed support window.

The current server accepts up to 10 MiB Attendance uploads, but this is not a mobile
upload target. A0 must set design targets (candidate: JPEG under 1 MiB where quality is
adequate) and verify low-light/low-end cameras. Liveness/face matching is not V1.

## 37. QR/Barcode

Use CameraX + ML Kit Barcode Scanning. Existing QR payloads are HMAC-signed,
time-windowed, action-aware, and optionally Site-bound in `app.py:_build_qr_payload()`
and `_validate_qr_data()`. A0 must decide whether this exact semantic becomes the V1
contract, remove the misleading legacy `DEMO_QR_PREFIX` naming if canonicalized, and
prove replay behavior. QR remains server-validated and may expire while offline; the
app must explain this rather than queue an inevitably invalid token indefinitely.

## 38. Notifications

FCM carries opaque event type/reference and prompts an authenticated refresh. Do not
put salary, Leave reason, coordinates, or personal details in notification payloads or
lock-screen text. Candidate events: Roster change, Leave/regularization/Overtime status,
Supervisor pending approval, and payslip publication. Device-token registration and
revocation are new A1 capabilities. Notifications are never the source of truth.

## 39. Biometrics

BiometricPrompt is optional local convenience to unlock a Keystore-protected refresh
credential or local sensitive screen. It is not authentication proof to HRIS and not
Attendance biometric verification. Provide device credential/password fallback as the
approved product policy. Logout/account revocation destroys local credential material;
device change/reinstall requires server login.

## 40. Play Integrity

Use Play Integrity as one risk signal for login/session registration and selected
Attendance/approval operations after A10 threat-model validation. Bind nonce/request
hash to the server challenge and client event, verify server-side, enforce freshness,
and retain a redacted verdict summary. Define degrade/deny/manual-review behavior by
tenant policy. Integrity cannot replace authentication, Roster, GPS, evidence,
authorization, or audit and cannot make a device fully trusted.

## 41. Privacy/Data Classification

| Class | Examples | Local policy |
|---|---|---|
| PUBLIC | Store listing, generic help | Cache allowed |
| INTERNAL | Feature capabilities, generic Site label | Bounded cache |
| CONFIDENTIAL | Employee profile, Roster, Leave status | Minimum cache, no logs/backup, clear on logout |
| HIGHLY SENSITIVE | Payslip values/document, tokens, personal documents | Secret in Keystore; files opt-in/private; strict screen/log/cache policy |
| TEMPORARY EVIDENCE | Selfie, location capture, QR token | Private no-backup storage, hashed reference, shortest retention |

Never log passwords, tokens, Authorization headers, full personal identifiers,
coordinates, selfie/document bytes, Leave reasons, or salary values. Diagnostic logs
use correlation ID, endpoint class, status/error code, retry count, timing, app version,
and redacted device category. Disable third-party analytics for sensitive screens/events
unless a separate privacy decision explicitly approves a minimized schema.

Use `FLAG_SECURE` only for screens whose leakage risk (payslip/token recovery) outweighs
support/accessibility costs; do not blanket-disable screenshots without product review.

## 42. Security Threat Model

| Threat | Treatment | Primary controls | Residual position |
|---|---|---|---|
| Stolen refresh token | Prevent/detect | Keystore, rotation, family reuse detection, revoke | Compromised unlocked device remains risk |
| Replay/duplicate Attendance | Prevent | client event ID, digest binding, unique server record, receipt replay | Requires A1 concurrency tests |
| Clock manipulation | Mitigate/detect | server times/business date; device time evidence only | Offline capture timing still risk-scored |
| GPS spoofing | Detect/mitigate | accuracy/risk metadata, policy, Integrity signal, audit | Cannot guarantee genuine location |
| QR replay | Prevent/mitigate | signature, Site/action bind, short expiry, event idempotency | Offline expiry impacts UX |
| Rooted/tampered app | Detect/mitigate | Integrity, TLS, server rules, no embedded secret | Never fully trusted |
| Unauthorized Supervisor | Prevent | exact assigned step/revision/permission/scope | Routing misconfiguration requires audit |
| Insecure storage/backup | Prevent | app-private no-backup, Keystore, minimization, retention | Device compromise remains |
| MITM | Prevent | TLS + platform trust; optional pinning only with safe rotation | CA/device compromise accepted/monitored |
| Screenshot/lock-screen leak | Mitigate | minimal notification, selective secure screen | User-controlled external camera remains |
| Agent boundary drift | Prevent/detect | path/task contracts, OpenAPI diff gate, independent review | Governance discipline required |

Certificate pinning is **DEFERRED**: adopt only with multi-pin rotation and emergency
recovery; an unsafe pin can cause a fleet-wide outage.

## 43. Error Contract

All Mobile API errors use one envelope and appropriate HTTP status:

```json
{
  "ok": false,
  "code": "ATTENDANCE_OUTSIDE_SITE",
  "message": "Anda berada di luar area presensi.",
  "retryable": false,
  "correlation_id": "opaque-id",
  "field_errors": []
}
```

`code` and retry semantics are stable contract fields; localized `message` is safe for
display but not branching. Never expose stack traces, SQL, or PII. `401` triggers one
serialized refresh; `403` is authorization, `409` is stale/conflict/idempotency, `422`
is validation, `429/5xx` may be retryable only as explicitly flagged.

## 44. Receipt Contract

Sensitive mutations return a stored/replayable receipt:

```json
{
  "ok": true,
  "data": {
    "client_event_id": "uuid",
    "event_id": "opaque-domain-id",
    "server_reference": "ATT-...",
    "status": "accepted",
    "server_received_at": "2026-08-31T08:00:01Z",
    "server_processed_at": "2026-08-31T08:00:01Z",
    "business_date": "2026-08-31",
    "timezone": "Asia/Jakarta",
    "replayed": false
  },
  "correlation_id": "opaque-id"
}
```

HTTP 2xx without a valid receipt is an ambiguous outcome and must reconcile, not mark
the outbox synced.

## 45. Version Compatibility

Every request sends app semantic version, build number, platform/OS, and Mobile API
version in stable headers. Bootstrap returns:

- `SUPPORTED`: normal;
- `UPDATE_RECOMMENDED`: compatible soft prompt;
- `UPDATE_REQUIRED`: hard gate only for security, unsupported contract, or material
  operational safety;
- `MAINTENANCE`: retry guidance without destroying local pending data.

Minimum version changes need staged telemetry and rollback. Nonbreaking backend changes
must not force an app update.

## 46. Feature Flags

Server capabilities may include Attendance methods, Leave, regularization, Timesheet,
Overtime, Supervisor approvals, notifications, and payslip publication by tenant/scope.
Return typed capability objects with reason/version, not a flat ungoverned boolean bag.
Flags control rollout/presentation only; route guards and domain validation still run.

## 47. Google Play Readiness

Release track requirements: target API revalidation, AAB, Play App Signing, package and
developer ownership, verified developer identity, privacy policy, Data Safety form,
account deletion/revocation flow, permission declarations/disclosures, Camera and
foreground Location purpose, Android notification permission, Integrity configuration,
content rating, store listing/assets, internal/closed testing, staged rollout, crash/
ANR monitoring, and rollback/version policy. Do not request background Location for V1.
All Google Play policies must be checked against official sources at implementation and
release; this document is not permanent policy evidence.

## 48. Manual Testing Strategy

Android functional acceptance is manual by project decision. It does not waive backend
automated tests, build/lint verification, domain/API tests, security tests, or outbox
unit/integration tests. Every Android handoff must at minimum produce `BUILD SUCCESSFUL`
from `clean assembleDebug`, a lint report, installable artifact/checksum, tested commit,
API version, and a completed manual checklist.

Critical manual scenarios: fresh/upgrade/reinstall; valid/invalid/revoked/expired login;
Attendance GPS/poor accuracy/denied camera/selfie/QR/duplicate; online/offline/drop
during response/retry; background/swipe/process kill/reboot; accepted-response-lost;
Supervisor exact scope/approval/stale/unauthorized; logout/token expiry/biometric/
reinstall; font scaling/dark-light/TalkBack/large touch targets.

## 49. Real Device Matrix

Minimum categories, using physical devices rather than flagship-only testing:

| Category | Candidate baseline | Focus |
|---|---|---|
| Oldest supported | Android 8/9, 2–3 GB RAM, low-end camera/GPS | minSdk, process pressure, upload, battery saver |
| Common mid-range | Android 12–14, 4–6 GB RAM | Primary operational acceptance |
| Current | Android 16/API 36 device | target behavior, permissions, edge-to-edge |
| OEM stress | At least one aggressive battery-management OEM | WorkManager/reboot/retry |

Final devices come from anonymized workforce fleet evidence. Test weak 4G, airplane
mode, Wi-Fi handover, low storage, denied/revoked permissions, inaccurate GPS, low
light, rotation, large fonts, and Indonesian locale.

## 50. Mobile Change Impact Classification

| Class | Meaning | Required action |
|---|---|---|
| M0 | No mobile impact | Normal HRIS tests; no mobile review |
| M1 | Internal change, Mobile contract unchanged | Contract regression; Android unaffected |
| M2 | Additive optional Mobile API change | OpenAPI diff, server tests, client tolerance test |
| M3 | Behavioral change within compatible shape | Compatibility review, fixtures, release note, cross-version tests |
| M4 | Breaking Mobile contract | New API version/migration window and owner approval |
| M5 | New device/offline capability | Product/security/privacy/device matrix and Android release |

Examples:

| HRIS change | Impact | Contract impact | Action |
|---|---|---|---|
| Admin template/CSS redesign | M0 | None | Web verification only |
| Optimize Roster query, same DTO/semantics | M1 | None | Server + contract regression |
| Add optional publication label | M2 | Additive | OpenAPI and old-client tolerance |
| Change Work Mode selfie requirement | M3 | Behavioral | Bootstrap capability/revision and cross-version test |
| Rename `business_date` | M4 | Breaking | `/api/v2/mobile` or retain V1 field |
| Add patrol background tracking | M5 | Device/privacy | Separate capability roadmap and permission review |

## 51. Risks

| Risk | Likelihood | Impact | Mitigation | Owner / phase |
|---|---|---|---|---|
| Flask session coupling reused for mobile | High | High | Token/device session decision and tests | Platform A0–A1 |
| Browser endpoints reused directly | High | High | Dedicated adapter/OpenAPI | Backend A0–A1 |
| Contract drift | Medium | High | OpenAPI diff + M0–M5 review | Platform all phases |
| Duplicate Attendance on lost response | Medium | Critical | UUID/digest uniqueness + receipt replay | Attendance A1/A4/A5 |
| Offline stale Roster conflict | High | High | Server authority + explicit conflict UI | Scheduling/Attendance A4–A5 |
| Clock/GPS/QR manipulation | Medium | High | Server time, risk signals, signed token, audit | Security A5/A10 |
| Sensitive local/image leakage | Medium | Critical | no-backup private storage, minimization, cleanup | Android A4/A10 |
| Role/scope leakage | Medium | Critical | deny-by-default scoped projections and negative tests | Platform/Supervisor A1/A8 |
| Excessive V1 scope | High | High | MUST/SHOULD/LATER gates | Product A0 |
| Low-end performance/upload bandwidth | High | Medium | device matrix, compression, budgets | Android A5/A11 |
| Background execution assumptions | Medium | High | Room + WorkManager, kill/reboot tests | Android A4 |
| Approval Routing rollout not ready | Medium | High | capabilities default-off; tenant gate | Approval A8 |
| Payslip publication contract absent | High | Medium | defer A9 until server owner ready | Payroll A9 |
| Google Play policy changes | Medium | High | official recheck at A2/A12/release | Release A12–A14 |
| Agent cross-boundary edits | Medium | High | task/path contracts + independent review | Engineering all phases |
| Documentation/schema compatibility drift | Medium | High | runtime evidence and canonical doc update | Architecture all phases |

## 52. Open Questions / Decisions Deferred

Phase A0 resolved the technical questions that must be stable before A1. The remaining
items are explicitly assigned gates, not implicit architecture ambiguity:

| Deferred decision | Status | Required by | Decision owner |
|---|---|---|---|
| Final package/application ID | DECIDED: `id.my.feira.app.hris.mobile` | A2 | Individual legal publisher attestation, 2026-08-31 |
| Play Console account type, signing owner, support contact | DECIDED for A2: personal legal-publisher account; external setup remains A12 | Individual legal publisher + release owner |
| Named privacy/data controller and published privacy-policy URL | HOLD | A12 | Legal/privacy owner |
| Anonymized workforce device/OS distribution | HOLD; `minSdk 26` remains frozen baseline until contrary evidence | A2 exit | Operations + Mobile owner |
| Pilot tenant, Employees, Supervisors, sites, and consent | HOLD | A13 | Product/HR/Operations |
| Exact tenant Attendance offline acceptance window | Server policy/capability; no global value frozen | A5 | Attendance policy owner |
| QR token V2 versus canonicalization of current token | HOLD; QR excluded from V1.0 | A6 | Attendance + Security |
| Leave balance presentation and supported attachment vocabulary | HOLD; request/status only in first ESS slice | A7 | Leave + Product |
| Employee Timesheet/Overtime mutation | HOLD; not V1.0 | V1.x | Time Review + Product |
| Payslip publication/document owner | NOT FOUND; payslip excluded | A9 | Payroll + Security |
| Play Integrity enforcement thresholds | Monitor-only until pilot evidence | A10/A13 | Security + Product |

The token format, TTLs, session limits, OpenAPI ownership, local retention, logout with
pending events, V1 scope, and compatibility policy are frozen in Appendix A below.

### A2 standard decision policy — adopted 2026-08-31

The following decisions are adopted as the minimum production-standard path. They close
architecture ambiguity; they do **not** invent a legal identity, create a Play account,
or authorize repository creation/distribution.

| Concern | Decision | Exit evidence / remaining authority |
|---|---|---|
| Distribution | The legal publisher is an individual, so use a **Personal** Play Console account held by that legal publisher, initially through internal/closed testing only. Do not claim an Organization account without a registered organization/D-U-N-S record, and do not publish a public production listing in A2 | Publisher legal identity and support contact are supplied out-of-repository; external account setup remains A12/A13 |
| Package/application ID | The immutable final ID is **`id.my.feira.app.hris.mobile`**, derived only from the publisher-attested domain `app.feira.my.id`; `namespace` and `applicationId` stay identical. Do not substitute a GitHub handle, `com.example`, or another domain | Apply exactly this value when A2 repository creation is explicitly authorized; never change it after Play publication |
| Signing and access | Enable Play App Signing when the personal publisher account is ready; use least-privilege named Play Console roles, two controlled recovery administrators, MFA/recovery controlled by the legal publisher, and an app-specific support contact. Do not commit the personal Gmail address to Git | Named release owner, recovery admins, support contact, and external account setup at A12 |
| Support envelope | Ship `minSdk 26`, `targetSdk 36`, phone portrait only, Bahasa Indonesia primary, and no tablet/ChromeOS/support claim in V1. A2 validates the toolchain; device compatibility is proven before pilot, not assumed by Gradle | Anonymized device/OS survey plus physical matrix: one API 26, one Android 11–13, and one API 16/API 36 device, including a representative low-memory field phone |
| Sensitive-data release gate | No closed/open/production Play track until a named data controller, privacy-policy URL, Data Safety declaration, account deletion/revocation behavior, and Camera/foreground-location disclosures are reviewed | Legal/privacy owner at A12; this is not waived by internal testing unless the chosen distribution path is explicitly exempt under current policy |

This policy follows Android's requirement that an application ID identifies the app in
Google Play and must not change after publication, and Google Play's current
organization-account, target API, Data Safety, and user-data requirements. See
[Android application ID guidance](https://developer.android.com/build/configure-app-module),
[Play organization account requirements](https://support.google.com/googleplay/android-developer/answer/13628312?hl=en),
[target API requirement](https://developer.android.com/google/play/requirements/target-sdk),
and [Data Safety guidance](https://support.google.com/googleplay/android-developer/answer/10787469?hl=en).

**Result:** legal publisher type and package identity are decided, and the explicitly
authorized separate repository is created. Device-fleet evidence is a release/pilot gate,
not a reason to choose an unsafe application ID or publisher. The publisher's personal
email and full legal identity are operational account data and intentionally remain
outside this Git repository.

Candidate design targets: warm usable cached UI under 1 second on mid-range devices;
cold cached UI under 2 seconds; local Attendance commit under 300 ms excluding capture;
visible touch response under 100 ms; median API response under 1 second on healthy 4G;
selfie upload target under 1 MiB; all operations remain comprehensible offline. Measure
and revise rather than weakening correctness to hit arbitrary numbers.

## 53. Non-Goals

- No Android implementation or repository in this phase.
- No WebView/PWA/TWA wrapper.
- No backend rewrite, microservice split, Kafka, GraphQL, or direct DB access.
- No second business-rule engine or schedule/Attendance/Payroll authority.
- No Payroll/tax/BPJS calculation on device.
- No background Location for basic Attendance.
- No face recognition/liveness, patrol tracking, or iOS implementation in V1.
- No Supervisor global Admin dashboard.
- No claim that local/browser tests prove physical-device or production behavior.

The Mobile API remains platform-neutral enough for a future trusted iOS client; Android-
specific data belongs in bounded client/device metadata.

## 54. Definition of Architecture Ready

Architecture is ready for implementation only when:

- canonical User→Employee→Employment→Assignment→Roster→Attendance boundaries are
  signed off with no legacy dependency;
- Mobile API OpenAPI V1, error/receipt/idempotency/version contracts are frozen;
- auth/token/device session threat model and revocation flow are approved;
- outbox states, Room retention, evidence lifecycle, reconciliation, logout/reinstall,
  and reboot behavior are testable specifications;
- Employee and Supervisor V1 scope and tenant capability rollout are approved;
- physical device fleet data confirms `minSdk` and the manual matrix;
- backend A1 regression plan uses disposable resources and preserves ADR-005;
- future Android repository/CLI/JDK/SDK/Gradle rules and `AGENTS.md` contract are ready;
- privacy, Play ownership, account deletion, and sensitive-data policy have named
  owners;
- every deferred blocker required for A1/A2 has a recorded decision.

Until then, implementation readiness is **READY FOR PHASE A0/A1, NOT READY FOR
ATTENDANCE APP IMPLEMENTATION**.

## Appendix A — Phase A0 Technical Contract Freeze

### A.1 Freeze status

```text
A0 technical architecture and contract: FROZEN FOR A1
A0 business/legal/release sign-off: HOLD on the named decisions in Section 52
Backend implementation authorization: NOT IMPLIED
Android repository authorization: NOT IMPLIED
Production/pilot authorization: NOT IMPLIED
```

The freeze establishes stable engineering inputs. It does not claim that Product,
Legal, HR, Operations, Payroll, or a Play Console owner has approved rollout. Changes
to a frozen item require an M3–M5 Mobile Compatibility Review and an update here before
implementation diverges.

### A.2 Decision register

| ID | Frozen decision | Rationale and consequence |
|---|---|---|
| A0-001 | One role-aware native app | Shared secure/sync foundation; capabilities remain server-scoped |
| A0-002 | Separate future `hris-android` repository | Independent build/release/context and no Gradle blast radius in HRIS |
| A0-003 | Mobile API prefix `/api/v1/mobile` | No HTML/Jinja/browser-session dependency |
| A0-004 | Backend remains a modular Flask deployable initially | No mobile-driven rewrite or microservice split |
| A0-005 | Canonical machine contract path will be `contracts/mobile/openapi-v1.yaml` in HRIS | Backend owns contract; Android pins a reviewed checksum/snapshot |
| A0-006 | Contract-first, additive-by-default versioning | Breaking semantics require `/api/v2/mobile` and migration window |
| A0-007 | Direct first-party credential exchange issues opaque mobile tokens | Incremental fit with current auth; this is not browser cookie reuse or OAuth password grant |
| A0-008 | Opaque random access and refresh tokens; only hashes stored server-side | Immediate revocation and no self-contained stale authorization claims |
| A0-009 | Access TTL 15 minutes; refresh idle TTL 30 days; absolute family TTL 90 days | Short bearer exposure with bounded field usability; configurable only toward stricter policy without M3 review |
| A0-010 | Refresh token rotates on every use; family reuse revokes the full family | Public-client replay detection aligned with OAuth Security BCP principles |
| A0-011 | Maximum three active mobile device sessions per User by default | Bounded compromise/support surface; oldest-session eviction requires explicit user confirmation or admin action |
| A0-012 | Token authorization resolves current User/tenant/permissions on every request | Disabled/revoked/scope changes fail closed without waiting for token expiry |
| A0-013 | Stable UUIDv4 `client_event_id` plus request digest is mandatory for sensitive mutations | Exactly-once effect with replayable receipt |
| A0-014 | Attendance mutations are durable/offline; Supervisor decisions are online-only in V1 | Stale approval revisions are unsafe to queue blindly |
| A0-015 | Server returns offline acceptance/evidence limits as typed policy capabilities | Android never hardcodes a business acceptance window or geofence radius |
| A0-016 | GPS/selfie V1.0; QR is V1.x/A6 | Reduce launch risk while preserving current policy-driven capture |
| A0-017 | FCM is an optional refresh accelerator, not A1/A3 startup dependency | App remains correct with pull refresh and without Google push delivery |
| A0-018 | App-private no-backup storage + Keystore-wrapped encryption for tokens and temporary evidence | Minimize leakage without copying the HRIS database or adopting SQLCipher by default |
| A0-019 | Room stores no token, password, raw selfie, payslip document, or unrestricted PII | Room is cache/outbox metadata, not a sensitive HRIS replica |
| A0-020 | Verified receipt retained locally 90 days; schedule 45 days; notifications 30 days/200 items | Bounded operational value; server remains history authority |
| A0-021 | Synced evidence cleanup eligibility starts after atomic receipt persistence; normal grace maximum 24 hours | Preserve crash recovery while minimizing biometric/location evidence |
| A0-022 | Rejected evidence retention maximum seven days; expired/abandoned evidence is deleted after terminal audit metadata persists | Bounded support window; no indefinite image retention |
| A0-023 | Logout never uploads pending work under another account and does not silently delete it | Account-bound pending state requires sync/cancel/support resolution |
| A0-024 | `minSdk 26`, `targetSdk 36` baseline | Field-device reach plus current Play target; reverify at A2/A12 |
| A0-025 | Bahasa Indonesia primary; localization-ready resources; manual functional acceptance on physical devices | Matches workforce users and project testing decision |
| A0-026 | No background Location or foreground service for Attendance V1 | User-initiated foreground capture is sufficient and privacy-safe |
| A0-027 | Payroll/payslip calculation and unpublished data remain absent from mobile | Preserve ADR-005 and sensitive-data boundary |
| A0-028 | Deep links are navigation hints only; authenticated refresh and server authorization are mandatory | Prevent link parameters from becoming authority |

Token rotation follows the replay protection model in
[RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html). Keystore usage follows the
[Android Keystore guidance](https://developer.android.com/privacy-and-security/keystore),
and future links must use verified Android App Links with allowlisted parameters per
[Android deep-link security guidance](https://developer.android.com/privacy-and-security/risks/unsafe-use-of-deeplinks).

### A.3 Frozen V1 release envelope

V1 describes the supported product envelope, delivered incrementally behind server
capabilities:

| Capability | V1.0 Employee pilot | V1 Employee GA | V1 Supervisor GA | Explicitly later |
|---|---:|---:|---:|---:|
| Auth/bootstrap/profile/logout | Yes | Yes | Yes | — |
| Today Assignment/Roster/Work Mode | Yes | Yes | Scoped read | — |
| GPS/policy-selfie check-in/out | Yes | Yes | Team summary only | — |
| Durable outbox/receipt/history | Yes | Yes | Decision receipt | — |
| Schedule | Read today | Period view | Scoped read when contract exists | — |
| Leave request/status | Capability-off | Yes | Assigned approval only | — |
| Attendance regularization | Capability-off | Yes | Later approval type | V1.x supervisor adapter |
| Notification inbox | Pull-capable metadata | Yes if A7 server feed exists | Yes if scoped feed exists | FCM acceleration |
| Supervisor assigned Leave/Duty Coverage approval | No | No | Yes | Other approval types |
| QR Attendance | No | No | No | A6/V1.x |
| Timesheet/Overtime | No | Read-only only if separately accepted | No | V1.x mutation |
| Payslip/document | No | No | No | A9 after publication owner |
| Patrol/background Location/liveness | No | No | No | Separate M5 capability |

One application can ship Employee V1.0 before enabling Supervisor capabilities; this
does not create separate APKs. Capability-off screens are omitted, not shown as empty
promises.

### A.4 Frozen endpoint and operation contract

The table defines the V1 proposal that A1 must encode in OpenAPI. Endpoint names may
receive a non-semantic naming correction during OpenAPI review; method, ownership,
authorization, idempotency, and offline semantics are frozen.

| Method and path | Owner/source | Auth and scope | Idempotency/offline |
|---|---|---|---|
| `POST /auth/login` | Platform/Auth | Credentials + registered app metadata; returns User/Employee-bound session | Online; login attempt ID prevents accidental duplicate device registration |
| `POST /auth/refresh` | Platform/Auth | Rotating refresh family/device session | Same refresh replay revokes family; serialized client call |
| `POST /auth/logout` | Platform/Auth | Current device session | Idempotent; revokes server session even if local cleanup retries |
| `GET /auth/sessions` | Platform/Auth | Current User only | Read-only device-session inventory |
| `DELETE /auth/sessions/{session_id}` | Platform/Auth | Current User, same-user scoped | Idempotent revoke; cannot revoke foreign User |
| `GET /bootstrap` | Platform + domain projections | Current User/tenant/Employee relation | Cached; ETag/revision; no mutation |
| `GET /me` | Employee projection | Self only | Cached read |
| `GET /schedule/today` | Assignment/Roster/Work Plan | Self, canonical Employee | Cached; server revision |
| `GET /schedule?from=&to=` | Roster projection | Self, bounded period | Cached; maximum range contract |
| `GET /attendance/readiness?action=&method=` | Attendance | Self/current dated context | Network preferred; cached result is advisory only |
| `POST /attendance/events` | Attendance canonical writer | Self; server revalidates all context | Required idempotency; durable offline queue |
| `GET /attendance/events/by-client-event/{client_event_id}` | Attendance receipt projection | Self/exact event scope | Reconciliation read |
| `GET /attendance/history?cursor=` | Attendance projection | Self, bounded cursor | Cached recent window |
| `POST /leave/requests` | Leave | Self/current Assignment/policy | Idempotent; V1 submission online-first until A7 proves queued attachment recovery |
| `GET /leave/requests?cursor=` | Leave | Self | Cached status/history |
| `POST /regularizations` | Attendance correction | Self | Idempotent; local draft, online submit in first A7 slice |
| `GET /regularizations?cursor=` | Attendance correction | Self | Cached status/history |
| `GET /notifications?cursor=` | New sanitized notification projection | Self/current role | Pull source; FCM only signals refresh |
| `POST /notifications/{id}/ack` | Notification owner | Exact recipient | Idempotent retry |
| `GET /supervisor/approvals` | Approval Routing inbox | Supervisor/exact assigned step | Cached read; no offline action |
| `GET /supervisor/approvals/{task_key}` | Approval Routing inbox | Exact assigned step or not-found | Cached read with revision |
| `POST /supervisor/approvals/{task_key}/decision` | Owning routing adapter | Exact assigned step + permission + revisions | Idempotent, online-only, stale is conflict |
| `GET /supervisor/approvals/history` | Approval Routing | Current Supervisor decisions only | Cached bounded history |
| `GET /employee/team-approvals` | Linked Leave/Duty Coverage projection | Employee dengan mandat DANRU aktif | Cache read-only; keputusan tetap online |
| `GET /employee/team-approvals/{link_key}` | Linked Leave/Duty Coverage projection | Exact DANRU assignee | Cached detail dengan revision |
| `GET /employee/team-approvals/{link_key}/candidates` | Duty Coverage candidate owner | Exact DANRU assignee | Online read; server menghitung eligibility/freshness |
| `POST /employee/team-approvals/{link_key}/decision` | Approval Routing + owner Leave/Duty Coverage | Exact DANRU assignee + revisions | Idempotent online-only; route final menerapkan roster atomik |

All paths above are relative to `/api/v1/mobile`.

### A.5 Request metadata and envelopes

Every authenticated request carries:

```text
Authorization: Bearer <opaque-access-token>
X-Mobile-API-Version: 1
X-Mobile-App-Version: <semantic-version>
X-Mobile-Build: <positive-integer>
X-Mobile-Platform: android
X-Mobile-Device-Session-ID: <opaque-id>
X-Correlation-ID: <optional client-generated UUID>
Idempotency-Key: <client_event_id>   # mutation only
```

The server replaces invalid correlation values and always returns a safe
`X-Correlation-ID`. Tokens, full device identifiers, and raw evidence never appear in
logs. Device model/OS/app metadata is normalized and bounded; advertising ID, IMEI,
phone number, MAC address, and hardware serial are prohibited.

Success is always:

```json
{
  "ok": true,
  "data": {},
  "meta": {
    "api_version": "1",
    "server_time": "2026-08-31T00:00:00Z"
  },
  "correlation_id": "opaque-id"
}
```

Error and mutation receipt shapes remain those in Sections 43 and 44. Pagination uses
opaque cursors, never caller-controlled SQL offsets for growing mobile feeds. Dates are
`YYYY-MM-DD`; instants are RFC 3339 UTC; timezone is an IANA name. Monetary values, if
ever exposed, use decimal strings plus ISO currency and never binary floating point.

### A.6 Bootstrap V1 DTO boundary

Bootstrap is deliberately shallow:

```text
compatibility
  api_version, status, minimum_version, recommended_version, message
identity
  user_id, employee_id, employee_number, display_name, roles
authorization
  capability keys with enabled/reason/version; no raw global permission dump
employment
  active flag and bounded contract status only
assignment
  opaque assignment reference, Client/Site display projection, effective dates
today
  business_date, timezone, roster/shift/work-mode/readiness revision summary
sync
  server_time, delta cursor, maximum clock-skew warning
policy_capabilities
  attendance methods, evidence constraints, offline acceptance constraints
```

It excludes addresses, family contacts, identity documents, salary, Leave reasons,
full histories, raw permission tables, raw policy JSON, database IDs not needed by a
client action, and evidence URLs. A capability object is advisory UI configuration;
each endpoint repeats server authorization.

### A.7 Authentication lifecycle freeze

1. Login validates current User, onboarding state, Employee relation, account state,
   and rate limit; successful login creates one device session and a refresh family.
2. Access token is opaque, audience `hris-mobile-api`, and valid for 15 minutes.
3. Refresh rotates both access and refresh values atomically. Only hashes, family,
   generation, expiry, User, tenant, device session, and audit metadata persist.
4. Presenting an invalidated ancestor token marks reuse, revokes the family, and
   requires full login. Concurrent legitimate refresh is serialized in Android and
   resolved server-side without accepting two descendants.
5. Password change/reset, disabled User, invalid Employee relation, tenant mismatch,
   admin device revocation, or logout revokes applicable sessions/families.
6. Every API request resolves the current active User and tenant/role/resource scope;
   access-token existence never bypasses domain guards.
7. No client secret is embedded in Android. A future external identity provider uses
   Authorization Code + PKCE and requires a separate compatible auth decision.

### A.8 Offline and evidence policy freeze

- Android may capture Attendance offline only when its last bootstrap capability says
  the method is offline-capable and includes a server-owned maximum age. Missing or
  expired policy disables offline capture with a human explanation.
- Local capture records both monotonic elapsed time (for local ordering) and wall-clock
  evidence. Neither determines server business date.
- Selfie bytes are encrypted in app-private no-backup storage with a per-install
  Keystore-wrapped key. The Room row stores a random private path token, content hash,
  size/type, capture metadata, and state—not image bytes.
- A receipt and outbox state move to `SYNCED` in one Room transaction. Cleanup work may
  then delete evidence, normally within 24 hours. Failure to clean is observable and
  retried without resubmitting the domain mutation.
- A terminal reject retains encrypted evidence for at most seven days when support
  policy permits; otherwise it deletes immediately after terminal metadata persists.
- App uninstall/clear-data destroys unsynced local work. The UI and support policy must
  disclose this; Android backup is not used to move credentials/outbox/evidence.
- Logout with pending events offers: return and sync, or explicitly abandon local
  events after typed confirmation. Abandonment retains a non-sensitive local audit
  marker until cleanup and never deletes/changes a server-accepted event.
- Supervisor approval, token refresh, password operations, and remote session revoke
  are not general offline mutations. Attendance is the only V1.0 durable offline
  business mutation.

### A.9 Compatibility and OpenAPI governance freeze

The HRIS repository owns `contracts/mobile/openapi-v1.yaml`. A1 creates it in the same
change as the first Mobile API, validates it in local tests, and records a canonical
SHA-256. The Android repository stores the expected API version and a reviewed contract
snapshot/checksum; generated code is optional and cannot replace contract review.

CI/local review classifies diffs:

- additive optional schema/property or endpoint: M2;
- changed behavior, validation, capability default, or stricter evidence: M3;
- removed/renamed/required/type/meaning/auth scope change: M4;
- new device permission/offline flow: M5.

Unknown response fields must be ignored. Unknown enum values map to `UNKNOWN` and a safe
fallback; they must not crash or authorize actions. The server supports the current and
immediately previous production Android versions for at least 90 days after a successor
becomes GA unless an approved critical security exception forces an update. A hard
update must never delete or strand pending outbox data; reconciliation/status remains
available through the migration window.

### A.10 A1 acceptance fixtures frozen by A0

A1 tests must cover at minimum:

- User with canonical Employee provisioning relation, User without Employee, disabled
  User, inactive Employee, cross-tenant relation, and legacy bridge without canonical
  provisioning;
- access expiry, valid rotation, concurrent refresh, ancestor reuse, absolute/idle
  expiry, logout retry, password-reset revocation, three-session limit, self/foreign
  session revoke;
- bootstrap current/future/expired Assignment, missing Roster, off-day, overnight,
  publication missing/drift, Work Mode/selfie/GPS capability, no permission leakage;
- same idempotency key + same digest replay; same key + different digest conflict;
  concurrent first submit; server commit + lost response; status query by foreign User;
- stable success/error/receipt envelope, correlation redaction, unknown-field tolerance,
  cursor bounds, app supported/recommended/required states;
- web cookie/CSRF login and all relevant Employee/Supervisor regression remain green.

### A.11 A0 exit assessment

| Gate | Result | Evidence/next owner |
|---|---|---|
| Canonical domain and legacy exclusions | PASS | ADR-001–005, module docs, runtime/tests audited |
| V1 Employee/Supervisor scope | PASS — technically frozen | A0-016 and A.3 |
| API/resource/envelope/version boundary | PASS — technically frozen | A0-003/005/006 and A.4–A.6/A.9 |
| Auth/device-session lifecycle | PASS — technically frozen | A0-007–012 and A.7 |
| Offline/outbox/evidence/reconciliation | PASS — technically frozen | A0-013–023 and A.8 |
| CLI/repository/SDK baseline | PASS — technically frozen | A0-002/024/025; final package ID is `id.my.feira.app.hris.mobile` |
| Security/privacy baseline | PASS for A1 design | Sections 41–42 and A0-018/026/028 |
| Business/legal/Play/pilot owners | HOLD | Named decisions in Section 52 |
| Authorization to implement A1/A2 | NOT GRANTED BY THIS DOCUMENT | Requires explicit task approval |

Phase A0 is therefore **TECHNICALLY COMPLETE / EXTERNAL SIGN-OFF HOLD**. A1 backend
foundation can be scoped from this contract after explicit implementation approval.
A2 cannot exit until physical-device installation evidence is supplied; clean-shell
JDK/SDK build/lint evidence and the package/publisher decision are already recorded.

## Appendix B — Phase A1 Local Completion Record

### B.1 Implemented boundary

Phase A1 is complete locally within its backend-only scope:

- backend-owned OpenAPI V1 contract at `contracts/mobile/openapi-v1.yaml`, SHA-256
  `a5ed569efb486d8597e286266656575881fe5ead0845f2f2045b7527107693ce`;
- default-off `/api/v1/mobile` login, refresh, logout, session inventory/revocation,
  `me`, bootstrap, compatibility, and generic operation-status endpoints;
- additive device-session, hashed access/refresh-token family, and idempotency receipt
  persistence;
- current User/tenant/Employee/security-state revalidation, rotating refresh and logout
  bound to their device session, family reuse revocation, explicit three-session
  replacement, opaque external references, bounded metadata, mandatory version/platform
  headers, safe correlation IDs, and `no-store` responses;
- shallow capability/bootstrap projection that delegates Assignment/Roster/Attendance
  readiness to their canonical owners and leaves offline Attendance disabled unless a
  server-owned positive maximum-age policy is configured.

No Attendance, Leave, Approval, Notification, Timesheet, Overtime, Payroll, or other
domain mutation was added. Browser cookie/CSRF auth remains separate and unchanged.
No raw token, installation ID, password, or unrestricted permission set is persisted
or returned through bootstrap.

### B.2 Verification and exit decision

Disposable local verification proves migration repeatability/FK integrity; OpenAPI to
runtime path parity; stable envelopes/correlation; supported/recommended/required app
states; canonical and legacy Employee identity behavior; missing/inactive/cross-tenant
identity denial; access/idle/absolute expiry; atomic refresh rotation and concurrent
ancestor reuse revocation; logout retry; password-change and disabled-account
revocation; three-session confirmation; foreign-session/receipt isolation; concurrent
idempotency replay/conflict; current/future/expired Assignment projection; missing
Roster safety; and web auth plus relevant Employee/Assignment/Attendance/Supervisor
regression. The focused independent local security review additionally proved that an
untrusted forwarding header cannot evade login throttling, mismatched device-session
refresh/logout fails closed, unpresented sessions are revoked after password/security
state changes, idempotency completion is scoped and size-bounded, and malformed or
missing Mobile contract metadata is rejected.

The final disposable command results were 12 PASS / 0 FAIL / 0 SKIP for the A1 suite,
34 collected dependency regression cases with all assertions passing after one isolated
rerun, and 1 PASS / 0 FAIL / 0 SKIP for documentation validation. The combined
dependency run had one setup-only SQLite `database is locked` error while changing WAL
mode; it did not execute an assertion and the exact Phase L browser test reran in
isolation at 2 PASS. No production or non-disposable database was touched.

```text
A1 implementation: COMPLETE LOCALLY
Feature state: DEFAULT-OFF (MOBILE_API_ENABLED=0 unless explicitly enabled)
OpenAPI/runtime contract: PASS
Android repository/source: CREATED — `itariefda-tech/hris-android` commit `85b33f7`
Deployment/external enablement: NOT AUTHORIZED / NOT PERFORMED
Independent local security review: PASS — remediation applied and reverified
External security/release review: REQUIRED BEFORE ANY EXTERNAL ENABLEMENT
```

A2 is IN PROGRESS: its private repository foundation has local JDK 17/SDK 36
`clean assembleDebug lintDebug` evidence, a checksummed debug APK, and a successful
install/cold-launch smoke on a Xiaomi Android 13/API 33 device. The API 26/current
device matrix and Windows PowerShell clean clone remain required before exit. A3–A5
remain blocked on an Android consumer and their own gated scope; the
presence of A1 primitives does not authorize domain mutation or rollout.

The repository's supplementary GitHub Actions workflow was manually invoked once on
2026-08-31 but ended in `startup_failure` before any job/log was created. It is not
treated as build evidence and no GitHub account/runner setting was changed; clean-shell
local verification remains the authoritative A2 exit evidence.

## Current accelerated client slice (2026-09-15)

Mobile adapters now include bounded Employee schedule, Leave request/history,
regularization request/history and sanitized notification feed/ack. Domain creation
receipts commit with the canonical Leave/correction writer; Android does not own
approval or calculation. Attendance transport uses encrypted account-bound outbox
payloads, stable IDs and receipt recovery. Offline acceptance is bounded by the server
age setting and current business date; recorded time remains server-authoritative.
Implementation is not full phase acceptance. See the active Android roadmap's
accelerated checkpoint for the exact verification and device boundaries.

The current dashboard Leave/correction forms use account-scoped encrypted pending
bodies and stable UUIDs for retry/recreation recovery. Inputs remain fixed while a
submission outcome is uncertain. History labels use Leave `request_kind` and the
additive correction fields `regularization_type`, `action`, `time`; legacy
`correction_type` is retained for compatibility. Draft/cancelled/unknown states are
not presented as pending. File reading stops at the 2 MB evidence limit, and partial
history failures remain visible. These client protections do not change backend
capability, tenant, approval, or Attendance calculation authority.

### Production release evidence controls

The Android repository owns `scripts/a14_release_gate.py` and the operational
`docs/release/A14_RELEASE_RUNBOOK.md`. The offline evaluator binds owner-supplied
release evidence to exact artifact/OpenAPI hashes, validates staged observation
counts against an explicitly approved policy, and requires UAT, recovery, support,
and post-release evidence. It preserves output snapshots through exclusive creation;
the release owner retains them in immutable storage. This is an evidence validator,
not a deployment engine or independent authentication of owner sign-offs.
Release APK and AAB entry tasks both require protected signing and a valid HTTPS
endpoint. No backend flags, minimum-version policy, domain writers, schema, or
production state are changed by these controls. UAT and production execution remain
separate from local implementation completion.

### Native login presentation

Android login uses an auth-specific Compose theme following the user's 2026-09-16
image reference: pastel geometric facets, the GroupMitraIndonesia logo and company
heading, a bright cream-gold translucent rounded card, a combined gradient
`HRIS EMPLOYEE LOGIN` heading (30.8 sp maximum, reduced from 44 sp), and green/blue
primary gradient. Decorative shapes are drawn natively; the reference is not embedded
as a screenshot. Inside the card, a cached decorative underlay adds a faint square
grid, outlined squares and constellation polygons in palette-aligned gray and green,
with 0.54/1.08/1.8 dp line weights. The cream panel uses a 15% white tint for brightness.
The decoration stays
behind the controls, within the rounded card and outside the input/accessibility tree.
Native layout adapts to keyboard, viewport and font size.
The description reads `Akses layanan kepegawaian anda`; heading and description fit
one row by reducing text size only when the available width requires it.
The Employee workspace theme remains separate. Password input is held only in
composition memory, with a visibility toggle and no saved-instance persistence.
Business account registration is omitted from Android. Existing email authentication
keeps its Mobile API adapter; phone login, Employee registration and password recovery
are optional UI callbacks, disabled until separately integrated. Web registration,
auth endpoints, and security rules are unchanged. The separately authorized 2026-09-16
follow-up built the debug APK and installed/launched it on the connected Redmi.
Automated tests and lint were not run for this UI change at the user's request;
manual visual acceptance remains pending. Build/launch evidence is in roadmap Sections 34–35.

### Native Attendance presentation

The Employee Attendance screen follows the supplied company dashboard reference:
company header, navy-to-teal duty banner, quick actions, schedule/readiness/radius
tiles, capture panel, and today's server-returned Attendance report. Styling is scoped
to this surface. EmployeeWorkspace supplies its capability-filtered destinations to
the new header/menu; Leave, Notifications, Schedule, Corrections, Payslips and Outbox
retain their existing owners and request contracts. The previous top tab row appears
on secondary services, with Presensi available to return to the dashboard.

The Attendance banner heading uses the signed-in bootstrap `displayName` at 26 sp
instead of the previous 29 sp `Masuk / Pulang` title. Its motivational text is a
single-line marquee that repeats when the text overflows. The borderless grid places
Project and account name at upper left, and the account photo at upper right spanning
those two text rows. The marquee and device clock share the next row. The menu and
notification buttons occupy the last two bottom-left cells, in that order, while the
server-returned duty badge occupies the bottom-right cell below the clock. The `Waktu perangkat` caption and
`DISCIPLINE CREATES A BRIGHTER TOMORROW` slogan are omitted. This clock remains
device time and does not establish server-verified Attendance time.

The banner label reads `ATTENDANCE: {Project}` from today's canonical `site.name`,
without the Client name. The separate Site/date header and language mock button are
removed. Logout replaces the People/Empower/Progress slogan beside the company name.
Notifications and the Employee services menu use contrasting icons and 48 dp touch targets. The Project
label can wrap within its remaining width. Existing company branding remains static: the current
Mobile bootstrap does not provide a tenant display name, and the UI must not use a
Client name as a substitute for tenant identity.

`GET /api/v1/mobile/me/profile-photo` is an authenticated, read-only projection of
the same profile source as Employee V2 (`user.selfie_path`, then Employee
`photo_path`). It uses the existing Mobile bearer/device-session/tenant identity
guard and accepts no target account or file selector. Upload paths must resolve
inside the configured or legacy upload root. Images are bounded to 10 MiB / 20 MP,
re-encoded without original metadata as JPEG up to 256x256 / 128 KiB, and returned
as base64 in the existing private/no-store envelope. No photo is `available=false`;
unreadable/unsupported files return `PROFILE_PHOTO_UNAVAILABLE`. No storage or schema
owner changes. Android uses the shared account/refresh gate, rejects redirects and
oversized/invalid responses, and retains the photo only in composition memory with
loading, empty, error and tap-to-retry states. Installing the Android build alone
does not activate this endpoint on the hosted backend.

Camera, policy-allowed QR capture, refresh, outbox/status navigation, and the existing
submission callback remain connected. Full history
and connectivity measurement are labelled mocks until implemented. GPS acquisition
uses the foreground adapter in Section 35. The dashboard
does not invent a roster, successful GPS capture, verified time sync, or accepted
receipt. Synthetic design data exists only in a labelled Compose preview.

The former client substituted Site coordinates when no device capture existed. This
unsafe fallback is removed from the presentation adapter: a mock never supplies
Attendance proof. GPS submission requires fresh device coordinates and precise
permission; QR submission retains backend validation and fails visibly if the server requires
additional location evidence. Camera capture alone is not labelled facial validation.
Server readiness/policy, duty state, required selfie and loading guard the action
buttons. The profile-photo GET is the only added backend route for this header;
schema, permission model and payroll behavior are unchanged.
