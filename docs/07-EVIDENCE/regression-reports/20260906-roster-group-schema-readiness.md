---
title: Roster Group label and local schema readiness
document_type: evidence
status: IN_REVIEW
module: shift-work-mode
last_verified: 2026-09-06
---

# Roster Group and schema readiness

Parent binder label changed from Rotasi & Regu to Roster Group. Existing rotation
URLs, child workflows, permissions, and canonical employee_rosters ownership remain.
The child navigation accessible name follows the parent label.

Read-only schema inspection of the local presensi.db found all four RCR-1 domain
tables and both scheduled-change tables absent. Both canonical migration preflights
reported ready=true and partial_schema=false. SQLite integrity_check returned ok;
foreign_key_check returned zero violations. The database contains operational rows
and is not proven disposable. No active database migration or data mutation was run.
Prior deployment documentation does not establish this local database's readiness.

Required activation is the existing checksum-guarded RCR-1 migration followed by the
scheduled-change migration, after authorization for the local operational database,
a verified SQLite backup, and a fresh preflight. Postflight must verify integrity,
foreign keys, preserved existing data, and all five child pages. No production
activation is included.

Regression adds a synthetic disposable-database reproduction of the missing-schema
alert, verifies GET does not create schema, explicitly applies both migrations,
checks foreign keys, and reloads all five child views with no schema alert.
The label is asserted through tenant-admin and Client-admin rendering and the
existing Chromium downstream flow.

Verification result: pending completion of the local regression run.
