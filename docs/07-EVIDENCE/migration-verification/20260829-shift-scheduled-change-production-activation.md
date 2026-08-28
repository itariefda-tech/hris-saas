---
title: Shift Scheduled Change Production Activation
document_type: evidence
status: COMPLETE
module: shift-work-mode
concern: scheduled-crew-change-production-schema
environment: production
verified_at: 2026-08-29
release_commit: 06487b285a1493d11bfa1d265c5d9f1830a1e850
canonical_references:
  - ../../05-MODULES/shift-work-mode.md
  - ../../04-DECISIONS/ADR-004-roster-daily-schedule-authority.md
code_references:
  - ../../../app.py
  - ../../../migrations/20260829_shift_scheduled_change_v1.sql
---

# Shift Scheduled Change Production Activation

This record is operational evidence. Canonical ownership remains in the Shift & Work
Mode module document and ADR-004.

## Authorization and release

- Explicit production migration authorization was received on 2026-08-29.
- Initial feature release: `9446dffbe132`.
- Migration guard hotfix and active release: `06487b285a14`.
- Container image: `hris-saas-app:06487b285a14`.
- `origin/main` and server release SHA matched at deployment verification.

## Backup and guarded migration

- Deploy backup:
  `/opt/hris-saas-data/backups/presensi-06487b285a14-20260829-022040.db`.
- Dedicated pre-migration backup:
  `/opt/hris-saas-data/backups/presensi-pre-scheduled-change-20260829-021342.db`.
- Migration key: `shift-scheduled-change-v1`.
- Preflight checksum:
  `32f8dc090d6b9a38c1e3f594cc6b885d0f6e2d9c5d03810d9e82eb59380192d4`.
- Preflight: ready, non-partial.
- First apply was safely rolled back because the original guard required zero global
  FK violations while production had 878 historical Employee-child violations.
- The guard was corrected and regression-tested to capture the baseline and reject
  only newly introduced violations. It does not repair, hide, or remove historical
  violations.
- Final apply: successful.
- FK violations before/after: 878 / 878; introduced by migration: zero.
- Idempotent replay: successful.

## Post-activation verification

- `shift_scheduled_changes`: present, zero rows.
- `shift_scheduled_change_events`: present, zero rows.
- Workflow indexes: two present.
- SQLite integrity: `ok`.
- Local HTTP: 200.
- Public HTTP: 200.
- Authenticated workflow route boundary: unauthenticated request redirected with 302.
- Recent runtime error markers: zero.
- No synthetic workflow request, Employee, roster, Attendance, or payroll mutation was
  performed in production verification.

## Remaining boundary

The schema and release are operationally ready, but the first real request still
requires controlled operator UAT with two authorized actors and a future roster window.
Existing 878 historical FK violations remain a separate Employee data-quality concern.
