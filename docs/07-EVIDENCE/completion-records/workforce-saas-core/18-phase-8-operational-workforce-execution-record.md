---
title: "Phase 8 Operational Workforce Execution Record"
document_type: evidence
status: HISTORICAL
module: repository
last_verified: 2026-08-10
verified_against_commit: 92ddc03
authority: evidence-only
---

> Evidence only. Verify current behavior against canonical documentation, code, schema, migrations, and tests.

# Phase 8 Operational Workforce Execution Record

## Status

Phase 8 - Operational Workforce Platform: **implemented as additive foundation**.

Status ini menandai layer operational workforce intelligence tenant-level sudah tersedia. Setelah Phase 7 selesai, Phase 8 sudah disesuaikan agar intelligence tenant ikut membaca sinyal failed login security.

## Dokumen Yang Dibaca Sebelum Phase

- `docs/90-ARCHIVE/completed-roadmaps/SAAS_TRANSFORMATION_ROADMAP.md`
- `README.md`
- `07-data-model-impact.md`
- `17-phase-6-api-platform-execution-record.md`
- Existing Guard Tour, Patrol Ops, Attendance, dan AI Analysis implementation di `app.py`
- Dokumen lama terkait Patrol Ops dan Guard Tour di `docs_lama/`

## Output Phase 8 Saat Ini

- `app.py`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `07-data-model-impact.md`
- `18-phase-8-operational-workforce-execution-record.md`
- `docs/90-ARCHIVE/completed-roadmaps/SAAS_TRANSFORMATION_ROADMAP.md`

## Keputusan Utama

### Snapshot-Based Operational Intelligence

Phase 8 memakai model snapshot:

- `operational_metric_snapshots`
- `patrol_analytics_snapshots`
- `workforce_intelligence_snapshots`

Keputusan ini membuat agregasi operasional bisa dipanggil on-demand sekarang dan dipindah ke background worker pada Phase 9 tanpa mengubah model data.

### Source Data

Snapshot membaca data existing:

- Tenant/client/site bridge.
- Assignment aktif.
- Attendance.
- Guard Tour route/tour/scan.
- Patrol Ops operational event.

Existing flow tidak diubah.

### Guard Tour Scaling

Foundation scaling dibuat melalui agregasi:

- Route count.
- Checkpoint count.
- Tour count.
- Completion rate.
- Missed checkpoint.
- Valid scan.

### Operational Monitoring

Operational metric snapshot menghitung:

- Active clients.
- Active sites.
- Active assignments.
- Attendance rate.
- Late count.
- Absent count.
- Open patrol events.
- Critical patrol events.
- Active patrol tours.
- Failed login security signal.

### Workforce Intelligence

Workforce intelligence snapshot menghasilkan:

- `workforce_score`
- `attendance_score`
- `patrol_score`
- `incident_score`
- `risk_level`
- Insights.
- Recommendations.

Setelah Phase 7, scoring juga memperhitungkan `security_failed_logins`.

Risk level awal:

- `low`
- `medium`
- `high`
- `critical`

## Helper Backend

Helper utama:

- `_refresh_operational_workforce_snapshot(...)`
- `_operational_metrics_for_tenant(...)`
- `_patrol_analytics_for_tenant(...)`
- `_workforce_intelligence_from_metrics(...)`

## Baseline Test

File:

- `tests/test_workforce_saas_phase2_3_baseline.py`

Coverage tambahan Phase 8:

- Schema snapshot tersedia.
- Snapshot tenant-level membaca attendance, assignment, patrol tour, scan, dan critical event.
- Patrol analytics menghitung completion rate dan missed checkpoint.
- Workforce intelligence menghasilkan risk level dan rekomendasi.
- Workforce intelligence membaca failed login security signal dari Phase 7.
- Snapshot tersimpan ke tiga tabel foundation.

Verifikasi:

```txt
python -m pytest tests\test_workforce_saas_phase2_3_baseline.py -q
python -m pytest tests\test_api_access_feature.py -q
python -m pytest tests\test_hris_flow_integrity.py -q
python -m pytest tests\test_ai_analysis.py -q
python -m py_compile app.py
```

Hasil:

```txt
19 passed
15 passed
26 passed
2 passed
py_compile OK
```

## Gap Setelah Phase 8

- Snapshot belum dijalankan oleh scheduler/background worker.
- Operational monitoring UI tenant-level belum dibuat.
- Forecasting AI masih rule-based foundation, belum predictive model.
- Patrol map/realtime streaming belum dibuat.
- Threshold risk per tenant belum dapat dikonfigurasi.

## Penyesuaian Setelah Phase 7

Phase 7 menambahkan login monitoring dan session registry. Phase 8 kemudian disesuaikan:

- `operational_metric_snapshots.payload_json` menyimpan `security_failed_logins`.
- `_operational_metrics_for_tenant(...)` menghitung failed login per tenant dari `login_attempts` dan `users`.
- `_workforce_intelligence_from_metrics(...)` memberi penalty score dan insight saat failed login meningkat.

Catatan Phase 9.1:

- Tidak ada kolom dedicated `security_failed_logins` pada `operational_metric_snapshots`.
- Kolom dedicated harus dibuat melalui migration terpisah bila reporting production membutuhkannya.
