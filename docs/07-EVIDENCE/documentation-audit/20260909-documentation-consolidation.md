---
title: Documentation Consolidation and Legacy Cleanup 2026-09-09
document_type: evidence
status: HISTORICAL
module: documentation-governance
last_verified: 2026-09-09
verified_against_commit: 5e3724f
supersedes: []
code_references:
  - scripts/validate_docs.py
  - tests/test_validate_docs.py
---

# Documentation Consolidation and Legacy Cleanup — 2026-09-09

## Scope and authority

This cleanup used
[00-CURRENT-APPLICATION-MAP.md](../../00-CURRENT-APPLICATION-MAP.md) as its baseline and
cross-checked confirmed drift against runtime code, schema/migrations, tests, ADR-004,
ADR-005, and canonical module documents. No application code, schema, migration,
database, deployment, or business policy was changed.

Project Workforce / Project Workspace remains WIP. The cleanup removed its duplicate
module-canonical document but preserved the active execution roadmap, tests, and
evidence. Historical evidence and the governed archive were preserved unless a file was
an unreferenced duplicate or incomplete note with no independent historical value.

## Inventory and classification result

- 380 Markdown files live under docs/ after cleanup; every one has frontmatter.
- The validator governs 384 Markdown files including the four repository-root entry
  documents.
- Canonical layer: 18 active documents, including the current application map and 13
  baseline module authorities.
- Execution layer: 12 active, 2 draft, and 1 in-review documents.
- Governed archive: 171 documents with archive/non-authority metadata.
- Exact normalized Markdown duplicate groups outside caches: 0.

Counts describe this worktree and are evidence, not a fixed future quota.

## Confirmed misleading or obsolete material corrected

| Finding | Evidence | Resolution |
|---|---|---|
| Current State mixed Project Workspace WIP into the baseline and repeated long phase logs. | User-directed baseline firewall and 11 excluded routes in the application map. | Replaced with a concise summary; WIP now points only to execution. |
| Module Status and module index presented Project Workspace beside canonical modules. | WIP has no business schema/writer and was explicitly excluded. | Removed the module-canonical document and added WIP firewalls to both indexes. |
| Architecture and Domain Rules allowed Assignment schedule fallback. | ADR-004 says missing dated roster is a blocker. | Corrected both to roster-only authority. |
| Architecture claimed only Employee Core 7/PKWT migrations and a models/employee layer. | Current migration tree is broader; models/__init__.py is not an ORM model layer. | Rewrote the runtime/persistence summary. |
| Current summaries said Position was required on Assignment. | Template has no required attribute; service accepts optional position_id. | Corrected to optional with tenant-safe validation when supplied. |
| Current summaries and Git workflow treated Employee Import v4 as the default. | Runtime downloads EMPLOYEE_IMPORT_V5_CONTRACT. | Corrected active summaries/workflow; v4 phase documents marked historical. |
| Current State and Phase K evidence exposed 16 characters as the current assisted credential contract. | TEMPORARY_CREDENTIAL_LENGTH equals 8. | Corrected canonical summaries and marked Phase K historical with a visible warning. |
| Five Roster evidence records used invalid status enums. | Documentation validator status contract. | Normalized all five to HISTORICAL. |
| Four evidence records had no metadata. | Governed docs require machine-readable classification. | Added evidence/HISTORICAL frontmatter. |

## Removed or relocated

- Deleted docs/Backup4GENT5.md: an unreferenced 2026-08-19 partial copy of the live
  AGENTS.md; retaining it invited agents to follow obsolete guidance.
- Deleted docs/workforce-saas-core/81-klasifikasi_menu_siderbar: an unreferenced,
  extensionless July note ending with “lanjut md 82”, with no current contract or
  historical proof.
- Deleted docs/05-MODULES/project-workspace.md: its concise WIP boundary duplicated
  the surviving execution roadmap and falsely occupied the canonical module layer.
- Relocated root export-matrix_roster_topdf.md to
  [roster-pdf-export.md](../../06-EXECUTION/active-roadmaps/roster-pdf-export.md), added
  DRAFT metadata, and added a visible not-implemented warning. The plan remains
  available without pretending its endpoint, renderer, or UI already exists.

## Governance hardening

- AGENTS.md, README.md, and DOCS_START_HERE.md now put the application map first in the
  canonical reading path.
- The validator now requires the application map in AGENTS.md, scans all root Markdown,
  requires metadata for every documentation Markdown file, and rejects a
  project-workspace canonical module while the WIP firewall is active.
- The old August documentation inventory/classification/drift artifacts are now
  HISTORICAL, not active repository state.

## Verification

| Check | Result |
|---|---|
| .venv/bin/python -m pytest -q tests/test_validate_docs.py | 1 PASS, 0 FAIL, 0 SKIP |
| python3 scripts/validate_docs.py after final validator hardening | PASS; 384 governed Markdown files |
| Internal link, module-authority, roadmap-concern, metadata, forbidden-reference checks | 0 violations |
| git diff --check | PASS |

The validator was rerun after this record and final governance hardening.

## Deferred candidates requiring separate evidence

- The remaining evidence documents with ACTIVE status are not in the default reading
  path, but their status vocabulary is noisy. Reclassify them only after checking whether
  current operational runbooks depend on them.
- Several large active roadmaps mix completed phase ledgers with genuinely open external
  gates. They should be split into concise active gates plus historical completion
  evidence concern-by-concern; this cleanup did not mass-archive them without owner
  review.
- The confirmed orphan Jinja template is code hygiene, not Markdown cleanup.

Priority next step: P2 documentation hygiene — consolidate one active roadmap concern at
a time, starting with Employee Import and Duty Coverage, after confirming the remaining
external gates. This is safe as documentation work but should not silently close or
authorize any rollout.
