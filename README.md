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

Direct `python app.py` retains port `5000`. For this checkout, prefer `npm run dev`:
BrowserSync opens **http://localhost:3082**, proxies Flask on **127.0.0.1:5081**,
and uses port `3083` for its management UI. The separate `hris-saas-antigravity`
checkout keeps BrowserSync on `3080`, Flask on `5080`, and its management UI on
`3081`, so both `npm run dev` processes can run together. The launcher prints its
absolute repo directory and refuses occupied ports rather than attaching to another
running repo. Run from `D:\Github\hris-saas-1` on Windows.

`npm run dev:flask` defaults to Flask port `5081`; `FLASK_DEV_HOST` and
`FLASK_DEV_PORT` can override the Flask bind settings (the Windows combined launcher
binds to loopback). BrowserSync follows `FLASK_DEV_PORT` when explicitly set;
`BROWSERSYNC_DEV_PORT` and `BROWSERSYNC_UI_PORT` can override its two ports.
Without local npm dependencies, the combined launcher falls back to Flask only at
`5081`; install dependencies with `npm ci` to use `3082`. All shell launchers anchor
their working directory to this repository. Port separation does not isolate browser
cookies by itself. This checkout's `npm run dev` and `npm run dev:flask` use the
distinct `hris_saas_1_dev_session` cookie name, so it can keep a separate login from
the `session` cookie used by `hris-saas-antigravity` in the same browser profile.
Restart this checkout's server once for the cookie setting to take effect.

Run tests and documentation governance:

```powershell
python -m pytest -q
python scripts/validate_docs.py
```

`FLASK_SECRET` may be generated for local development when absent. Production credentials and `OWNER_ADDON_PASSWORD` must be configured explicitly.

## Contribution and agent guidance

Follow [`AGENTS.md`](AGENTS.md). Preserve tenant isolation, canonical domain ownership, existing UI patterns, backend validation, reload persistence, and regression coverage. Update canonical documentation when implementation behavior changes; store completed verification as evidence, not as a new roadmap.
