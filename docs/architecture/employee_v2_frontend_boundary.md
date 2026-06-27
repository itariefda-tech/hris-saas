# Employee V2 Frontend Boundary

## Runtime Contract

Employee Dashboard V2 keeps page boot data in `window.__EMPLOYEE_DASHBOARD_V2__` and shared API helpers behind `window.EmployeeV2Api`.

Group pages use one shell per group and navigate within the shell through `EmployeeV2GroupShell` so back/forward navigation does not swap partial HTML into the full document.

## Performance Budget

- Keep shared CSS and JavaScript budgets enforced by `tests/test_employee_dashboard_v2.py`.
- Move page-specific styles to `employee_v2.attendance.css`, `employee_v2.patrol.css`, or `employee_v2.personal.css` before growing the shared stylesheet.
- Keep page modules lazy enough that home, attendance, patrol, guard tour, and personal pages can render without unused vertical payloads.

## Anti-Vibe-Coding Checklist

- Do not add mock-only dashboard data when runtime tenant, client, site, assignment, attendance, payroll, or report data is available.
- Do not bypass add-on gates for Patrol Ops or Guard Tour routes.
- Do not add `console.log` or route-specific global selectors that ignore the active group panel.
- Keep `window.EmployeeV2Api`, lifecycle cleanup, cache debug, and group shell navigation contracts covered by tests.
