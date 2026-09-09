---
title: Roster Import Modal Local Verification
document_type: evidence
status: HISTORICAL
module: shift-work-mode
last_verified: 2026-09-06
verified_against_commit: b754646
supersedes: []
code_references:
  - app.py
  - templates/dashboard/admin_rosters.html
---

# Roster Import Modal — Local Verification

Import now opens from the Import button immediately before the publication info
button, outside the child binder. Existing import URLs open the dialog over the
roster list. CSV endpoints, parser, permissions and persistence remain unchanged.

Final verification: 15 unique PASS, 0 unresolved FAIL, 0 SKIP.
- 13 non-browser checks: readiness UI, R1G Bulk/Copy/Import, baseline roster UI,
  and Duty Coverage workspace navigation.
- 2 Chromium checks: daily/copy/info/import navigation and full CSV import modal.
  Proves desktop/mobile button order, template download, CSV upload, persisted
  employee/date/source after reload, legacy deep link, invalid-file message,
  Escape and focus restoration.
- Diff whitespace and canonical documentation links: PASS.

Initial failures exposed button sizing and Escape focus timing; explicit button
width/flex and synchronous focus plus active-modal Escape handling fixed these.
Visibility assertions now wait for the existing CSS transition. All failed checks
passed their reruns. Existing tab assertions were updated to the requested modal
contract and previously removed Bulk tab.

All writes used disposable pytest SQLite data and local Flask/Chromium synthetic
accounts. No production data or deployment. Next checkpoint: P2 visual local UAT,
which is safe with synthetic data. Canonical contract remains in
[Shift and Work Mode](../../05-MODULES/shift-work-mode.md).
