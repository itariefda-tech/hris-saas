# Workforce Operations Enterprise SaaS Platform

Multi-tenant Flask HRIS/workforce platform for employee lifecycle, organization, assignment, scheduling, attendance, leave, timesheet/overtime, payroll, reporting, and optional operational add-ons.

## Documentation

Start with:

1. [`AGENTS.md`](AGENTS.md) — repository working and authority rules.
2. [`GIT_WORKFLOW_DUA_DEVICE.md`](GIT_WORKFLOW_DUA_DEVICE.md) — operational MacBook–Windows synchronization through `origin/dev`.
3. [`docs/00-CURRENT-APPLICATION-MAP.md`](docs/00-CURRENT-APPLICATION-MAP.md) — current baseline map of record.
4. [`docs/00-CURRENT_STATE.md`](docs/00-CURRENT_STATE.md) — concise verified state.
5. [`docs/03-MODULE_STATUS.md`](docs/03-MODULE_STATUS.md) — conservative module status.
6. One relevant document under [`docs/05-MODULES/`](docs/05-MODULES/README.md).
7. Relevant accepted ADR, then an active execution document only when needed.

Files under `docs/90-ARCHIVE/` are historical and must not be used as implementation authority.

## Architecture summary

`app.py` is the Flask composition root and retains substantial route, schema-initialization, and compatibility behavior. Extracted services own Employee, Assignment, Organization, and PKWT. SQLite is the locally verified store; production database and deployment equivalence require separate evidence.

Canonical operational flow:

```text
tenant/package/module/permission
  -> organization and employee
  -> assignment
  -> shift/work mode/roster
  -> attendance
  -> timesheet/overtime approval and locks
  -> payroll
```

See [`docs/01-ARCHITECTURE.md`](docs/01-ARCHITECTURE.md) and [`docs/02-DOMAIN_RULES.md`](docs/02-DOMAIN_RULES.md).

## Local development

Install Python dependencies:

```powershell
python -m pip install -r requirements.txt
```

Run Flask locally:

```powershell
python app.py
```

The development server listens on `0.0.0.0:5000`. `npm run dev` can run Flask with BrowserSync when local npm dependencies are available; `FLASK_DEV_HOST` and `FLASK_DEV_PORT` override the host and port.

Run tests and documentation governance:

```powershell
python -m pytest -q
python scripts/validate_docs.py
```

`FLASK_SECRET` may be generated for local development when absent. Production credentials and `OWNER_ADDON_PASSWORD` must be configured explicitly.

## Contribution and agent guidance

Follow [`AGENTS.md`](AGENTS.md). Preserve tenant isolation, canonical domain ownership, existing UI patterns, backend validation, reload persistence, and regression coverage. Update canonical documentation when implementation behavior changes; store completed verification as evidence, not as a new roadmap.


next rancangan :
rancang approval secara bulk, semisal ada kasus seorang employee sakit parah sampai tidak bisa mengajukan izin sampai berhari hari karena masuk rumah sakit sampai dengan 10 hari, setelah hari ke 11 employee tersebut baru akan mengajukan approval,&#x20;
kasus kedua ada employee yang ponselnya rusak, karena itu 5 hari dia tetap masuk sesuai jadwal namun tidak melakukan cek in, di hari ke 6 dia mau ajukan approval tentunya di dukung bukti foto, bagaimana apakah modul atau feature approval bulk sudah ada atau belum jika belum maka lanjut buatkan