---
title: Registered Employee Password Reset Verification
document_type: evidence
status: HISTORICAL
module: employee
last_verified: 2026-09-08
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/account_provisioning.py
---

# Registered Employee password reset — 2026-09-08

Evidence only. Superadmin can reset active registered Employee accounts from the
existing three-dot menu, including READY assisted accounts and legacy registered
accounts. The existing Auth owner issues one-time 72-hour credentials, revokes
sessions, preserves the reference photo, and requires password change. No email,
new User, schema migration, or live account mutation is involved.

At the user's request for a quick demo, verification was narrowed; the broad K/L
suite was interrupted and is not claimed complete. Focused HTTP checks for both
READY and legacy registered accounts passed: 2 PASS, 0 FAIL, 0 SKIP, 8 deselected.
They cover CSRF rejection, one-time/idempotent response, old session/password
rejection, setup gate, password completion, preserved photo, no plaintext in DB,
and foreign-key integrity on disposable SQLite. Initial test harness failures
were missing JSON content type/CSRF initialization and an incorrect expected
login denial status (the existing API returns 400); these were corrected.

Python/Jinja parsing, JavaScript syntax, and diff whitespace checks passed.
Flask and BrowserSync both returned HTTP 200. New browser/security-negative
cases are present but were not run in this narrowed verification. Manual demo
through the three-dot menu is the next checkpoint; no VPS deployment was done.
