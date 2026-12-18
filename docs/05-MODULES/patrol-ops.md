---
title: Patrol Ops
document_type: canonical
status: ACTIVE
module: patrol-ops
owner: patrol-ops
last_verified: 2026-12-18
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/roadmap_patroli_Ops.md
  - docs/90-ARCHIVE/legacy-documentation/roadmap_fix-patroli_ops.md
code_references:
  - app.py
  - templates/dashboard/admin_guard_tour.html
  - templates/dashboard/admin_patroli_ops.html
  - templates/dashboard/employee_v2_page.html
  - templates/dashboard/employee.html
  - templates/dashboard/dsbev1/_tab_guard_tour.html
  - templates/dashboard/dsbev1/_tab_field_ops.html
  - static/css/dsbev1_patrol_ops.css
  - static/css/dsbev1_guard_tour.css
  - static/js/dsbev1_guard_tour.js
  - static/js/dsbev1_patrol_ops.js
  - static/js/employee_v2_pages.js
  - static/js/employee_v2_patrol_ops.js
  - tests/test_operational_workflow_continuity.py
  - tests/test_patrol_capability_v2_sync.py
  - services/mobile_guard_tour.py
  - tests/test_mobile_guard_tour_p1.py
  - tests/test_guard_tour_p2.py
  - tests/test_guard_tour_p3.py
  - tests/test_guard_tour_p4.py
  - tests/test_dsbev1_mobile_frame.py
  - static/js/employee_v2_patrol_map.js
---

# Patrol Ops

Patrol Ops is an optional, module-gated vertical covering patrol routes, checkpoints, tours/sessions/scans/logs, reports, incidents, and operational events. Employee identity and SaaS tenant/module/permission gates remain external owners.

Status is `PARTIAL`: active routes, tables, and tests exist, but production/device/add-on rollout evidence is not implied by local code.

## DSBEV1 Patrol Ops Surface (2026-12-17)

DSBEV1 exposes Patrol Ops and Guard Tour as separate, scoped field-operations surfaces. Guard Tour uses the existing patrol routes, checkpoints, tours, scans, setup-request workflow, and employee capability gates; it does not create a parallel data owner.

The worker-facing flow follows the operational patrol baseline of post-order adherence, initial/routine observation, handover, gate/access logging, objective incident reporting, escalation for critical events, equipment readiness, and evidence capture. Normal conditions are reportable so a completed shift has an auditable operational record, not only exceptions.

DSBEV1 uses separate cards and form stages for **Operasional utama** (Insiden, Evidence, Catat ronde) and **Operasional pelengkap** (Gate, Handover). Each card stage switches only its own forms; Insiden and Gate are the initial open forms. Their grids are fixed at three and two columns, respectively. The primary card uses an icon-only timeline refresh control.

The DSBEV1 client connects only to the existing Patrol Ops contracts:

| Flow | Method | Endpoint | Scope / persistence |
| --- | --- | --- | --- |
| Load today timeline and site summary | `GET` | `/api/patrol_ops/timeline` | Current employee assignment/site; reads `patrol_operational_events` and derived report metrics |
| Create patrol, handover, gate, incident, or evidence event | `POST` | `/api/patrol_ops/create` | Active assignment/site; writes the event and report atomically, with client-request idempotency |

The UI sends `client_request_id`, CSRF, device time, optional evidence, and GPS coordinates for critical/emergency incidents when available. Server-side add-on, role, assignment-period, tenant/site, validation, upload, and incident-escalation rules remain authoritative. Employee DSBEV1 does not receive admin status-update or CSV-export actions; those remain Admin Patrol Ops responsibilities.

## DSBEV1 Guard Tour Surface (2026-12-18)

Employee V1 pane 2 now uses the same session APIs and canonical patrol domain as Employee V2 and the Admin/Superadmin console. It loads the employee's assignment/shift-filtered route, supports start and scan, shows ordered checkpoint state, multi-round progress, SLA timer, GPS accuracy/distance and Leaflet route map, and submits route policy requirements including selfie and GPS. QR camera scanning and Web NFC are used where the browser supports them; manual scanner/UID input remains available. Browser V1 is online-only; native Android remains the offline-capable Priority 1 client.

Employee V1 can download its employee-scoped CSV scan report and, when `patrol.guard_tour_setup` permits, submit and review route/checkpoint setup requests. The Admin/Superadmin Guard Tour console receives those requests for approval and monitors V1/V2/Android activity from the same `patrol_tours` and `patrol_scans` records. Setup route requests include rounds-per-shift, interval, SLA, scan method, GPS/selfie policy, radius, and checkpoint coordinates. Site scope, approval, route/shift eligibility, scan proof, and validation stay server-authoritative.

## Canonical Behavior & Recent Verified Updates (2026-12-18)

- **Admin UI & Shared Project Scope**:
  - `/dashboard/admin/guard-tour` and `/dashboard/admin/patroli-ops` use the Executive Cockpit UI and mount the shared project scope filter (`_project_scope_filter.html` + `global_project_filter.js`) at the top without duplicate client/site selectors.
- **Employee Capability -> Employee Dashboards & Mobile Bootstrap**:
  - Explicit Admin Employee Capability settings (`patrol.guard_tour`, `patrol.guard_tour_setup`, `patrol.ops` saved with `setting_id != None` and `setting_source_type == None`) are authoritative immediately on Employee Dashboard V1/V2 (`capabilities`, `nav`, `facilities`, direct-entry page guards, and `/api/patrol/*`, `/api/patrol_ops/*` returning `409 CAPABILITY_DISABLED` when OFF) without requiring tenant cutover first.
  - `/api/v1/mobile/bootstrap` exposes `patrol.guard_tour` and `patrol.ops` (with underscore aliases) in `authorization.capabilities`.
- **Guard Tour & Patroli Ops V2 End-to-End Persistence**:
  - `guardtur` Start Patrol binding is scoped to Guard Tour (`G`), `submitPatrolScan` normalizes `gps` mode to `qr`, and `area_checks` + `note` persist in `patrol_scans` (`checklist_json`, `note`) and surface in `/api/patrol/status` alongside `progress.pending` and `progress.missed`.
  - Handover (`area_condition`, `pending_issue`, equipment checklist + `Submit Checklist`), Gate Log (`gate_in`, `gate_out`, `gate_verified`, `visitor_name`), Incident (`location`, `incident_progress`), and Evidence Gallery (`photo_count`, `video_count`, `document_count`, supporting image/video/PDF uploads when `event_type="evidence"`) use real database metrics and live-update via `/api/patrol_ops/timeline` (`summary`).
- **Guard Tour Native Android & Overnight Shift Support (Priority 1)**:
  - Menambahkan endpoint Bearer JWT native Android di [`services/mobile_guard_tour.py`](file:///d:/Github/hris-saas-1/services/mobile_guard_tour.py): `GET /api/v1/mobile/patrol/status` (manifest offline rute/checkpoint lengkap), `POST /api/v1/mobile/patrol/start`, `POST /api/v1/mobile/patrol/scan` (JSON + `selfie_base64` / multipart), dan `POST /api/v1/mobile/patrol/sync` (batch sinkronisasi offline berurutan berdasarkan `device_timestamp` dengan `MobileIdempotencyService`).
  - Memperbaiki kontinuitas shift malam lintas tengah malam melalui `_guard_tour_business_date`, dukungan anti-spoofing `is_mock_location` + timestamp perangkat untuk perhitungan `interval_seconds`/`impossible_jump` offline pada domain bersama (`_guard_tour_start_for_user`, `_guard_tour_scan_for_user`).
- **Guard Tour Multi-Ronde, SLA Auto-Close, Alert Supervisor, & Real Selfie Validation (Priority 2)**:
  - **Multi-Ronde dalam 1 Shift & SLA Window**: Menambahkan kolom `rounds_per_shift`, `round_interval_minutes`, `sla_window_minutes` pada `patrol_routes` serta `round_no`, `due_at`, `missed_alerted_at` pada `patrol_tours`. Default tetap `rounds_per_shift=1` untuk kompatibilitas mundur, sementara rute dengan `rounds_per_shift > 1` mendukung beberapa ronde dalam 1 shift dengan validasi cooldown `ROUND_COOLDOWN` dan status `rounds` terstruktur pada `/api/patrol/status`, `/api/v1/mobile/patrol/status`, `/api/admin/guard_tour/setup/route`, `/api/client/patrol/route`, Admin UI, serta Employee Dashboard V2.
  - **Auto-Close Abandoned/Overdue Tours & Alert Missed Checkpoint**: Helper `_sweep_overdue_and_missed_patrol_tours` dan `_notify_guard_tour_missed_alert` menutup ronde `ongoing` yang melewati `due_at` (`sla_window_expired`), ditinggalkan lintas shift (`abandoned_shift_expired`), atau belum selesai saat check-out (`_close_open_patrol_tours_on_checkout`), mengirim notifikasi scoped site ke supervisor/admin/superadmin secara idempoten (`missed_alerted_at`) serta mencatat audit event `PATROL_MISSED_CHECKPOINT_ALERT`. Kontinuitas shift malam aktif (P1) tetap dipertahankan.
  - **Real `require_selfie` Enforcement (Tanpa Override Paksa QR)**: Menghapus pemaksaan `require_selfie = True/1` pada mode `qr` di Admin/Client/request approval/security flags, menegakkan validasi nyata `selfie_valid = (not selfie_required) or bool(selfie_path)` (`400 SELFIE_MISSING`) di `_guard_tour_scan_for_user`, serta memperbaiki fallback `min_scan_interval_seconds = 0` agar nilai eksplisit `0` tetap dihormati.
- **Guard Tour Admin CRUD, Domain Separation, NFC Bind, QR PDF, & Dynamic Limit (Priority 3)**:
  - **Pemisahan Domain Setup Request**: Menambahkan tabel khusus `guard_tour_setup_requests` sehingga `POST /api/employee/guard_tour/setup/request` tidak lagi menulis ke `leave_requests`, `/api/admin/guard_tour/permissions` hanya menampilkan pengajuan setup Guard Tour (termasuk kompatibilitas baca baris legacy `leave_type='guard_tour_setup'`), dan approval/penolakan ditangani oleh `POST /api/admin/guard_tour/setup/requests/<id>/decision`.
  - **CRUD Penuh Admin & Shift Selector**: Menambahkan `POST /api/admin/guard_tour/setup/routes/<id>/update`, `/delete`, `POST /api/admin/guard_tour/setup/checkpoints/<id>/update`, `/delete`, `/reorder`, serta selector `shift_id` (`_patrol_site_shifts`) di UI `admin_guard_tour.html`.
  - **Binding UID NFC Fisik & Cetak Massal QR PDF**: Menambahkan `POST /api/admin/guard_tour/setup/checkpoints/<id>/bind-nfc` dan `POST /api/v1/mobile/patrol/checkpoints/<id>/bind-nfc` (Bearer JWT Admin/Supervisor) dengan validasi keunikan UID, serta generator stiker QR A4 PDF via `GET /api/admin/guard_tour/routes/<id>/qr-pdf` dan `GET /api/client/patrol/routes/<id>/qr-pdf`.
  - **Limit Checkpoint Dinamis**: `_patrol_checkpoint_limit_for_site` menyesuaikan batas titik berdasarkan paket tenant (`30` default/basic, `60` Pro+, `120` Enterprise).
- **Guard Tour Real GPS Map, Akurasi/Radius Ketat, Live Timer, Export CSV, & Granular Setup Gate (Priority 4)**:
  - **Akurasi & Radius Ketat**: `PATROL_DEFAULT_CHECKPOINT_RADIUS_METERS` diperketat dari `35m` menjadi `15m` (rentang clamp `5–50m`), dan `_guard_tour_scan_for_user` menolak fix GPS kasar dengan akurasi `> 35m` (`PATROL_MAX_GPS_ACCURACY_METERS = 35.0`). `admin_guard_tour.html` menyesuaikan `computedRadiusFromAccuracy` ke `10–35m` (default `15m`).
  - **Peta Real Leaflet + Live Geolocation**: [`static/js/employee_v2_patrol_map.js`](file:///d:/Github/hris-saas-1/static/js/employee_v2_patrol_map.js) dan peta pada `admin_guard_tour.html` merender seluruh checkpoint pada koordinat `(latitude, longitude)` aktual lengkap dengan lingkaran radius geofence, polyline urutan rute, `watchPosition` presisi tinggi, jarak langsung ke checkpoint berikutnya, serta fallback SVG bila offline.
  - **Live Timer, Riwayat Scan, Export CSV Employee, & Permission Granular**: Menambahkan live elapsed/SLA timer (`[data-v2-patrol-live-timer]`), `recent_scans` pada `/api/patrol/status`, endpoint `GET /api/patrol/report/export` (CSV scoped per employee) pada `guardtur_report`, serta dukungan capability `patrol.guard_tour_setup` untuk mengontrol izin pengajuan setup dari Employee V2.
- **Automated Verification**:
  - `tests/test_guard_tour_p4.py`, `tests/test_guard_tour_p3.py`, `tests/test_guard_tour_p2.py`, `tests/test_mobile_guard_tour_p1.py`, `tests/test_patrol_capability_v2_sync.py`, `tests/test_employee_v2_policy_freeze_audit.py`, `tests/test_employee_dashboard_v2.py` (selected patrol/guardtur/final hardening), and `tests/test_hris_flow_integrity.py`.

