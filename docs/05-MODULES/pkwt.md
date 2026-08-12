---
title: PKWT
document_type: canonical
status: ACTIVE
module: pkwt
owner: hr-contracts
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes:
  - docs/90-ARCHIVE/superseded-audits/hr/pkwt/PKWT_CURRENT_STATE_AUDIT.md
  - docs/90-ARCHIVE/completed-roadmaps/hr/pkwt/PKWT_IMPLEMENTATION_ROADMAP.md
code_references:
  - services/pkwt.py
  - migrations/20260721_pkwt_domain.sql
  - tests/test_pkwt_domain.py
---

# PKWT

PKWT owns fixed-term employment contract data, validation, audit trail, document-related contract fields, and its Employee relationship. The active service is `services/pkwt.py`; explicit persistence is defined by `migrations/20260721_pkwt_domain.sql`.

Status is `PARTIAL`: service/migration/test foundations exist; import, notification, document, and UI claims must be verified against runtime consumers before expansion.

