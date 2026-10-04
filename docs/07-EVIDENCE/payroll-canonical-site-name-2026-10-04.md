---
title: Payroll canonical Site name correction
document_type: evidence
status: COMPLETE_LOCAL
module: payroll
last_verified: 2026-10-04
---

# PT. PRIMA MAKMUR BITUNG — local identity correction

- UI and newly extracted source metadata use PT. PRIMA MAKMUR BITUNG.
- PMR BITUNG remains an input alias for existing workbooks/private extracts.
- Importer --database opens the destination SQLite read-only and resolves sites.id
  by the canonical name within --tenant-id. Different local/destination IDs are supported.
- Missing/ambiguous names and explicit IDs outside the matching tenant/Site fail closed.
- API and server-rendered readiness validate the selected canonical Site name and
  retain exact tenant/Site source binding. No database identity is rewritten.
- Existing explicit --site-id importer mode remains available for verified IDs.
- Verification: tests/test_payroll_setup_identity.py, tests/test_payroll_setup.py,
  tests/test_payroll_design_browser.py: 22 PASS, 0 FAIL, 0 SKIP (110.75 seconds).
  Disposable database/source tests prove ID mapping, tenant isolation, database
  non-mutation, alias compatibility, setup API and desktop/mobile browser behavior.
- No VPS deployment or production-source provisioning was performed. Private source
  availability at the destination remains a separate operational prerequisite.
