---
title: "API Key Subscription Model"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# API Key Subscription Model

## Ringkasan

API Key Subscription Model mendefinisikan bagaimana tenant atau Client Organization dapat mengakses data HRIS GMI melalui API secara aman, terukur, dan sesuai Subscription Package.

API key harus dilihat sebagai bagian dari subscription dan module access, bukan token bebas.

## Konsep Subscriber Berbasis API Key

Subscriber berbasis API key adalah tenant, client, atau integrasi eksternal yang diberi credential untuk mengakses endpoint tertentu.

Contoh integrasi:

- Sistem payroll eksternal menarik attendance.
- ERP mengambil employee master.
- Client security menarik patrol/guard tour logs.
- Dashboard BI mengambil reporting data.

API key harus membawa informasi:

- Tenant
- Optional Client Organization
- Package/add-on eligibility
- Scope module
- Status aktif/suspend/revoked
- Rate limit
- Usage log

## Cara API Key Dibuat

### Otomatis Setelah Payment Success

Flow otomatis:

```txt
Payment Success
-> Subscription Activated
-> Tenant Provisioned
-> API Access Checked
-> API Key Generated
```

API key otomatis hanya dibuat jika:

- Subscription valid.
- Package atau add-on mengizinkan API Access.
- Tenant provisioning berhasil.
- Policy tenant mengizinkan auto-generation.

### Manual Oleh Platform Owner

Manual provisioning dipakai untuk:

- Enterprise/custom contract.
- Integrasi yang perlu review keamanan.
- Tenant pilot.
- Migrasi dari kontrak lama.
- Kasus payment offline atau negotiated billing.

Manual generation harus:

- Diaudit.
- Memiliki label credential.
- Memiliki scope eksplisit.
- Memiliki expiry atau review period jika diperlukan.

## API Key Lifecycle

### Generate

Membuat API key baru.

Aturan:

- Plaintext token hanya tampil sekali.
- Token disimpan sebagai hash.
- Token memiliki prefix/masked display untuk UI.
- Event generate masuk audit log.

### Activate

Mengaktifkan API key untuk dipakai.

Aktivasi bergantung pada:

- Subscription active/trial valid.
- API Access module aktif.
- Scope sudah ditentukan.
- Rate limit tersedia.

### Rotate

Mengganti API key tanpa memutus integrasi mendadak.

Pola aman:

- Generate key baru.
- Integrasi eksternal pindah ke key baru.
- Key lama diberi masa overlap terbatas.
- Key lama kemudian di-revoke.

### Revoke

Mencabut API key secara permanen atau sampai dibuat key baru.

Dipakai saat:

- Token bocor.
- Integrasi dihentikan.
- Client tidak lagi berhak mengakses API.
- Security incident.

### Suspend

Menonaktifkan sementara API key tanpa menghapus credential.

Dipakai saat:

- Subscription past_due.
- Tenant suspended.
- Rate limit abuse.
- Investigasi keamanan.

## API Key Scope

Scope awal:

- `attendance`
- `employee`
- `payroll`
- `reporting`
- `guard_tour`

### Attendance Scope

Mengizinkan akses data attendance dalam tenant/client/site yang diizinkan.

Contoh data:

- Check-in/check-out
- Attendance summary
- Manual attendance status
- Forensic/risk field jika package mengizinkan

### Employee Scope

Mengizinkan akses employee master sesuai tenant/client/branch/site scope.

### Payroll Scope

Mengizinkan akses payroll data dengan kontrol lebih ketat.

Payroll scope harus dipisahkan dari attendance karena sensitivitas data lebih tinggi.

### Reporting Scope

Mengizinkan akses report teragregasi.

Advanced report dan export besar tetap harus tunduk pada package, add-on, dan limit.

### Guard Tour Scope

Mengizinkan akses patrol, checkpoint, dan guard tour analytics.

Scope ini hanya boleh efektif jika Guard Tour module aktif.

## Usage Log

Setiap request API penting harus mencatat:

- Tenant ID
- Client Organization ID jika ada
- API key ID atau token label
- Endpoint
- Method
- Status code
- Timestamp
- IP address
- User agent
- Scope yang dipakai
- Error reason untuk request ditolak

Plaintext token tidak boleh dicatat.

## Rate Limit

Rate limit harus dapat diterapkan pada:

- API key
- Tenant
- Client Organization
- Endpoint group
- Time window harian/bulanan

Contoh limit awal:

- Basic: tidak ada API Access.
- HRIS Pro: API optional dengan limit rendah jika diizinkan.
- HRIS Pro + Pro Plus Bundle: limit menengah jika policy API mengizinkan.
- HRIS Enterprise: limit berdasarkan kontrak.

## Hubungan Dengan Existing API Access

Dokumen lama mencatat API Access sudah pernah diarahkan ke:

- Owner/global toggle sebagai master availability.
- Aktivasi nyata per client dari settings subscription.
- Token disimpan hash.
- Generate/revoke token dari UI.
- Endpoint `/api/v1/attendance` diproteksi token, add-on, scope, usage log, dan rate limit dasar.

Model baru mempertahankan prinsip tersebut, tetapi menaikkannya menjadi bagian resmi dari Subscription Package, Module Access Control, dan API Key Management.

## Implementasi Phase 5

Phase 5 menambahkan auto API key generation setelah payment activation.

Aturan implementasi awal:

- Auto generation hanya berjalan jika payment payload mengirim `auto_generate_api_key`.
- Subscription harus valid dan module API Access harus efektif melalui `tenant_modules`.
- Token plaintext hanya dikembalikan pada response webhook processing internal dan tidak disimpan.
- Token hash disimpan di `tenant_api_keys`.
- Jika ada `client_id`, sistem juga membuat kompatibilitas token di `api_client_tokens` existing.

Tabel baru:

- `tenant_api_keys`

Field awal:

- `tenant_id`
- `client_id`
- `label`
- `token_hash`
- `token_prefix`
- `scopes_json`
- `status`
- `source`
- timestamp lifecycle

Catatan:

- Phase 5 belum membuat UI/API key management penuh.
- Rotation, revoke tenant-level, scope enforcement tenant-level, dan usage logging tenant-level tetap masuk Phase 6 API Platform.

## Implementasi Phase 6

Phase 6 menambahkan API Platform foundation tenant-level.

API key management:

- Generate tenant API key.
- Lookup by token hash.
- Scope validation.
- Rotate key.
- Revoke key.
- Suspend key.
- List key tanpa mengekspos hash.

Usage logging:

- `tenant_api_usage_logs` mencatat tenant, API key, client optional, endpoint, method, status code, scope, error reason, IP, user agent, dan timestamp.

Rate limiting:

- Rate limit awal diterapkan harian pada tenant dan API key.
- Limit default awal:
  - Tenant: `5000` request/hari.
  - API key: `1000` request/hari.

Authorization flow awal:

```txt
Token Lookup
-> API Access Module Check
-> Scope Check
-> Rate Limit Check
-> Usage Log
```

Webhook management:

- `tenant_webhook_endpoints` menyimpan target webhook outbound tenant.
- Secret disimpan sebagai hash.
- Status awal: `active`, `paused`, `revoked`.

Integration management:

- `tenant_integrations` menyimpan registry integrasi tenant.
- Status awal: `active`, `paused`, `disabled`.

Catatan:

- Phase 6 belum membuka semua public business-domain API endpoint.
- Existing `/api/v1/attendance` legacy tetap dipertahankan.
- Route/domain API baru harus memakai helper authorization tenant API sebelum membaca data tenant.
