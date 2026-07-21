# PKWT Notification Rules

- `> 98` hari: `ACTIVE`.
- `0..98` hari: `EXPIRING`.
- `< 0` hari: `EXPIRED`.

`refresh_expiry` idempotent melalui `expiry_notification_at`; event `PKWT_EXPIRING_NOTIFICATION_CREATED` hanya dibuat sekali. Keputusan tetap manual: `RENEW` atau `STOP`.
