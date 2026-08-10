---
title: "Employee Dashboard V2 Frontend Boundary"
document_type: archive
status: ARCHIVED
superseded_by: docs/05-MODULES/employee.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Employee Dashboard V2 Frontend Boundary

## Runtime Ownership
- SSR initial state: `window.__EMPLOYEE_DASHBOARD_V2__`.
- Runtime API and state merge: `window.EmployeeV2Api`.
- Shared utility helpers: `window.EmployeeV2Utils`.
- Page module registry: `window.EmployeeV2ModuleRegistry`.
- Event/media lifecycle cleanup: `window.EmployeeV2Lifecycle`.
- Session-only flow state: `sessionStorage` keys for live selfie and pending attendance action.

## Module Rules
- Home behavior stays in `static/js/employee_v2.js`.
- Subpage behavior stays in `static/js/employee_v2_pages.js` and must be re-init safe.
- Cross-page requests go through `static/js/employee_v2_api.js`.
- Camera, QR, observers, and page listeners must register cleanup through `EmployeeV2Lifecycle`.
- New CSS must start in the domain layer: base, home, attendance, patrol, or personal. Avoid adding generic overrides to the monolith unless it is compatibility work.

## API Shape
Employee V2 frontend expects API responses in this shape:

```json
{
  "ok": true,
  "message": "Berhasil.",
  "data": {}
}
```

GET requests that can overlap should use an `abortKey` in `EmployeeV2Api.request()`.

## Anti-Vibe-Coding Checklist
- No production mock files or mock imports.
- No `console.log` in Employee V2 JS.
- No unconditional third-party CDN scripts in Employee V2 templates.
- No new global state outside approved `window.EmployeeV2*` namespaces.
- No new page-load fetch unless it replaces SSR data or is guarded by page key.
- No long-lived camera/QR/timer/observer without cleanup registration.

## Performance Budget
- `static/css/employee_v2.css`: compatibility budget 275 KB raw until full CSS extraction is complete.
- New Employee V2 CSS layer files: 12 KB raw each.
- `static/js/employee_v2.js`: 35 KB raw.
- `static/js/employee_v2_pages.js`: 65 KB raw.
- New Employee V2 JS modules: 12 KB raw each.
