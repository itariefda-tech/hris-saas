---
title: "Package and Tier Refactor Phase 1 Decision Options"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Package and Tier Refactor Phase 1 Decision Options

## Scope

Phase 1 dijalankan sebagai product decision draft. Tidak ada perubahan route, database, UI behavior, helper backend, atau test expectation.

Tujuan Phase 1:

- Memilih arah konsep package/tier sebelum coding besar.
- Memisahkan package, bundle, add-on, dan organization experience.
- Menentukan posisi `HRIS_PRO_PLUS`.
- Menentukan batas awal Pro, Pro Plus Bundle, dan Enterprise.
- Menyiapkan gate keputusan sebelum Phase 2 membuat experience profile.

## Problem Statement

Kerancuan utama bukan hanya nama paket, tetapi tumpang tindih antara:

- Package sebagai hak dasar subscription.
- Bundle sebagai paket komersial tambahan di atas package.
- Add-on sebagai fitur opsional.
- Organization type sebagai bentuk bisnis tenant.
- Dashboard experience sebagai UI yang seharusnya mengikuti kebutuhan organisasi.

Contoh kasus:

- Tenant `single_branch` diarahkan ke `HRIS_PRO`.
- Setelah masuk dashboard, tenant masih melihat Client, Site/Branch, Assignment, dan pola enterprise lain.
- Secara backend relasi default client/site/assignment mungkin tetap dibutuhkan, tetapi secara UX tidak harus tampil sebagai workflow utama.

## Decision Options

### Option A: Tetap 4 Package

Package utama:

- `BASIC`
- `HRIS_PRO`
- `HRIS_PRO_PLUS`
- `HRIS_ENTERPRISE`

Makna:

- Pro Plus tetap menjadi package penuh.
- Multi branch diarahkan langsung ke package `HRIS_PRO_PLUS`.
- Tool Builder harus membedakan fitur bawaan package, add-on, dan manual override.

Kelebihan:

- Pricing page lebih sederhana karena semua terlihat sebagai paket sejajar.
- Kompatibel dengan kode existing.
- Minim perubahan istilah pada database dan subscription package lama.

Risiko:

- Pro Plus tetap terasa kabur karena beberapa fiturnya lebih mirip bundle/add-on.
- Tool Builder tetap harus menjelaskan kenapa Pro Plus adalah package, tetapi beberapa komponennya bisa juga tampil sebagai toggle.
- Sulit membedakan upgrade komersial dengan add-on operasional.

### Option B: 3 Package + Pro Plus Bundle

Package utama:

- `BASIC`
- `HRIS_PRO`
- `HRIS_ENTERPRISE`

Bundle:

- `HRIS_PRO_PLUS` diperlakukan sebagai bundle komersial di atas Pro.

Makna:

- Pro Plus bukan lagi konsep package sejajar dalam bahasa produk.
- Pro Plus menjadi `HRIS_PRO + multi_branch + branch_policy + branch_reporting + advanced_rbac_lite`.
- Database tetap boleh menyimpan `HRIS_PRO_PLUS` untuk compatibility sampai cutover matang.

Kelebihan:

- Lebih selaras dengan arah Tool Builder.
- Lebih jelas bagi user: paket utama sedikit, perluasan kemampuan lewat bundle/add-on.
- Multi branch tidak otomatis disamakan dengan enterprise outsourcing.
- Lebih mudah menjelaskan bahwa Enterprise adalah untuk client/project/site/assignment skala penuh.

Risiko:

- Perlu compatibility layer karena kode existing masih mengenal `HRIS_PRO_PLUS` sebagai package.
- UI harus hati-hati memakai bahasa "bundle" tanpa membuat user merasa paketnya hilang.
- Butuh migration/cutover belakangan jika source of truth ingin benar-benar bersih.

## Recommendation

Rekomendasi kerja: **Option B: 3 Package + Pro Plus Bundle**.

Alasan:

- Masalah yang muncul dari single branch bukan karena Pro terlalu kecil, tetapi karena dashboard belum punya experience profile.
- Pro Plus memang lebih sehat diposisikan sebagai perluasan Pro untuk multi branch, bukan paket utama sejajar.
- Enterprise tetap bisa dijaga sebagai batas jelas untuk outsourcing/workforce/security yang butuh client, project/site, assignment, contract, SLA, audit, dan integrasi.
- Tool Builder sudah bergerak ke arah provisioning/bundle/add-on engine, sehingga Option B lebih natural untuk jangka panjang.

## Proposed Product Language

### Basic

Posisi:

- Starter/trial atau paid-light untuk organisasi kecil yang baru mulai.

Target:

- Trial tenant.
- Company kecil yang hanya perlu employee, attendance, dan report dasar.

Tidak untuk:

- Payroll production penuh.
- Multi branch.
- Client/project/site hierarchy.
- API/integration.
- Guard tour dan advanced operations.

### HRIS Pro

Posisi:

- Paket utama untuk perusahaan internal single branch.

Target:

- HR internal.
- Operasional employee, attendance, leave, payroll, schedule, dan reports.

Dashboard experience:

- Simple company dashboard.
- Tidak menampilkan Client sebagai menu utama.
- Site/branch tidak ditampilkan sebagai struktur enterprise.
- Assignment tidak menjadi top-level workflow.

### Pro Plus Bundle

Posisi:

- Bundle komersial di atas HRIS Pro untuk multi branch.

Target:

- Perusahaan internal dengan beberapa cabang/lokasi kerja.
- Membutuhkan branch policy dan branch-aware reporting.

Isi awal:

- Multi branch.
- Branch policy.
- Branch reporting.
- Advanced RBAC lite.
- Operational monitoring branch-aware.

Tidak untuk:

- Outsourcing client organization.
- Contract/SLA enterprise.
- Multi client/project/site hierarchy penuh.

Compatibility note:

- `HRIS_PRO_PLUS` tetap dipertahankan sebagai package key legacy sampai cutover final.
- Pada UI dan dokumen produk, istilah yang disarankan adalah "Pro Plus Bundle".

### HRIS Enterprise

Posisi:

- Paket enterprise untuk outsourcing, security company, manpower, dan workforce operations.

Target:

- Organisasi yang mengelola client, project, site, assignment, contract, SLA, audit, dan integrasi.

Dashboard experience:

- Enterprise workforce operations dashboard.
- Client, Project/Site, Assignment, Guard Tour, Billing, Contract, SLA, API, Audit, Advanced Reporting, dan AI bisa muncul sesuai eligibility/add-on.

Aturan:

- `outsourcing_workforce` tetap wajib Enterprise.
- Pro Plus Bundle tidak menggantikan Enterprise untuk workflow multi-client atau outsourcing.

## Add-on Eligibility Draft

| Add-on / Capability | Basic | HRIS Pro | Pro Plus Bundle | Enterprise |
| --- | --- | --- | --- | --- |
| Multi branch | No | Bundle only | Included | Included |
| Branch policy | No | Bundle only | Included | Included |
| API Access | No | Optional by policy | Optional by policy | Eligible |
| Advanced Reporting | No | Optional limited | Optional | Eligible |
| AI Analysis | No | No or limited pilot | Optional by policy | Eligible |
| Guard Tour | No | No or custom | Optional by policy | Eligible |
| Patroli Ops | No | No or custom | Optional by policy | Eligible |
| Billing + Contract | No | No | No or custom | Eligible |
| SLA Tracking | No | No | No or custom | Eligible |
| Client Organization | No | No | No | Included |
| Project/Site enterprise hierarchy | No | No | No | Included |
| Workforce assignment top-level | Hidden/simple | Hidden/simple | Branch-aware only | Included |

Catatan:

- `workforce_assignment` boleh tetap ada di backend sebagai bridge/default relation.
- Yang harus berubah di Phase 3 adalah menu dan pengalaman dashboard, bukan menghapus data model.
- Eligibility final masih perlu dikunci sebelum Tool Builder refactor.

## Organization Type Mapping Draft

| Organization Type | Recommended Product | Experience Direction | Rule |
| --- | --- | --- | --- |
| `single_branch` | `HRIS_PRO` | `single_company_pro` | Pro menjadi default. Jangan tampilkan enterprise workflow sebagai menu utama. |
| `multi_branch` | `HRIS_PRO + Pro Plus Bundle` | `multi_branch_pro_bundle` | Gunakan branch/location workflow, bukan client outsourcing workflow. |
| `outsourcing_workforce` | `HRIS_ENTERPRISE` | `enterprise_workforce_ops` | Enterprise mandatory. |

## Tool Builder Implication

Tool Builder harus diarahkan menjadi control center untuk:

- Package baseline.
- Bundle activation.
- Add-on eligibility.
- Enterprise-only add-on.
- Manual override.
- Legacy fallback.

Status label yang perlu disiapkan:

- Included by package.
- Enabled by bundle.
- Optional add-on.
- Enterprise only.
- Not eligible for this organization type.
- Manual override active.
- Disabled by subscription status.

## Phase 1 Proposed Decisions

- [x] Gunakan Option B sebagai working direction.
- [x] Pertahankan `HRIS_PRO_PLUS` sebagai compatibility key di code/database.
- [x] Pakai istilah "Pro Plus Bundle" di product language.
- [x] Jangan lakukan database cutover pada tahap awal.
- [x] Outsourcing/workforce tetap wajib Enterprise.
- [x] Phase 2 fokus membuat experience profile, bukan mengubah package engine besar.
- [x] Phase 3 fokus menu masking untuk single branch dan Pro.
- [x] Phase 4 baru menyentuh Tool Builder lebih dalam.

## Approved Phase 1 Decisions

- [x] Option B dipakai sebagai arah refactor: 3 package utama + Pro Plus Bundle.
- [x] `BASIC` diposisikan sebagai starter/trial atau paid-light terbatas.
- [x] Nama product language yang dipakai: "Pro Plus Bundle".
- [x] `HRIS_PRO_PLUS` tetap dipertahankan sebagai compatibility key di code/database.
- [x] `HRIS_PRO` menjadi paket utama untuk perusahaan internal single branch.
- [x] Pro Plus Bundle menjadi perluasan HRIS Pro untuk multi branch internal.
- [x] `HRIS_ENTERPRISE` tetap menjadi paket wajib untuk outsourcing/workforce.
- [x] API Access untuk HRIS Pro bersifat optional by policy, bukan default.
- [x] Guard Tour bersifat Enterprise-first; Pro Plus hanya custom/by policy.
- [x] Advanced Reporting untuk HRIS Pro dibatasi; Pro Plus/Enterprise lebih eligible.
- [x] AI Analysis bersifat Enterprise-first; Pro Plus hanya optional by policy.
- [x] Billing + Contract bersifat Enterprise-first.
- [x] Multi branch internal tidak sama dengan outsourcing workforce.

## Gate Status

- [x] Option analysis documented.
- [x] Working recommendation selected.
- [x] Package/bundle/add-on separation drafted.
- [x] Organization type mapping drafted.
- [x] Tool Builder implication drafted.
- [x] Product owner approval completed.

## Recommended Next Step

Phase 2 dapat mulai membuat `experience_profile` resolver secara additive dan test-first.

Prioritas Phase 2:

- Tambahkan profile resolver tanpa mengubah menu dulu.
- Buat matrix mapping package + organization type + bundle/add-on.
- Tambahkan test resolver agar Phase 3 menu masking punya fondasi aman.
