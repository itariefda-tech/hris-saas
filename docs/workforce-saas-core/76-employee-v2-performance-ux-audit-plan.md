# 76 - Employee V2 Performance & UX Smoothness Audit Plan

Tanggal: 2026-06-27

## Background

Employee V2 beberapa kali menunjukkan sinyal berat:

- Suite `tests/test_employee_dashboard_v2.py` berjalan sangat lama di environment lokal.
- Pengalaman user terasa lambat, slow, dan patah-patah.
- Employee V2 membawa banyak surface dalam satu domain: home, attendance, personal, patrol, guard tour, group shell, partial API, cache debug, navigation, dan payload runtime.

Catatan penting:

- Test suite lambat tidak otomatis membuktikan runtime user lambat.
- Namun test yang berat adalah sinyal kuat bahwa area Employee V2 perlu audit performa khusus.
- Audit ini harus mengukur dulu sebelum refactor besar.

## Audit Goal

Menemukan bottleneck utama Employee V2 secara terukur:

- server render latency
- payload size
- asset size
- browser main-thread blocking
- DOM weight
- group shell navigation jank
- duplicate event listener/timer leak
- CSS repaint/layout shift
- database query count
- test suite slowness

Target akhir audit adalah daftar P0/P1/P2 improvement yang bisa dieksekusi bertahap tanpa mematahkan workflow outsource enterprise.

## Scope Routes

Audit route berikut:

```text
/dashboard/pegawai-enterprise
/dashboard/pegawai-enterprise/attendance
/dashboard/pegawai-enterprise/attendance/check
/dashboard/pegawai-enterprise/attendance/selfie
/dashboard/pegawai-enterprise/attendance/selfie-data-record
/dashboard/pegawai-enterprise/attendance/permission
/dashboard/pegawai-enterprise/attendance/report
/dashboard/pegawai-enterprise/personal
/dashboard/pegawai-enterprise/personal/documents
/dashboard/pegawai-enterprise/personal/hr
/dashboard/pegawai-enterprise/personal/payroll
/dashboard/pegawai-enterprise/personal/settings
/dashboard/pegawai-enterprise/patrol
/dashboard/pegawai-enterprise/patrol/gate
/dashboard/pegawai-enterprise/patrol/incident
/dashboard/pegawai-enterprise/patrol/evidence
/dashboard/pegawai-enterprise/guardtur
/dashboard/pegawai-enterprise/guardtur/map
/dashboard/pegawai-enterprise/guardtur/scanner
/dashboard/pegawai-enterprise/guardtur/report
/dashboard/pegawai-enterprise/guardtur/setup
/api/employee/dashboard-v2
/api/employee/dashboard-v2/partial/<page_key>
```

## Audit Areas

### 1. Route Render Latency

Measure:

- response status
- total request time
- server render time if instrumented
- repeated run min/median/p95

Initial budget proposal:

| Route type | Local target |
| --- | --- |
| Home HTML | p95 < 500 ms |
| Group shell HTML | p95 < 700 ms |
| Partial API | p95 < 350 ms |
| Dashboard JSON | p95 < 350 ms |

### 2. Payload Size

Measure:

- full HTML bytes
- embedded JSON bytes
- API JSON bytes
- partial fragment bytes
- compressed and uncompressed size if possible

Watch points:

- `window.__EMPLOYEE_DASHBOARD_V2__`
- `window.__EMPLOYEE_V2_GROUP_PAYLOADS__`
- hidden panel payloads
- patrol/guard/personal data included on unrelated pages

Initial budget proposal:

| Payload | Target |
| --- | --- |
| Home HTML | < 120 KB |
| Group shell HTML | < 180 KB |
| Dashboard JSON | < 60 KB |
| Partial HTML fragment | < 80 KB |

### 3. Asset Budget

Audit:

- `static/css/employee_v2.css`
- `static/css/employee_v2.base.css`
- `static/css/employee_v2.attendance.css`
- `static/css/employee_v2.patrol.css`
- `static/css/employee_v2.personal.css`
- `static/css/employee_v2.groups.css`
- `static/js/employee_v2.js`
- `static/js/employee_v2_pages.js`
- `static/js/employee_v2_navigation.js`
- `static/js/employee_v2_group_shell.js`
- `static/js/employee_v2_api.js`
- `static/js/employee_v2_lifecycle.js`

Questions:

- Is shared CSS still too large?
- Are page-specific rules in the right file?
- Are legacy SVG/icon rules duplicated?
- Does each route load only what it needs?
- Is `employee_v2_pages.js` carrying too many modules?

Initial budget proposal:

| Asset | Target |
| --- | --- |
| shared CSS | < 120 KB |
| route CSS each | < 50 KB |
| home JS | < 35 KB |
| pages JS | < 65 KB or split by domain |
| navigation JS | < 15 KB |
| group shell JS | < 15 KB |

### 4. Browser Runtime Performance

Use Playwright/Chrome tracing when available.

Measure:

- First Contentful Paint
- Largest Contentful Paint
- Total Blocking Time
- long tasks > 50 ms
- JS heap after navigation
- layout shift
- tap-to-panel response time
- scroll smoothness

Test profiles:

- desktop normal
- mobile viewport
- CPU throttle 4x
- slow 4G network profile

### 5. Group Shell Navigation

Audit behavior:

- panel click does not full reload when same group
- back/forward restores active panel
- hidden panels do not run camera/timer/listener logic
- page module selectors are scoped to active group panel
- group payload cache does not grow unbounded
- partial prefetch does not block tap responsiveness

Critical groups:

- attendance group
- personal group
- patrol group
- guardtur group

### 6. DOM Weight

Measure per route:

- DOM node count
- hidden panel count
- largest subtree
- number of tables/lists/items rendered
- number of form controls and buttons

Watch points:

- group shell rendering all child panels at once
- hidden QR/camera/map sections
- long timeline/list markup
- repeated bottom nav/topbar markup

Initial budget proposal:

| Route type | Target |
| --- | --- |
| Home | < 1,500 DOM nodes |
| Group shell | < 2,500 DOM nodes |
| Partial fragment | < 800 DOM nodes |

### 7. JS Event Listener And Timer Leak

Audit:

- duplicate listeners after panel navigation
- `setInterval` cleanup
- camera stream cleanup
- QR/setup listener cleanup
- passive `touchstart` prefetch behavior
- `requestIdleCallback` warmup impact
- AbortController usage for in-flight partial fetches

Expected evidence:

- listener count stable after 10 panel switches
- no active media stream after leaving selfie/scanner page
- no duplicate network fetch for one panel click

### 8. CSS Layout Jank

Audit:

- bottom nav fixed/floating layout
- sticky topbar
- heavy box-shadow/filter/backdrop
- large background layers
- `content-visibility`
- `contain`
- transform/transition usage
- layout shift when facility menu expands/collapses

Watch symptoms:

- stutter on scroll
- delayed bottom nav tap
- panel content jump after load
- text overlap on mobile
- expensive repaint on every scroll

### 9. Database Query Count

Instrument per request:

- query count
- duplicate query count
- slow query candidates
- tenant/client/site/assignment repeated lookup
- patrol/guard/personal data loaded on unrelated pages

Likely hotspots:

- `_employee_dashboard_v2_payload`
- `_employee_dashboard_v2_attendance_payload`
- `_employee_dashboard_v2_personal_payload`
- `_employee_dashboard_v2_patrol_payload`
- group shell payload assembly
- partial API payload extraction

Initial budget proposal:

| Route type | Target |
| --- | --- |
| Home payload | < 25 queries |
| Group shell | < 35 queries |
| Partial API | < 20 queries |

### 10. Test Suite Slowness

Audit:

- expensive fixture setup
- repeated `_init_db()`
- repeated `create_app()`
- route tests that render full HTML when payload unit test is enough
- overlong static string assertions
- test grouping by capability/add-on

Expected output:

- split test suite into:
  - unit payload tests
  - route smoke tests
  - static asset guard tests
  - browser smoke tests
  - performance budget tests

Target:

- targeted Employee V2 suite < 5 minutes locally
- full Employee V2 suite < 8 minutes locally
- browser smoke separated and opt-in when Playwright exists

### 11. Offline And Cache Strategy

Audit:

- cache debug payload
- prefetch and warm cache order
- save-data handling
- stale payload behavior
- cache clear behavior
- cache-busting consistency across home/group pages

Questions:

- Does cache warmup improve second navigation or slow first interaction?
- Are group partials cached per route or per group?
- Is cache invalidation too aggressive?

### 12. Mobile Device Reality Check

Use mobile viewport and throttling.

Measure:

- initial load feel
- tap latency
- bottom nav animation
- scroll FPS
- panel transition smoothness
- camera/selfie startup time
- QR scanner/setup page load

Minimum smoke:

- low-end Android emulation
- 360px width
- CPU 4x throttle
- slow 4G

## Proposed Instrumentation

### Server Probe

Create a script/test that records:

```text
route
status
elapsed_ms
html_bytes
json_bytes
embedded_payload_bytes
query_count
duplicate_query_count
```

### Browser Probe

Create Playwright smoke with:

```text
desktop route load
mobile route load
attendance group back/forward
personal group back/forward
guardtur group back/forward
trace export
long task count
DOM node count
```

### Asset Probe

Create static asset report:

```text
asset path
bytes
budget
over_budget
route inclusion
```

## Output Format

Audit result should produce document 77 with this structure:

```text
# 77 - Employee V2 Performance & UX Smoothness Audit Result

## Summary
## Measurement Environment
## Route Latency Table
## Payload Size Table
## Asset Budget Table
## Browser Trace Findings
## Query Count Findings
## Test Suite Findings
## P0 Findings
## P1 Findings
## P2 Findings
## Recommended Fix Plan
## Verification Commands
## Production Readiness Impact
```

## Priority Hypotheses

Validate these first:

1. Employee V2 group pages render too much hidden DOM and embedded payload.
2. `employee_v2_pages.js` mixes too many page modules and should be split/lazy-loaded.
3. Shared CSS still carries too many global route rules.
4. `_employee_dashboard_v2_payload` does repeated DB/context work.
5. Prefetch/warm cache may compete with first user interaction.
6. Test suite slowness is amplified by repeated DB/app setup and full HTML route renders.

## Recommended First Execution

1. Add server-side measurement script for route latency, payload size, and query count.
2. Run the measurement against seeded outsource enterprise tenant.
3. Add Playwright trace run for attendance group back/forward.
4. Generate document 77 with numbers.
5. Only then start refactor:
   - trim payload
   - split JS modules
   - reduce hidden DOM
   - cache repeated DB context
   - split test suite by risk and runtime

## Success Criteria

Audit is complete when:

- every Employee V2 route in scope has latency and size numbers
- every major asset has budget status
- at least one browser trace exists
- query count is known for home, attendance group, personal group, patrol group, and guardtur group
- top 5 bottlenecks are ranked by user impact
- fix plan is ordered from lowest-risk/highest-impact to deeper refactor
