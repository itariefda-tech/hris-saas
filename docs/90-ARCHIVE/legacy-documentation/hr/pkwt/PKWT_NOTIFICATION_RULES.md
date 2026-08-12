---
title: "PKWT Notification Rules"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/pkwt.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# PKWT Notification Rules

- `> 98` hari: `ACTIVE`.
- `0..98` hari: `EXPIRING`.
- `< 0` hari: `EXPIRED`.

`refresh_expiry` idempotent melalui `expiry_notification_at`; event `PKWT_EXPIRING_NOTIFICATION_CREATED` hanya dibuat sekali. Keputusan tetap manual: `RENEW` atau `STOP`.
