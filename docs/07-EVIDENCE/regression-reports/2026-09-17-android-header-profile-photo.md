---
title: Android Attendance Header Grid and Profile Photo Verification
document_type: evidence
status: ACTIVE
module: android-mobile
environment: disposable-local-sqlite-and-redmi-debug
verified_at: 2026-09-17
verified_against_commit: worktree
canonical_references:
  - ../../05-MODULES/android-mobile-blueprint.md
code_references:
  - ../../../app.py
  - ../../../services/mobile_profile.py
  - ../../../contracts/mobile/openapi-v1.yaml
  - ../../../tests/test_mobile_profile_photo.py
  - ../../../tests/test_mobile_api_a1.py
---

# Android Attendance header grid and profile photo

The header follows the supplied borderless grid: Project/account on the upper left,
profile photo on the upper right, marquee/clock on the next row, and menu then bell
at bottom left with the duty badge below the clock. Logout stays in the company header.

The authorized photo integration adds a read-only self-profile endpoint and an
Android memory-only consumer through the shared account/refresh gate. Profile source
ownership, permissions, schema and Attendance submission remain unchanged.

## Verification

- Backend: `python -m pytest tests/test_mobile_profile_photo.py tests/test_mobile_api_a1.py tests/test_mobile_api_attendance.py -q --disable-warnings`
  using the existing development venv and disposable SQLite fixtures: **29 PASS,
  0 FAIL, 0 SKIP**.
- Initial regression runs exposed two stale A1 assertions: the endpoint inventory
  omitted seven already-existing payroll/supervisor paths, and its cache header
  expected `no-store` instead of the already-existing stronger
  `no-store, private, max-age=0`. Both were cross-checked against HEAD/runtime and
  corrected without weakening equality checks. The final regression passed.
- Android: `testDebugUnitTest assembleDebug lintDebug`: **24 JVM PASS, 0 FAIL,
  0 SKIP**, debug assembly and lint successful. Tests cover thumbnail decoding,
  request headers, redirect refusal, response size limits, account mismatch,
  expired-access refresh and post-logout rejection.
- Build used the ignored `.gradle/attendance-header-verify-20260917` workspace,
  working JDK 17 and SDK path, because the main checkout's Java 25 startup and
  relocated SDK executable previously stalled. All changed production Kotlin
  source hashes matched the working tree. Tracked toolchain settings were preserved.
- APK SHA-256: `65d5ede71e1dd0106e7d89707f7b59e3e0c98e9e9b815ea491206ce43e200a07`.
- Connected Redmi Android 13: in-place debug APK installation succeeded; cold launch
  returned `Status: ok`, `MainActivity`, 4756 ms. This is launch evidence, not visual
  or authenticated photo workflow acceptance.

## Remaining boundary

The new backend endpoint is not deployed. Actual account-photo display against the
hosted backend requires a separately authorized backend deployment and subsequent
device UAT. No production database, profile file or backend service was modified.
