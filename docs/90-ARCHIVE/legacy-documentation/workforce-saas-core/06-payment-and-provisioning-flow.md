---
title: "Payment And Provisioning Flow"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Payment And Provisioning Flow

## Ringkasan

Payment And Provisioning Flow menjelaskan bagaimana Tenant Organization dibuat dan diaktifkan dalam Workforce Operations Enterprise SaaS Platform.

Target platform adalah hybrid provisioning:

- Automated provisioning via payment gateway webhook.
- Manual provisioning via Platform Owner.

Model hybrid penting karena HRIS GMI harus dapat melayani self-service SaaS dan kontrak enterprise/custom.

## Automated Provisioning

Automated provisioning dipakai untuk package/bundle yang dapat dibeli langsung, misalnya Basic trial, HRIS Pro, dan HRIS Pro + Pro Plus Bundle.

Flow:

```txt
Checkout
-> Payment Gateway
-> Webhook Verification
-> Subscription Activated
-> Tenant Provisioned
-> Module Access Enabled
-> API Key Generated when package/add-on policy allows it
```

### Checkout

Calon tenant memilih:

- Organization type
- Subscription Package
- Add-on optional
- Billing period
- Jumlah employee atau usage tier jika berlaku

### Payment Gateway

Payment gateway memproses pembayaran atau trial activation.

Data payment tidak boleh menjadi satu-satunya sumber kebenaran sampai webhook terverifikasi.

### Webhook Verification

Webhook harus diverifikasi:

- Signature valid.
- Event belum pernah diproses.
- Amount/package sesuai.
- Tenant provisioning request valid.

### Subscription Activated

Subscription dibuat atau diperbarui dengan status sesuai hasil payment.

### Tenant Provisioned

Sistem membuat tenant dan konfigurasi awal:

- Tenant profile
- Tenant settings
- Default role
- Default admin
- Default branch/site jika diperlukan
- Package/module access

### API Key Generated

API key dibuat otomatis hanya jika package/add-on dan policy mengizinkan.

Tenant trial dari public request tidak menerima starter API key. API key diberikan setelah payment/subscription activation dan API Access efektif.

### Module Access Enabled

Module access diaktifkan berdasarkan subscription package dan add-on.

## Manual Provisioning

Manual provisioning dilakukan oleh Platform Owner.

Dipakai untuk:

- Enterprise onboarding.
- Negotiated contract.
- Custom setup.
- Dedicated integration.
- Payment offline.
- Migration dari client lama.

Manual provisioning tetap harus menghasilkan data yang sama dengan automated provisioning:

- Tenant Organization
- Subscription Package
- Module access
- Add-on
- API key jika perlu
- Audit log

## Subscription Status

### trial

Tenant sedang dalam masa trial.

Aturan:

- Biasanya berlaku untuk Basic.
- Public tenant request memakai default 30 hari.
- Module dan quota dibatasi.
- Payment belum wajib.

### active

Subscription aktif dan tenant dapat memakai module sesuai package/add-on.

### past_due

Pembayaran tertunda atau gagal.

Aturan:

- Masuk grace period jika policy mengizinkan.
- Fitur kritis dapat tetap aktif sementara.
- Fitur enterprise seperti API/export besar dapat dibatasi.

### suspended

Tenant ditangguhkan sementara.

Aturan:

- Login admin mungkin masih boleh untuk billing.
- Employee operation dapat dibatasi sesuai policy.
- API key harus suspend.

### expired

Subscription sudah melewati masa berlaku dan tidak diperpanjang.

Aturan:

- Module berbayar tidak aktif.
- Data tetap disimpan sesuai retention policy.

### cancelled

Subscription dibatalkan.

Aturan:

- Renewal dihentikan.
- Access mengikuti tanggal akhir kontrak atau kebijakan cancellation.
- Export data dapat disediakan sesuai kontrak.

## Grace Period

Grace period adalah masa toleransi setelah payment gagal atau subscription past_due.

Tujuan:

- Mencegah operasional lapangan berhenti mendadak.
- Memberi waktu tenant menyelesaikan pembayaran.
- Tetap menjaga kontrol billing dan risiko abuse.

Kebijakan yang perlu diputuskan:

- Durasi grace period per package.
- Module apa yang tetap aktif.
- Apakah API key tetap aktif atau dibatasi.
- Apakah export/report besar diblokir.
- Notifikasi kepada Tenant Owner.

## Audit Event Wajib

Event provisioning dan billing yang harus dicatat:

- Tenant created.
- Subscription activated.
- Subscription status changed.
- Package changed.
- Add-on activated/deactivated.
- API key generated/rotated/revoked/suspended.
- Manual provisioning by Platform Owner.
- Payment webhook accepted/rejected.

## Catatan Untuk HRIS GMI

Owner toggle lama dapat tetap dipakai untuk manual provisioning mode, tetapi alur baru harus mendokumentasikan alasan aktivasi:

- Package apa yang diberikan.
- Add-on apa yang dibuka.
- Siapa Platform Owner yang melakukan.
- Berlaku sampai kapan.
- Apakah terkait kontrak custom.

## Implementasi Phase 4

Phase 4 belum menghubungkan payment gateway, tetapi sudah menyiapkan subscription lifecycle yang akan dipakai Phase 5:

```txt
Manual/Payment Source
-> _activate_tenant_subscription
-> subscriptions
-> subscription_addons
-> tenant_modules
```

Lifecycle helper awal:

- Aktivasi subscription tenant.
- Update status subscription.
- Update add-on subscription.
- Sinkronisasi module efektif tenant.
- Backfill default tenant existing ke subscription `HRIS_PRO` aktif.

Field yang disiapkan untuk payment gateway:

- `billing_plan_key`
- `current_period_start`
- `current_period_end`
- `grace_until`
- `cancel_at_period_end`
- `cancelled_at`
- `source`
- `metadata_json`

Phase 5 masih perlu menambahkan:

- Webhook verification.
- Idempotency event payment.
- Invoice/payment record.
- Auto activation berdasarkan event pembayaran.
- Auto API key generation setelah module API Access efektif.

## Implementasi Phase 5

Phase 5 menambahkan payment gateway foundation berbasis webhook generic:

```txt
Payment Gateway
-> /api/payment/webhook
-> HMAC Signature Verification
-> Idempotency Event Record
-> Subscription Activation / Status Update
-> Invoice Lifecycle
-> Optional API Key Generation
```

Endpoint awal:

- `POST /api/payment/webhook`

Header signature:

- `X-Payment-Signature`

Signature dihitung dengan HMAC SHA-256 dari raw request body memakai environment variable:

- `PAYMENT_WEBHOOK_SECRET`

Event awal:

- `checkout.completed`
- `payment.succeeded`
- `payment.failed`
- `subscription.cancelled`

Tabel ledger Phase 5:

- `payment_webhook_events`
- `invoices`
- `tenant_api_keys`

Aturan:

- Event wajib punya `event_id` dan `type`.
- Event duplicate tidak diproses ulang.
- Signature invalid dicatat sebagai `rejected`.
- `payment.succeeded` dan `checkout.completed` mengaktifkan subscription tenant.
- `payment.failed` mengubah subscription menjadi `past_due` dengan `grace_until`.
- `subscription.cancelled` mengubah subscription menjadi `cancelled`.
- Invoice disimpan sebagai `paid`, `past_due`, atau `void` sesuai event.
- API key otomatis dibuat hanya jika payload meminta `auto_generate_api_key` dan module API Access efektif.

Catatan:

- Integrasi vendor spesifik seperti Midtrans, Xendit, atau Stripe belum dibuat.
- Endpoint generic ini menjadi adapter boundary untuk Phase 5 agar vendor payload dapat dipetakan ke format internal tanpa mengubah subscription engine.
