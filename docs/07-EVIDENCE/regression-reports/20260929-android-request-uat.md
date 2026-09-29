# Android dashboard request audit — 2026-09-29

Classification: EVIDENCE. Scope: Android dashboard Leave and individual Attendance
corrections, with their existing Mobile V1 and approval/domain dependencies.
All mutations during verification use synthetic users and disposable local databases.
No environment settings, real employee records, device installation or deployment changed.

## Flow mapping

| Android action | Submitted type | Canonical owner |
| --- | --- | --- |
| Cuti | `annual` → `annual_leave` | Leave |
| Izin | `izin` → `permission` | Leave |
| Sakit | `sakit` → `sick_leave` | Leave |
| Izin Khusus | `special` → `special_leave` | Leave |
| Error-In | `missing_checkin` | Correction / `missing_punch`, checkin |
| Error-Out | `missing_checkout` | Correction / `missing_punch`, checkout |
| Correct-In | `update_checkin` | Correction / `update_event`, checkin |
| Correct-Out | `update_checkout` | Correction / `update_event`, checkout |

## Defects corrected

- Active dashboard submission regenerated UUIDs on each attempt. Attempted bodies
  now persist encrypted per account before transport and replay exactly after an
  uncertain result or screen recreation. Definitive rejection unlocks editing.
- Leave labels incorrectly relied on shared `leave_type=izin`; they now use
  `request_kind`. Correction receipts/history add direction-specific
  `regularization_type`, `action`, `time`, retaining `correction_type` compatibility.
- Partial history errors were hidden; cancelled/draft/unknown status could look
  pending. Errors and real status are now visible; the 30-row/category limit is explicit.
- File selection read unrestricted streams before size validation. Reading now
  stops at 2 MB + 1 byte and rejects empty input. Date range/reason checks stay
  consistent with the existing server boundary.
- Next-calendar-day event timestamps were applied only to bulk overnight
  corrections. Individual corrections now use the same canonical roster/snapshot
  rule, retaining the original business `work_date`.

## Verification

New backend tests live in `tests/test_mobile_employee_uat.py`; Android tests are
`EmployeeRequestsTest` and `EmployeeRequestHistoryTest`. Existing mobile submission,
capability, correction, bulk/downstream and Leave policy tests are included.

- Backend regression suite: 64 passed, 0 failed, 0 skipped. This covered Mobile API
  Attendance, A4/A6/A7, all new request cases then present, correction Stage 6,
  Attendance bulk/downstream and Leave policy.
- Source-latest focused backend rerun: 15 passed, 0 failed, 0 skipped. It covers all
  eight request types on day and overnight rosters, receipt replay/conflict,
  validation/rejection, attachment persistence/redaction, no-event-before-approval,
  next-day overnight event timestamp and assigned-admin approval API.
- Document Hub regression retained from the preceding same-worktree fix: 5 passed,
  0 failed, 0 skipped.
- Android clean gate: 52 unit tests passed, 0 failed, 0 skipped; assemble and lint
  passed. After the final UI copy/fallback adjustment, the source-latest incremental
  `testDebugUnitTest assembleDebug lintDebug` rerun also passed (55 tasks: 18
  executed, 37 up-to-date). Debug APK SHA-256:
  `0e4f51fd3d8aff9533045d6801f105ad2aa2c1ba529ed393ccf6a54b7a0e8f98`.

One separately run global contract test fails:
`test_a1_openapi_contract_is_parseable_and_matches_foundation_routes`.
Root cause: OpenAPI's declared path set predates existing onboarding, notification
ack-all, document and attendance projection routes. The path set is identical to
`HEAD`; that test is unchanged. This patch changes descriptions of Leave/correction
routes only and introduces no routes. The mismatch is a pre-existing global
documentation/contract gap, not a failure of the eight request paths. No assertion
was removed or weakened. Global contract reconciliation is outside this bounded audit.

## UAT boundaries and prerequisites

- No ADB device was connected; no physical Android UI/E2E acceptance is claimed.
- Build, transport tests and disposable API tests do not verify the target server.
  Both client and backend changes must be present for direction-specific history
  and overnight correction fixes. Older backend responses remain readable generically.
- Leave request kinds must be enabled by the employee's effective capability/policy.
- Individual correction approval uses the existing admin API and requires
  `APPROVAL_ROUTING_ENABLED`, an active `attendance_regularization` `admin_direct`
  policy and a valid assigned approver. The routed API is tested with synthetic data;
  target-server routing and the operator's approval-screen path remain UAT checks.
- Pending/rejected requests must not be treated as accepted Attendance or as final
  Payroll input. No business policy, permission, tenant boundary or legacy writer changed.

Priority next checkpoint: verify all eight actions on a UAT handset, then refresh,
reopen, retry after a dropped connection, approve/reject using the assigned admin,
and check an overnight checkout against its roster business date. This is safe with
synthetic UAT data; deployment or using real employee data needs separate authorization.
