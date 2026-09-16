---
title: Android GPS device UAT attempt 2026-09-17
document_type: evidence
status: HISTORICAL
module: android-mobile
owner: mobile-program
last_verified: 2026-09-17
verified_against_commit: worktree
supersedes: []
code_references:
  - docs/06-EXECUTION/active-roadmaps/android-mobile-roadmap.md
  - tests/test_mobile_api_attendance.py
---

# Android GPS device UAT — 2026-09-17

## Decision for the original satellite-only build

**PARTIAL — real GPS acquisition remains blocked.** After the owner enabled MIUI
USB security controls and reconnected the device, automatic input and device login
succeeded. GPS attempts displayed the bounded 15-second timeout without obtaining a
fix. This does not establish successful GPS Attendance or release acceptance.

## Isolated target

- Physical Redmi `2201116SG`, Android 13/API 33.
- Disposable package: `id.my.feira.app.hris.mobile.debug.gpsuat`, version
  `1.0.0-rc1-debug`, versionCode 8. Existing `.debug` application/session preserved.
- Flask loopback backend on port 18765 via USB reverse, using the synthetic fixture
  from `tests/test_mobile_api_attendance.py` and SQLite under the ignored local
  `.pytest_cache/gps-uat-20260917/` directory. No operational database or production API.
- Original build attempted Gradle 9.6 with the worktree's Java 25 daemon criteria;
  startup stalled in the downloaded Java toolchain probe. Only that attempt's wrapper
  and child probe were stopped. Main repository configuration was not changed.
- A disposable Android source snapshot under `.gradle/gps-uat-project-20260917/`
  used installed JDK 17, the same Gradle 9.6/AGP 9.4 configuration and 48 byte-identical
  source files. An untracked init script set only the isolated application suffix;
  a build property selected the loopback API. This is debug UAT build evidence, not
  verification of the original Java 25 build environment or a signed release.

## Observed checks

- `:app:assembleDebug`: **PASS**, 3m 1s, 39 tasks executed. Existing deprecation and
  unnecessary-safe-call warnings remain; no source correction required.
- APK identity verified with build metadata and `aapt dump badging`.
- APK SHA-256: `f65649d04693de3c55b5bbe7e530b7d362aef363cf6cd8158a7a66597cd37e4b`.
- First install: device returned `INSTALL_FAILED_USER_RESTRICTED`. After the owner
  confirmed readiness and accepted installation, the retry returned **Success**.
- Launch: **PASS**, `Status: ok`, `COLD`, `MainActivity`, TotalTime 2,586 ms.
- ADB input: initial MIUI `INJECT_EVENTS` blocker resolved after owner action and
  local ADB restart. Tap/type controls worked thereafter.
- Device login/bootstrap/today: **PASS**, synthetic account authenticated and the
  synthetic Site Monas, date, Shift Pagi, Ready and OFF Duty context rendered.
- Session after process restart: **PASS**, Attendance returned without credential
  re-entry following permission-revocation process termination and force-stop.
- GPS timeout/retry UI: **PASS**, searching feedback includes a 15-second limit;
  attempts ended with the timeout instruction and an available Ambil GPS control.
- Location disabled: **PASS**, disabling the device location switch produced
  `GPS belum aktif`. Original enabled state was restored and verified.
- Permission denied: **PASS**, selecting `JANGAN IZINKAN` produced the explicit
  precise-location permission instruction. Approximate-only permission remains
  **INCONCLUSIVE**: subsequent dialogs changed before the intended automation
  selection and the inspected runtime permission was precise/granted.
- Background cancellation: **PASS** for visible state. While searching, Home was
  pressed, the app stayed in background for 3 seconds, then returned before the
  timeout with Belum diambil/Ambil GPS and no searching state. Listener cleanup
  was not independently instrumented.
- Submission without a fix: **PASS**, tapping MASUK/PULANG created no queue item;
  Antrean displayed `Tidak ada antrean` and canonical event count remained zero.
- Disposable DB: `integrity_check=ok`, zero foreign-key violations, zero canonical
  Attendance events at the final read-only checkpoint.

No unit/integration suite or lint was run. Seven focused functional checks above
passed, one permission case is inconclusive, and the real-fix-dependent cases below
remain blocked. No functional acceptance is inferred from static checks or build.

## Observed UI issue

The empty Masuk/Pulang report displays literal `null` instead of an empty-state
placeholder. Record as P2 presentation defect; no source change was made in this UAT
attempt. The Internet card also explicitly displays Mock/Belum dicek, so it cannot
serve as connectivity evidence.

## Functional cases still pending

Approximate-only permission; real coordinate acquisition and accuracy; 60-second
expiry; clearing an acquired fix on background; check-in/out; server geofence
acceptance/rejection; outbox receipt and exactly-once canonical event verification.

Priority P1: resume real GPS capture with the Redmi near a window or outdoors, then
complete dependent Attendance cases against this disposable environment. The owner
has been asked to position the phone; no simulated GPS or operational account was
substituted to bypass this gate. The isolated app and disposable fixture are retained
for continuation; the existing operational app/session remains untouched.

## Follow-up: repeated online failure and location repair

The owner reports repeated failure in manual online UAT, while the web application
obtains location. The original Android adapter requested only satellite GPS updates
with a 15-second deadline. The web adapter uses browser high-accuracy geolocation,
without selecting the satellite-only provider. This is a concrete acquisition-path
difference; the report does not prove all device settings or GNSS conditions.

The updated Android adapter uses Play services Fused Location 21.4.0 for a high-accuracy
current fix (`maxUpdateAgeMillis=0`). At 3 seconds, enabled platform fused/GPS/network
providers also participate. All requests share one 30-second timeout and are cancelled
after completion or foreground cancellation. Samples older than 15 seconds, invalid
coordinates/accuracy and invalid timestamps are rejected; 60-second expiry and server
geofence/receipt authority are retained. No backend/business policy was changed.

Focused verification:

- Exact snapshot of 50 current `app/src` files, Gradle 9.6/AGP 9.4, JDK 17; original
  Java 25 daemon criteria were preserved outside the disposable build snapshot.
- `:app:testDebugUnitTest --tests '*DeviceLocationFixTest' --tests
  '*AttendanceSubmitRequestTest' :app:assembleDebug`: **PASS**, 2m 43s.
- **6 tests passed, 0 failed, 0 skipped**: sensor evidence preservation, stale/future
  sample rejection, original-age expiry, invalid samples, no invented accuracy/geofence
  threshold, and existing QR payload preservation. No broad suite or release lint.
- Merged manifest has precise/coarse foreground location, no background-location
  permission. APK contains the fused and platform adapters and configured HTTPS host.
- Online debug APK SHA-256:
  `eab76cc98b01a926b79dd52043a7a6d574943bc315519360510fbea449423ea1`.
- `adb install -r`: **Success**, data preserved; MainActivity launch `Status: ok`.
- After owner unlock: **real location capture PASS** on the Redmi, with visible
  `Lokasi tersedia` and accuracy **±20 m**. A second capture after backgrounding
  also produced **±20 m**. Only location status/accuracy was inspected; coordinates
  and employee details were not copied into the evidence.
- Background cancellation during an in-progress retry: **PASS**, searching stopped
  and the UI returned to Ambil GPS. Backgrounding after an acquired fix also cleared
  the location: **PASS**. Recapture remains available.
- No online Attendance submission was sent by automation in this repair. Real fix
  acquisition is now verified; check-in/out/receipt acceptance remains manual. Device
  expiry timing and devices without Play services were not rerun in this checkpoint.
- The tested online APK and matching output metadata were copied to the standard
  Android `app/build/outputs/apk/debug/` directory to replace the stale build artifact.

Reference: [Android current-location guidance](https://developer.android.com/develop/sensors-and-location/location/retrieve-current).
**Current decision: GPS_CAPTURE_PASS / ONLINE_ATTENDANCE_MANUAL_UAT_PENDING.**

Owner follow-up: `oke berhasil`, followed by authorization to push all pending changes
in both repositories and promote dev to main. GPS acceptance is confirmed; no additional
check-in/out or receipt reconciliation details were supplied with that confirmation.

Publication preflight for the authorized complete two-repository checkpoint:

- Android A14 offline evaluator: 15/15 synthetic tests passed; XML/JSON candidate
  files parsed; changed-file credential-pattern scan found no candidate secrets.
- Backend registration gate: dedicated test passed, JavaScript syntax passed.
  Running its four-test file gave 3 PASS / 1 FAIL / 0 SKIP: the global visible-copy
  assertion still finds `tenant` in `admin_assignments.html`, `projects/error.html`
  and `projects/workspace.html`. All three files are byte-equivalent after newline
  normalization to `origin/main`, so this is a confirmed pre-existing label failure.
  The test/assertion was not weakened and those templates were not changed.
- Existing Android source/build/6 focused tests and Redmi GPS evidence above remain
  applicable. Java 25 daemon criteria are included as existing user changes; the
  recorded successful APK build used JDK 17 in the disposable snapshot. Java 25
  daemon startup and signed distribution are not established by this checkpoint.
- Promotion scope includes the pending backend registration-gate commit and all
  reviewed non-ignored source/docs changes. Local SDK/endpoint configuration, APKs,
  signing inputs, disposable databases and device helper artifacts remain ignored.
