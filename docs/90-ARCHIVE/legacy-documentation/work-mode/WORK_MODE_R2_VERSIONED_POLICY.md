---
title: "WORKMODE-R2 — Versioned Policy Contract"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/shift-work-mode.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# WORKMODE-R2 — Versioned Policy Contract

Status: implemented  
Tanggal: 23 Juli 2026  
Migration type: additive and backward-compatible

## Outcome

Work Mode Policy sekarang memiliki immutable version history. Tabel `work_mode_policies` dipertahankan sebagai current projection agar UI dan consumer lama tidak putus.

## Data Model

Tabel baru: `work_mode_policy_versions`

Field utama:

- `policy_id`
- `tenant_id`
- `key`
- `version`
- seluruh behavioral flags
- `status`: `active` atau `retired`
- `effective_from`
- `effective_to`
- `created_by_user_id`
- `created_at`

`work_mode_policies.current_version_id` menunjuk versi aktif.

Constraints:

- unique `(policy_id, version)`;
- unique `(COALESCE(tenant_id, 0), key, version)`;
- satu versi aktif per policy divalidasi readiness report dan lifecycle writer.

## Lifecycle

Create policy:

```text
work_mode_policies projection
└── work_mode_policy_versions version 1 / active
```

Update policy:

```text
version N     active  → retired + effective_to
version N + 1         → active + effective_from
current_version_id    → version N + 1
projection            → behavior version N + 1
```

Versi lama tidak diubah behavioral fields-nya.

## Existing Data Backfill

Bootstrap additive:

- menemukan policy tanpa version;
- membuat version 1 dari nilai policy existing;
- mempertahankan tenant, key, label, description, flags, dan status aktif;
- mengisi `current_version_id`;
- idempotent pada startup berikutnya.

## Strict Resolver Integration

Strict resolver R1 sekarang membaca versi policy yang:

- berstatus `active`;
- `effective_from` sudah tercapai;
- `effective_to` belum tercapai.

Jika tidak ada versi efektif, hasilnya:

```text
work_mode_policy_not_effective
```

Legacy resolver tetap membaca current projection selama feature flag strict belum aktif.

## Readiness Command

```bash
.venv/bin/flask --app app:create_app \
  work-mode-version-readiness-report --json-output
```

Report memeriksa:

- setiap policy mempunyai version;
- tepat satu active version per policy;
- `current_version_id` menunjuk active version;
- tidak ada duplicate scope/key/version.

## Rollback

R2 tidak menghapus field lama.

Rollback runtime:

1. nonaktifkan strict resolver R1;
2. consumer lama tetap membaca `work_mode_policies`;
3. tabel versions dapat dibiarkan tanpa digunakan.

Jangan menghapus version rows setelah Roster mulai mereferensikannya pada R3.

## Deferred to R3

- `employee_rosters.work_mode_policy_version_id`;
- immutable policy snapshot pada Roster;
- publish/lock snapshot behavior;
- penghapusan fallback Assignment/Site saat membuat Roster.
