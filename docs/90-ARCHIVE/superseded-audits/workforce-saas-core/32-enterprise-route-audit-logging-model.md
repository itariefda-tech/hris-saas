---
title: "Enterprise Route Audit Logging Model"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Enterprise Route Audit Logging Model

## Tujuan

Route sensitif Workforce Operations Enterprise SaaS Platform wajib meninggalkan audit trail yang tenant-aware, actor-aware, dan cukup untuk investigasi insiden.

## Event Sensitif

| Event | Kapan dicatat |
| --- | --- |
| `payroll_access` | Payroll list/detail/export dibuka |
| `payroll_update` | Payroll dibuat, diubah, disetujui, atau profile payroll diubah |
| `employee_create` | Employee baru dibuat |
| `employee_update` | Employee diubah |
| `employee_delete` | Employee dihapus/nonaktif |
| `attendance_approval` | Manual attendance disetujui/ditolak |
| `attendance_correction` | Manual attendance correction/request dibuat |
| `guard_tour_setup_change` | Route/checkpoint/reset Guard Tour berubah |
| `subscription_change` | Subscription/package/add-on berubah |
| `api_key_change` | API key dibuat/revoke/rotate |
| `security_config_change` | AI/security/audit configuration atau run sensitif berubah |

## Field Audit

| Field | Sumber |
| --- | --- |
| `tenant_id` | Actor tenant atau target tenant |
| `actor_user_id` | User login |
| `actor_role` | Role login |
| `target_resource` | Resource sensitif yang disentuh |
| `action` | Nama action/event |
| `before_state` | Snapshot sebelum perubahan jika ada |
| `after_state` | Snapshot sesudah perubahan jika ada |
| `ip_address` | Request context |
| `user_agent` | Request context |
| `created_at` | Server timestamp |

## Implementation Foundation

Phase 12 menambahkan `_audit_sensitive_route_event(...)` sebagai wrapper additive di atas `_log_audit_event(...)`. Wrapper ini menulis ke `audit_logs` existing dan mengisi `details_json`, `before_json`, `after_json`, `ip_address`, dan `user_agent` jika kolom tersedia.

Phase 13 memperluas wrapper dengan `severity`, `event_name`, dan `target_id` di `details_json`, lalu mulai memakai taxonomy untuk employee create/update/delete, report export, AI access, subscription blocked action, dan API key blocked action.

## Gap

- Semua route sensitif belum lengkap memakai event taxonomy ini.
- Employee create/update/delete form legacy sudah mulai memakai taxonomy Phase 13; remaining gap adalah audit penuh untuk semua admin blueprint mutasi.
- Subscription/API key management global perlu audit event khusus saat flow production sudah dipilih.
