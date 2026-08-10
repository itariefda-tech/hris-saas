---
title: "Data Model Impact"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Data Model Impact

## Scope Dokumen

Dokumen ini tidak membuat migration.

Dokumen ini hanya merancang dampak data model yang dibutuhkan untuk transformasi HRIS GMI menjadi Workforce Operations Enterprise SaaS Platform.

Tidak ada perubahan database yang dilakukan dari dokumen ini.

## Konsep/Tabel Yang Dibutuhkan

### tenants

Mewakili Tenant Organization.

Kebutuhan field konseptual:

- tenant identity
- organization type
- status
- owner user
- billing identity
- created_at

### tenant_settings

Menyimpan konfigurasi tenant.

Contoh:

- timezone
- locale
- attendance policy default
- payroll policy default
- API policy
- module preferences

### branches

Mewakili cabang tenant atau Client Organization.

Dipakai untuk:

- Multi branch company.
- Branch reporting.
- Branch Admin scope.
- Branch policy.

### projects

Mewakili kontrak, pekerjaan, atau unit layanan.

Penting untuk:

- Outsourcing.
- Security operation.
- Manpower project.
- Project Manager scope.

### sites

Mewakili unit kerja operasional.

Existing `sites` tetap penting dan harus menjadi basis:

- Attendance radius.
- Assignment.
- Policy site.
- Guard Tour.
- Site Supervisor scope.

### subscriptions

Menyimpan subscription tenant.

Kebutuhan:

- tenant
- package
- status
- period
- grace period
- renewal/cancel info

Implementasi Phase 4:

- `tenant_id`
- `package_key`
- `status`
- `billing_plan_key`
- `current_period_start`
- `current_period_end`
- `grace_until`
- `cancel_at_period_end`
- `cancelled_at`
- `source`
- `metadata_json`
- `is_current`
- timestamp create/update

### subscription_packages

Master package.

Package awal:

- Basic
- HRIS Pro
- HRIS Pro + Pro Plus Bundle (`HRIS_PRO_PLUS` compatibility key)
- HRIS Enterprise

Implementasi Phase 4:

- `package_key`
- `name`
- `description`
- `module_keys_json`
- `is_active`
- timestamp create/update

### billing_plans

Master billing plan package.

Implementasi Phase 4:

- `plan_key`
- `package_key`
- `billing_interval`
- `currency`
- `amount`
- `trial_days`
- `is_active`
- timestamp create/update

Amount masih placeholder sampai pricing dan payment gateway diputuskan.

### subscription_addons

Menyimpan add-on aktif per subscription.

Implementasi Phase 4:

- `subscription_id`
- `tenant_id`
- `addon_key`
- `status`
- `activated_at`
- `deactivated_at`
- `source`
- `metadata_json`
- timestamp create/update

### tenant_modules

Menyimpan module access efektif per tenant.

Sumber module:

- Package
- Add-on
- Manual provisioning
- Legacy owner toggle fallback

### api_keys

Menyimpan API credential.

Aturan:

- Token plaintext tidak disimpan.
- Hash token wajib.
- Label, prefix, created_at, last_used_at, revoked_at, suspended_at perlu tersedia.

Implementasi Phase 5:

- `tenant_api_keys` dibuat sebagai credential tenant-level awal.
- `api_client_tokens` existing tetap dipakai sebagai kompatibilitas jika payment payload membawa `client_id`.
- Scope tenant-level disimpan sebagai `scopes_json`.

### payment_webhook_events

Menyimpan event payment gateway untuk verifikasi dan idempotency.

Implementasi Phase 5:

- `gateway`
- `event_id`
- `event_type`
- `signature_valid`
- `processing_status`
- `payload_json`
- `error_message`
- `processed_at`
- timestamp create/update

### invoices

Menyimpan lifecycle invoice awal.

Implementasi Phase 5:

- `tenant_id`
- `subscription_id`
- `external_invoice_id`
- `status`
- `currency`
- `amount_due`
- `amount_paid`
- `due_date`
- `paid_at`
- `period_start`
- `period_end`
- `metadata_json`
- timestamp create/update

### api_key_scopes

Menyimpan scope API key.

Scope awal:

- attendance
- employee
- payroll
- reporting
- guard_tour

Implementasi Phase 6:

- Scope tenant API key disimpan di `tenant_api_keys.scopes_json`.
- Tabel scope terpisah belum dibuat agar tetap additive dan ringan di SQLite.

### tenant_api_usage_logs

Menyimpan usage log API tenant-level.

Implementasi Phase 6:

- `tenant_id`
- `api_key_id`
- `client_id`
- `endpoint`
- `http_method`
- `status_code`
- `scope`
- `error_reason`
- `ip_address`
- `user_agent`
- `created_at`

### tenant_webhook_endpoints

Menyimpan webhook outbound tenant.

Implementasi Phase 6:

- `tenant_id`
- `name`
- `target_url`
- `event_types_json`
- `secret_hash`
- `status`
- `created_at`
- `updated_at`
- `last_delivered_at`
- `revoked_at`

### tenant_integrations

Menyimpan registry integrasi tenant.

Implementasi Phase 6:

- `tenant_id`
- `integration_key`
- `name`
- `provider`
- `status`
- `config_json`
- `created_at`
- `updated_at`

### tenant_role_policies

Menyimpan overlay permission role per tenant.

Implementasi Phase 7:

- `tenant_id`
- `role_key`
- `permissions_json`
- `scope_type`
- `is_active`
- timestamp create/update

### user_sessions

Menyimpan registry sesi user untuk device/session management.

Implementasi Phase 7:

- `user_id`
- `tenant_id`
- `session_fingerprint`
- `ip_address`
- `user_agent`
- `device_label`
- `status`
- `created_at`
- `last_seen_at`
- `revoked_at`

### sensitive_documents

Menyimpan metadata dokumen sensitif tenant.

Implementasi Phase 7:

- `tenant_id`
- `owner_user_id`
- `employee_email`
- `document_type`
- `title`
- `storage_path`
- `content_hash`
- `classification`
- `access_policy_json`
- timestamp create/update
- `revoked_at`

### security_retention_runs

Menyimpan hasil evaluasi retention policy.

Implementasi Phase 7:

- `tenant_id`
- `data_type`
- `action`
- `eligible_count`
- `status`
- `details_json`
- `created_at`

### login_monitoring_snapshots

Menyimpan snapshot monitoring login.

Implementasi Phase 7:

- `tenant_id`
- `identifier`
- `ip_address`
- `window_start`
- `window_end`
- `failed_count`
- `success_count`
- `risk_level`
- `payload_json`
- `created_at`

### operational_metric_snapshots

Menyimpan snapshot monitoring operasional tenant.

Implementasi Phase 8:

- `tenant_id`
- `snapshot_type`
- `period_start`
- `period_end`
- `active_clients`
- `active_sites`
- `active_assignments`
- `attendance_rate`
- `late_count`
- `absent_count`
- `open_patrol_events`
- `critical_patrol_events`
- `active_patrol_tours`
- `payload_json`
- timestamp create/update

Catatan Phase 9.1:

- `security_failed_logins` saat ini disimpan di `payload_json`, bukan kolom dedicated.
- Jika query/reporting membutuhkan kolom dedicated, buat migration terpisah untuk menambah kolom dan backfill dari `payload_json`.

### patrol_analytics_snapshots

Menyimpan snapshot analytics Guard Tour / patrol tenant.

Implementasi Phase 8:

- `tenant_id`
- `period_start`
- `period_end`
- `total_tours`
- `completed_tours`
- `incomplete_tours`
- `total_scans`
- `valid_scans`
- `missed_checkpoints`
- `completion_rate`
- `payload_json`
- timestamp create/update

### workforce_intelligence_snapshots

Menyimpan snapshot workforce intelligence tenant.

Implementasi Phase 8:

- `tenant_id`
- `period_start`
- `period_end`
- `risk_level`
- `workforce_score`
- `attendance_score`
- `patrol_score`
- `incident_score`
- `insights_json`
- `recommendations_json`
- timestamp create/update

### platform_background_jobs

Menyimpan queue job platform untuk proses background.

Implementasi Phase 9:

- `job_type`
- `tenant_id`
- `status`
- `priority`
- `scheduled_for`
- `started_at`
- `completed_at`
- `attempts`
- `max_attempts`
- `payload_json`
- `result_json`
- `error_message`
- timestamp create/update

### platform_health_snapshots

Menyimpan snapshot health platform.

Implementasi Phase 9:

- `status`
- `database_driver`
- `database_path`
- `sqlite_wal_enabled`
- `tenant_count`
- `active_subscription_count`
- `pending_job_count`
- `failed_job_count`
- `last_backup_at`
- `details_json`
- `created_at`

### platform_scaling_readiness_checks

Menyimpan hasil readiness check untuk scaling dan PostgreSQL cutover.

Implementasi Phase 9:

- `database_driver`
- `target_database`
- `status`
- `passed_count`
- `warning_count`
- `blocker_count`
- `checks_json`
- `created_at`

### disaster_recovery_runs

Menyimpan metadata disaster recovery run.

Implementasi Phase 9:

- `run_type`
- `status`
- `backup_path`
- `backup_size_bytes`
- `started_at`
- `completed_at`
- `details_json`
- `error_message`
- `created_at`

### audit_logs

Menyimpan audit event enterprise.

Existing `audit_logs` sudah relevan dan perlu diperluas secara tenant-aware.

Event penting:

- Subscription change.
- Module activation.
- API key lifecycle.
- Tenant provisioning.
- Attendance review.
- Payroll approval.
- Permission change.

## Mapping Dari Data Existing

### clients

Kemungkinan mapping:

1. Untuk single branch/multi branch company, `clients` existing dapat menjadi tenant awal.
2. Untuk outsourcing/security/manpower, `clients` existing lebih tepat menjadi Client Organization di bawah tenant.

Gap keputusan:

- Apakah satu database existing saat ini merepresentasikan satu tenant outsourcing?
- Atau setiap row `clients` akan menjadi tenant saat migrasi SaaS?

Keputusan ini wajib dibuat sebelum migration.

### sites

Mapping target:

- Tetap menjadi Site.
- Perlu relasi tenant.
- Perlu relasi branch/project jika organization type enterprise.
- Tetap menjadi basis attendance radius, policy, assignment, dan guard tour.

### users

Mapping target:

- User harus punya tenant scope.
- User dapat memiliki role platform atau tenant.
- User tenant harus dibatasi oleh branch/client/project/site/self scope.

Existing role perlu dipetakan ke role enterprise baru.

### employees

Mapping target:

- Employee menjadi Workforce Employee.
- Employee harus terkait tenant.
- Untuk outsourcing/security, employee ditempatkan melalui assignments ke Client Organization/branch/project/site.
- Untuk regular company, employee berada langsung di tenant/branch/site.

### assignments

Mapping target:

- Assignment tetap menjadi penempatan employee.
- Perlu menjadi tenant-aware.
- Perlu dapat menunjuk branch, project, site, dan client organization.
- Attendance eligibility harus membaca assignment aktif.

## Existing Enterprise Tables Yang Relevan

Dari ERD lama, konsep berikut sudah sejalan:

- `client_packages`
- `client_addons`
- `client_contracts`
- `billing_configs`
- `roles`
- `permissions`
- `role_permission_map`
- `user_scopes`
- `audit_logs`
- `retention_policies`
- `login_attempts`

Model SaaS baru dapat mengambil pelajaran dari tabel tersebut, tetapi perlu memutuskan apakah prefix `client_` akan dipertahankan atau diganti ke `tenant_`.

## Prinsip Desain Data

- Semua tabel operasional harus tenant-aware.
- Data attendance, payroll, leave, patrol, dan reporting tidak boleh lintas tenant.
- Existing `site` tetap menjadi konsep utama operasional.
- Soft delete dan audit trail harus dipertahankan untuk data enterprise.
- Migration harus additive dan bertahap.
- SQLite existing harus tetap aman sampai keputusan PostgreSQL dibuat.

## Pertanyaan Keputusan Sebelum Migration

- Apakah `clients` akan berubah menjadi `tenants` atau `client_organizations`?
- Apakah tenant pertama adalah perusahaan operator HRIS GMI existing?
- Bagaimana memigrasikan client lama yang sudah punya site, employee, dan assignment?
- Apakah branch wajib untuk semua tenant atau hanya multi branch?
- Apakah project wajib untuk enterprise outsourcing?
- Apakah API key scope melekat pada tenant atau client organization?
- Apakah package lama `client_packages` akan diganti atau dipetakan ke `subscriptions`?
