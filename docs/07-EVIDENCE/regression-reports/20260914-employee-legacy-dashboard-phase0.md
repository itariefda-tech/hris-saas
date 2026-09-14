---
title: Employee Legacy Dashboard Phase 0 Static Baseline
document_type: evidence
status: HISTORICAL
module: employee
owner: employee
last_verified: 2026-09-14
verified_against_commit: b24dd97
supersedes: []
code_references:
  - app.py
  - templates/dashboard/employee.html
  - static/js/dashboard_employee_mobile.js
  - tests/test_employee_dashboard_v2.py
  - tests/test_operational_communication.py
  - scripts/validate_docs.py
---

# Employee Legacy Dashboard Phase 0 Static Baseline

Evidence for the [active plan](../../06-EXECUTION/active-roadmaps/employee-legacy-dashboard-unification.md).
This records source inspection and documentation checks, not runtime certification.
No application, schema, operational database, credentials, or Android files were changed.
No application HTTP request, mobile session, production access, or message to Gemini was made.

## Baseline and method

- Original checkout: clean `main@ba8099d`. It remained on `main` during the audit.
- Fetched `origin/dev@b24dd97`; isolated worktree on `audit/employee-legacy-phase0`.
  Baseline content matched the original checkout (`git diff main..HEAD --stat` empty),
  but commit history differed. Do not infer branch equivalence from file equivalence.
- Read application map/current state/module index, Employee/Attendance/Leave/Patrol
  documentation, Android web/mobile boundary, ADR-002/004/005 and the active plan.
- Inspected route decorators and function bodies using text search and Python AST,
  then followed selected helpers into SQL/schema declarations. No `create_app()`
  import or operational database initialization was needed.
- Reviewed existing regression test names/assertions as test inventory only. Existing
  runtime test results in other documents were not counted as passes for this audit.
- Native Android checkout and Gemini's unpublished edits were not inspected. The
  worktree boundary prevents checkout interference, not shared-service incompatibility.

## Entry routes and navigation

| Source location at baseline | Observed contract |
|---|---|
| `app.py:3519`, `dashboard_employee` | GET `/dashboard/pegawai`; Employee role guard; shared context; renders `employee.html`. Query `v=2` renders preview v2 instead. |
| `app.py:3530`, `dashboard_employee_enterprise` | GET `/dashboard/pegawai-enterprise`; Employee role plus enterprise entitlement; denied users redirect to legacy. Adds `_employee_dashboard_v2_payload(user, "home")`. |
| `app.py:3544`, `dashboard_employee_v2_preview` | GET `/dashboard/pegawai-v2`; preview surface, not the proposed normal navigation target. |
| `app.py:3553-3747` | Existing guarded v2 feature routes call attendance/personal/patrol/guardtur group renderers. Reuse their named endpoints; do not embed their partial markup in legacy. |
| `app.py:3749`, `employee_dashboard_v2_api` | GET `/api/employee/dashboard-v2`; Employee role guard; `{ok, data}` from existing payload. API role guard is not identical to enterprise page entitlement. |
| `app.py:3757`, `employee_dashboard_v2_personal_api` | GET `/api/employee/dashboard-v2/personal`; existing personal read projection. |
| `app.py:53578`, `_employee_dashboard_context` | Employee, active Assignment, Site/Client, scope display, access summary and theme shared by both dashboards. |
| `app.py:54750`, `_employee_dashboard_v2_payload` | Adds effective capability, attendance, summaries, navigation/facility links and existing API actions. |
| `_employee_v2_bottom_nav.html`, `employee_v2.html` | Home/title link points to enterprise home (preview variants differ). Adding legacy links does not change this return behavior. |
| `app.py:2191`, `app.py:2366` | Assisted setup/ready-account handoff chooses enterprise or legacy according to entitlement. Phase 0 does not replace this choice. |

The original draft assumed two independent UIs sharing backend logic. The clarified
target adds legacy as an entry to existing v2 feature pages. It does not yet make legacy
the universal post-login or v2 Home destination. That distinction is explicit in the plan.

## Legacy endpoint and persistence map

Paths below are observed consumers, including template-local scripts. GET/POST are
actual registered methods; dynamic room IDs and leave action IDs need ownership checks.
SQL tables identify observed storage, not proof of tenant isolation or transactional
correctness. Guards listed are entry/helper evidence, not runtime penetration-test results.

| Legacy UI / handler | HTTP and endpoint | Route/helper owner and storage | Contract and guard evidence |
|---|---|---|---|
| GPS/selfie/QR proof, `fetchAttendanceProof` | GET `/api/attendance/proof` | `attendance_proof` -> `_attendance_readiness_for_user`, `_build_attendance_proof`; work plan from canonical roster | Action/method query; proof only after readiness validation; Employee API role |
| Masuk/Pulang, `handleAttendance` -> `submitAttendance` | POST `/api/attendance/checkin`, `/api/attendance/checkout` | `attendance_checkin/checkout` -> `_create_attendance_record` -> compatibility `attendance` and `_insert_attendance_event_contract_with_conn` for `attendance_events` | Multipart method/proof, device metadata, GPS or QR, selfie as applicable, CSRF; policy/work-plan/proof validation and replay checks |
| Restore/daily display | GET `/api/attendance/today` | `attendance_today` -> `_list_attendance_today`, `_attendance_readiness_for_user` | `{ok, data: records, readiness}`; Employee API role; record query reads compatibility `attendance` by email/date |
| Monthly summary | GET `/api/attendance/summary` | `attendance_summary` -> `_attendance_pay_cycle_summary_for_user` -> pay-cycle summary/leave helpers | Optional month; `{ok, data}`; current-user guard. Cycle/date semantics must match v2 |
| Izin form, `btnLeave` | POST `/api/leave/request` | `leave_request` -> `_create_leave_request`; `leave_requests`, optional approval routing | Multipart type/date_from/date_to/reason/attachment/CSRF; canonical Assignment/Employee/Site context and Leave policy; default submit unless draft explicitly requested |
| Izin history, `loadLeaveStory` | GET `/api/leave/my` | `leave_my` -> `_list_leave_requests_by_email` | Employee API role; legacy renders list/detail. Dedicated submit/cancel consumers exist in v2, not this legacy JS |
| Guard Tour status, `loadPatrolStatus` | GET `/api/patrol/status` | `patrol_status` -> `_patrol_status_payload`; routes/checkpoints/tours/scans | Role and addon gate; payload contains allowed actions, route/progress and scan proof |
| Guard Tour start | POST `/api/patrol/start` | `patrol_start` -> `_create_patrol_tour`; `patrol_tours`, associated session path | Assignment, roster shift, attendance and addon validation; no new schedule owner |
| Guard Tour scan | POST `/api/patrol/scan` | `patrol_scan` -> `_insert_patrol_scan`; `patrol_scans`, associated log/tour state | Route/checkpoint/order, proof, GPS/selfie rules and request replay validation |
| Ops notes/report/emergency | POST `/api/patrol_ops/create` | `patrol_ops_create` -> `_create_patrol_ops_event_with_report`; `patrol_operational_events`, `patrol_reports` | Multipart category/note/checklist/evidence/request ID; role/addon/active Assignment; critical incident may also create room/notifications |
| Ops timeline | GET `/api/patrol_ops/timeline` | `patrol_ops_timeline` -> `_patrol_ops_events`, `_patrol_ops_event_payload` | Role/addon and user/client filtering; not equivalent to communication incident list |
| Communication rooms, inline `loadRooms` | GET `/api/chat/list` | `api_chat_list` -> `_chat_list_for_user`; `chat_rooms`, `messages` | Session communication auth, feature gate, room scope; helper can ensure default rooms |
| Room history | GET `/api/chat/room/<int:room_id>` | `api_chat_room` -> `_chat_room_messages`; `messages` | Room access check; `{ok, data}` rendering; selecting foreign room must fail |
| Send chat | POST `/api/chat/send` | `api_chat_send` -> `_send_chat_message`; `messages` | JSON room/message fields, CSRF; communication gate, room access, rate guard |
| Delete own/allowed message | POST `/api/chat/message/delete` | `api_chat_message_delete` -> `_delete_chat_message`; message owner | JSON message ID, CSRF; keep existing deletion authorization |
| Thread listing | GET `/api/chat/room/<int:room_id>/threads` | `api_chat_threads` -> `_list_threads_for_room`; `threads` | Communication and room access guards |
| Create thread | POST `/api/chat/thread/create` | `api_chat_thread_create` -> `_create_thread`; `threads` | JSON room/thread fields, CSRF; checks `_user_can_access_chat_room` |
| Announcement list | GET `/api/announcement/list` | `api_announcement_list` -> `_list_announcements_for_user`; `announcements` | Feature/scope-aware list and unread count |
| Mark announcement read | POST `/api/announcement/read` | `api_announcement_read` -> `_mark_announcement_read`; `announcement_reads` | JSON announcement ID/CSRF; reader-specific state, list refresh |
| Communication incident list | GET `/api/incident/list` | `api_incident_list` -> `_list_incidents_for_user`; `incidents` | Communication feature and user scope |
| Report communication incident | POST `/api/incident/create` | `api_incident_create` -> `_save_incident`; `incidents`, optional chat room/thread/message | Multipart/CSRF/upload; Site/Client communication configuration; failure cleanup remains owner responsibility |
| Missing-profile modal, inline submit | POST `/api/employee/profile` | `employee_profile_create` -> `_employee_by_email`, `_create_employee` | Existing compatibility create path, not equivalent to v2 personal detail or canonical lifecycle service; reload after success |
| Theme | POST `/api/user/theme` | Existing User/theme preference owner | Legacy `initTheme`; preserve settings contract |
| Change password | POST `/api/auth/change_password` | Shared `change_password.js`, auth/session owner | Existing credential/session flow; excluded from refactor |
| Settings sync | GET `/api/app/settings-revision` | Shared `settings_sync.js` | Revision polling may reload page; test interaction with initialization |
| Logout | POST via `url_for('logout')` | Existing auth/session owner | Existing form retained |

The legacy page also loads `i18n.js`, `dashboard_back_guard.js`, shared theme assets,
and local storage/browser capture helpers. These are dependencies, not new domain owners.
No backend action endpoint was found missing among the routes listed above; this is a
static route finding only, not proof that every button/response succeeds in a browser.

## Concrete gaps and implementation implications

| ID / priority | Evidence | Implication / bounded next action |
|---|---|---|
| G1 / P1 | Legacy access summary uses addon helpers; v2 payload uses `_employee_v2_vertical_access` with effective policy precedence. Legacy patrol/chat tabs render without equivalent capability conditions; a final inline script restores Patrol visibility. | Phase 1 must gate new links with effective server capability; Phase 3 must prove full visibility parity. Do not bypass backend guards. |
| G2 / P1 | `updatePresenceReadiness()` derives status/buttons from browser online/GPS/selfie/QR state. GET today returns server readiness separately. | Phase 2 must distinguish capture readiness from roster/policy eligibility and show server blockers. Test missing roster, approved leave, method restrictions and stale state. |
| G3 / P1 | `_list_attendance_today` reads compatibility `attendance` by email/date. V2 uses the same helper with limit 20; today API uses limit 10. | Shared UI values are not proof of canonical event integrity or tenant safety. Test same user/business date and canonical events; preserve ADR-005. No query/writer rewrite in this phase. |
| G4 / P2 | Legacy labels successful attendance with browser time before later refresh; `restoreAttendanceState()` is async but initialization calls readiness immediately. | Verify reload/overnight/timezone and race states; render server result in Phase 2. Runtime failure is not asserted by static inspection. |
| G5 / P2 | Legacy Leave creates/submits and lists details; v2 consumes submit/cancel endpoints and richer status/actions. | Compare canonical lifecycle/status, and use existing v2 HR page for fuller workflow; do not invent alternate Leave states. |
| G6 / P1 review dependency | `_employee_site_client_context` has display fallbacks; legacy missing-profile flow calls compatibility root creation by email. | Do not infer roster eligibility from header location or extend profile creation. Canonical identity/missing-Employee cases require regression; wider convergence is separate scope. |
| G7 / P1 before action certification | `_create_attendance_record` contains a `finally: conn.commit()` path after canonical insertion. No exception/rollback rehearsal was performed. | Atomic failure behavior remains unproven; require disposable failure-injection evidence before action parity sign-off. Any shared writer fix needs coordination with Mobile, not a silent UI-task expansion. |
| G8 / P2 | `_chat_list_for_user(..., ensure_defaults=True)` can ensure rooms; incident/critical Ops handlers have secondary effects. | GET/aggregate evaluation is not automatically side-effect-free. Use disposable fixtures for runtime baselines and assert bounded writes. |
| G9 / documentation drift | Application map calls Mobile adapter backend token/bootstrap/receipt-only, but `app.py` also registers mobile attendance today/checkin/checkout, with `test_mobile_api_attendance.py`. | Treat live code as dependency evidence; do not assume web Attendance writers have no native consumer. Canonical Mobile docs remain Gemini's concern in this task. |
| G10 / P2 navigation | Existing Home v2 and onboarding handoff can go directly to enterprise dashboard. | Additional legacy entry point is the first increment. Universal home/landing replacement is explicitly not implemented. |

The shared writer concern G7 is a review requirement, not a claim of reproduced data
loss. No employee data or operational DB was used to investigate it.

## Verification scope and planned implementation tests

Phase 0 gates: document metadata/links/navigation, referenced route/helper existence,
and proof that the patch contains only the active plan, execution index and this evidence.
Full repository governance has a known baseline failure: Mobile A5 evidence lacks
frontmatter. Its file is outside this task's edits.

Runtime gates for later implementation include `tests/test_employee_dashboard_v2.py`,
`tests/test_operational_communication.py`, `tests/test_leave_policy_toggle.py`,
`tests/test_admin_employee_v2_connectivity.py`, and relevant Attendance/Patrol tests.
If shared helpers change, include `tests/test_mobile_api_a1.py`,
`tests/test_mobile_api_attendance.py`, and Attendance-to-Payroll downstream regressions.
Add legacy/v2 parity and browser scenarios on disposable fixtures when implementing.
Physical GPS/camera behavior and real account/device UAT remain separate acceptance.

## Executed verification

| Check | PASS | FAIL | SKIP | Result / boundary |
|---|---:|---:|---:|---|
| Changed-document governance using `validate_repository()` filtered to the exact three changed paths | 1 | 0 | 0 | Three documents, zero metadata/link violations; complete errors retained below, not suppressed in the repository test |
| Explicit plan metadata/code references and execution-index/evidence backlinks | 1 | 0 | 0 | Required metadata, referenced files and navigation exist |
| Python AST cross-check of names/paths written in the plan/evidence | 1 | 0 | 0 | 15 named page handlers, 31 helpers, 31 registered route paths exist; app was not imported |
| Exact patch-scope check plus `git diff --check` | 1 | 0 | 0 | Only three documentation files; no runtime, schema, Mobile or v2 implementation changes |
| `.venv/Scripts/python.exe -m pytest -q tests/test_validate_docs.py` | 0 | 1 | 0 | One known baseline violation in Mobile A5 evidence; no new violation from this patch |

The unmodified baseline `python scripts/validate_docs.py` already reported the same
one violation: `docs/07-EVIDENCE/completion-records/integration/MOBILE_ATTENDANCE_PHASE_A5_EXECUTION_RECORD_2026-09-13.md`
has no frontmatter metadata. The post-edit pytest run confirms the same cause. That
Android-owned evidence file was not edited and no assertion was weakened. Full
repository governance is therefore **not green**; remediation belongs with its owner.

System Python initially had no pytest. An isolated, Git-ignored `.venv` was created in
the task worktree and pytest installed there; the existing documentation test then ran
normally. No global environment or user configuration was modified.

Totals: **4 targeted checks PASS; repository pytest 0 PASS / 1 FAIL / 0 SKIP**.
Runtime/domain/browser tests were not run because this phase changes documentation
only; they are future implementation gates, not skipped successful coverage.
Phase 0 mapping is complete with the explained repository-wide documentation failure.
The dashboard restoration feature and any production rollout remain incomplete.

Next: implement Phase 1 navigation/capability in isolated legacy web files, after
refreshing the `dev` baseline and checking concurrent edits. Do not interpret this
evidence as authorization to repair shared Attendance transactions or alter v2/auth.
