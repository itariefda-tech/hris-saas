---
title: Approval Routing Adapter Contract
document_type: reference
status: ACTIVE
module: saas-platform
concern: approval-routing-delegation
owner: platform
last_verified: 2026-08-17
verified_against_commit: 0b28a4e
supersedes: []
code_references:
  - app.py
  - services/employee/core_service.py
  - services/duty_coverage.py
  - docs/04-DECISIONS/ADR-001-tenant-scoped-saas-authority.md
  - docs/04-DECISIONS/ADR-005-attendance-payroll-authority.md
  - docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_CANONICAL_REGISTRY.md
  - docs/06-EXECUTION/active-roadmaps/approval-routing-delegation.md
---

# Approval Routing Adapter Contract

Tanggal contract freeze: 2026-08-17

Baseline commit: `0b28a4e`

Status: **PHASE 1 COMPLETE — CONTRACT ONLY, NO DOMAIN MUTATION**

## 1. Boundary

Adapter menghubungkan routing task dengan service owner domain. Adapter bukan
repository domain kedua dan generic engine tidak pernah menjalankan SQL terhadap
Leave, Attendance, Duty Coverage, Timesheet, Overtime, Employee, Assignment, Patrol,
atau Payroll.

```text
Supervisor/Admin/Kepala Regu command
-> routing authorization + revision validation
-> registered domain adapter
-> canonical owner-domain command
-> domain result/event
-> routing step/instance event
-> notification outbox
```

Urutan authority wajib: tenant -> module -> permission -> assignment -> scope ->
separation of duties -> revision/checksum -> domain validation -> mutation.

## 2. Adapter Interface

Setiap routable `approval_type` mengimplementasikan satu adapter key dari canonical
registry dengan operasi setara berikut:

```text
resolve(domain_reference, actor_context) -> DomainSnapshot
project_list(snapshot, actor_context) -> SanitizedTaskSummary
project_detail(snapshot, actor_context) -> SanitizedTaskDetail
available_actions(snapshot, actor_context) -> ActionAvailability
apply_decision(command, transaction_context) -> DomainDecisionResult
cancel_or_invalidate(signal, transaction_context) -> DomainLifecycleResult
consistency_probe(instance_snapshot) -> ConsistencyResult
```

`resolve` wajib mencari record menggunakan tenant actor/context lebih dahulu. Opaque
reference yang salah tenant/scope menghasilkan `approval_task_not_found`, bukan
detail keberadaan record.

Adapter dilarang:

- menerima tenant, scope, role, permission, owner, route, atau status dari browser
  sebagai authority;
- menulis `approval_steps` sendiri;
- menulis table domain lain untuk “menyelesaikan” prerequisite;
- mengubah payload request saat approve/reject;
- mengembalikan sukses bila owner domain gagal;
- membuat fallback ke legacy/global record bila scoped lookup gagal.

## 3. Domain Snapshot Contract

`DomainSnapshot` minimum:

| Field | Contract |
| --- | --- |
| `approval_type` | Harus sama dengan registered adapter |
| `domain_reference` | Opaque stable reference; bukan email atau raw ID publik |
| `tenant_id` | Hasil scoped owner lookup |
| `client_id`, `site_id` | Nullable sesuai domain, server-resolved |
| `domain_status` | Status owner domain saat read |
| `domain_revision` | Monotonic integer atau version token owner domain |
| `material_checksum` | SHA-256 canonical material fields |
| `requester_user_id`, `employee_id` | Internal identity untuk SoD; tidak otomatis diproyeksikan |
| `module_key` | Module entitlement owner domain |
| `actionable` | Boolean hasil validation owner |
| `blocked_reasons` | Bounded machine codes, tanpa PII |
| `occurred/effective dates` | Tanggal relevan untuk scope/policy/effective assignment |

Jika domain belum mempunyai revision, adapter Phase integrasi wajib menambah version
owner-domain secara additive; timestamp saja tidak cukup bila resolusinya tidak
mencegah competing decision.

### 3.1 Material checksum

Checksum dihitung dari canonical JSON dengan key terurut, UTC/date normalized, nilai
identifier internal, dan schema version. Field material minimum mencakup requester,
approval subtype, date/effective period, scope, amount/risk bila ada, candidate atau
replacement, serta owner-domain revision.

Note keputusan, display label, SLA clock, assignee routing, dan data hasil redaction
tidak masuk checksum domain. Secret, attachment body, credential, bank account,
medical value, dan government-ID value tidak boleh disimpan dalam checksum input
atau event payload; gunakan existence/version marker yang dibutuhkan owner.

## 4. Routing Instance dan Revision

- Satu domain reference/revision hanya boleh mempunyai satu active routing instance.
- Instance menyimpan policy version, resolved route, scope, target assignment,
  domain revision, material checksum, dan adapter version snapshot.
- Decision wajib mengirim `expected_routing_revision`, `expected_domain_revision`,
  dan `request_key`.
- CAS gagal menghasilkan `approval_stale_revision` atau
  `approval_decision_conflict`; tidak ada last-write-wins.
- Request key yang sama dengan payload checksum sama mengembalikan replay hasil
  yang sama. Key sama dengan payload berbeda menghasilkan
  `approval_duplicate_request_mismatch`.
- Policy/assignment edit tidak mengubah snapshot instance existing.

Material edit owner domain mengubah revision/checksum, menginvalidasi instance aktif
beserta pending/approved step melalui immutable event. Submit ulang membuat instance
baru; keputusan lama tidak disalin. Cancellation owner domain membatalkan instance
aktif tanpa menghapus history.

## 5. Decision Command

Request body canonical:

```json
{
  "decision": "APPROVE",
  "reason_code": "POLICY_AND_EVIDENCE_VALID",
  "note": "Optional bounded note",
  "expected_routing_revision": 3,
  "expected_domain_revision": 7,
  "request_key": "client-generated-opaque-key"
}
```

Nilai `decision` hanya `APPROVE` atau `REJECT`. Reject selalu memerlukan registered
`reason_code`; note diwajibkan oleh domain/policy bila perlu, maksimum 500 karakter,
Unicode normalized, control character/HTML stripped, dan tidak boleh dipakai untuk
menyelundupkan perubahan request.

Payload dilarang memuat `tenant_id`, `client_id`, `site_id`, `approval_type`,
`route_key`, `assigned_user_id`, `actor_id`, domain status, atau permission.

## 6. Decision Execution dan Atomicity

Urutan command:

1. resolve task dengan tenant-scoped opaque key;
2. verifikasi feature, subscription, dan module;
3. verifikasi capability, domain permission, assigned step, serta current scope;
4. verifikasi self/same-actor/requester/replacement separation-of-duty;
5. CAS routing revision dan re-resolve domain snapshot;
6. bandingkan domain revision dan checksum;
7. minta owner domain memvalidasi action;
8. owner domain menerapkan decision dan mengembalikan result authoritative;
9. routing menulis step/instance/event dari result tersebut;
10. notification intent ditulis sebelum commit;
11. response dibentuk dari committed state, bukan optimistic UI state.

Pada database/transaksi yang sama, langkah domain + routing + event + outbox harus
atomik. Bila owner kelak berada di transaction boundary berbeda, gunakan durable
intent/outbox dan status `BLOCKED`; routing tidak boleh menandai step selesai sebelum
domain result terverifikasi. Consistency probe mencatat
`approval.consistency.mismatch_detected` dan alert, tidak memperbaiki status domain
secara diam-diam.

## 7. Step, Reject, Cancellation, dan Invalidation

- Approve intermediate hanya menyelesaikan step routing; ia tidak menulis terminal
  domain approval sebelum terminal route step.
- Terminal approve/reject memanggil command owner domain. Routing `COMPLETED` hanya
  setelah result domain committed.
- Reject V1 terminal kecuali owner domain secara eksplisit memiliki return/revision
  action terdaftar. Generic `RETURN` tidak ada.
- Cancellation hanya berasal dari owner-domain cancellation atau Admin operation
  yang memang diizinkan owner; routing tidak mengarang status cancel domain.
- Material edit menginvalidasi seluruh keputusan instance, termasuk Admin, lalu
  memerlukan submit/instance baru.
- Assignment/delegation expiry membuat step `BLOCKED`/reassigned sesuai policy dan
  tidak mengubah domain status.
- SLA hanya reminder/escalation/takeover eligibility; tidak pernah auto-approve.

Khusus Kepala Regu, keputusan step `leave_absence` dan pilihan pengganti menghasilkan
orchestration terkoordinasi ke Leave dan Duty Coverage adapter. Bundle UI boleh satu,
tetapi revision, command, result, status, event, dan owner kedua domain tetap terpisah.

## 8. Response Contract

Success envelope:

```json
{
  "ok": true,
  "data": {
    "task": {},
    "routing_revision": 4,
    "domain_revision": 8,
    "replayed": false,
    "next_action": "WAITING_NEXT_STEP",
    "warnings": []
  }
}
```

Error envelope:

```json
{
  "ok": false,
  "code": "approval_stale_revision",
  "message": "Task telah berubah. Muat ulang sebelum melanjutkan.",
  "retryable": true,
  "current_routing_revision": 4
}
```

`message` adalah aman untuk actor. Exception, SQL, raw reference, user ID lain,
permission internals, dan existence cross-scope tidak boleh bocor.

## 9. Error Code dan HTTP Registry

| Code | HTTP | Contract |
| --- | --- | --- |
| `approval_authentication_required` | 401 | Belum login |
| `approval_workspace_forbidden` | 403 | Persona/workspace capability tidak tersedia |
| `approval_feature_disabled` | 404 | Feature routing tidak aktif; route baru tidak diekspos |
| `approval_module_disabled` | 403 | Module owner tidak aktif |
| `approval_permission_denied` | 403 | Capability/domain permission tidak cukup |
| `approval_task_not_found` | 404 | Missing, wrong tenant, wrong scope, atau tidak assigned; opaque response |
| `approval_self_decision_denied` | 403 | Requester/forbidden participant mencoba decision |
| `approval_separation_of_duties_denied` | 409 | Actor sama mencoba layer/final control terlarang |
| `approval_task_blocked` | 409 | Assignment/prerequisite hilang; task tetap terlihat sesuai authorization |
| `approval_reason_required` | 422 | Reason code/note wajib tidak valid |
| `approval_invalid_payload` | 422 | Schema/enum/bounds salah |
| `approval_stale_revision` | 409 | Routing/domain revision atau checksum berubah |
| `approval_duplicate_request_mismatch` | 409 | Request key dipakai dengan command berbeda |
| `approval_decision_conflict` | 409 | Competing terminal decision sudah menang |
| `approval_domain_not_actionable` | 409 | Status owner domain bukan actionable |
| `approval_domain_validation_failed` | 422 | Business rule owner menolak; detail sudah disanitasi |
| `approval_domain_unavailable` | 503 | Owner dependency sementara gagal; tidak ada partial success |
| `approval_rate_limited` | 429 | Bounded abuse/rate control |
| `approval_internal_failure` | 500 | Unexpected failure dengan correlation key, tanpa raw exception |

Adapter boleh menambahkan `domain_code` yang telah didaftarkan dan disanitasi, tetapi
top-level `code` tetap dari registry ini.

## 10. Data Projection dan Redaction

Projection memakai allowlist per adapter, bukan serialize row. Common task summary
hanya boleh memuat task key, type/label, requester display minimum, canonical
Client/Site label, tanggal, SLA/age, risk label, blocker code, dan action availability.

Klasifikasi field:

| Class | Behavior |
| --- | --- |
| `DISPLAY_SAFE` | Boleh muncul bila relevan dengan decision |
| `SENSITIVE` | Hanya detail + explicit domain permission; tidak masuk list/event umum |
| `RESTRICTED` | Tidak untuk Supervisor V1; contoh salary, bank, medical, government ID |
| `SECRET` | Tidak pernah diproyeksikan/log; credential, token, attachment content |

Rule minimum:

- payroll final tidak masuk Supervisor inbox;
- attachment hanya metadata dan authorized download endpoint terpisah;
- email/phone/alamat penuh tidak menjadi common projection;
- reason/note disanitasi dan redacted dari denial telemetry;
- event memakai internal IDs/digest, bukan raw employee/request payload;
- error wrong-tenant/wrong-scope selalu `approval_task_not_found`;
- log redaction marker adalah `[REDACTED]`, disertai `redacted_fields` bila perlu.

## 11. Adapter-specific Non-negotiable Rules

| Adapter | Wajib dipertahankan |
| --- | --- |
| Leave | Hanya owner Leave mengubah pending -> approved/rejected; hanya approved Leave dikonsumsi Attendance |
| Attendance Regularization | APPROVE menulis canonical event melalui correction owner; orphan decision route ditutup sebelum opt-in |
| Manual Attendance legacy | Dua endpoint existing tidak menjadi dua adapter; policy baru tetap off sampai convergence |
| Timesheet | Approve/lock source Attendance Calculation dan history tetap canonical; domain permission baru tidak melemahkan scope |
| Overtime | Eligibility/calculation/history/period lock tetap owner Overtime; risk rule tidak dihitung browser |
| Duty Coverage planned | Decision tidak sama dengan Apply; hanya Apply owner menulis `employee_rosters` |
| Movement/Rehire | Subtype, self-approval denial, effective date, notification, dan separate Apply tetap owner service |
| Payroll final | Official source dan locked approved Timesheet/Overtime wajib; Admin-only V1 dan tenant record lookup fail-closed |
| Guard Tour setup | Tidak memakai `leave_absence`; tetap legacy sampai Patrol adapter + compatibility migration tersedia |

## 12. Notification dan Audit Contract

Routing event adalah transaction evidence; notification adalah delivery concern.
Outbox intent minimum membawa tenant, task key, event name, recipient user IDs,
template key, dedupe key, attempt policy, dan redacted variables. Email address atau
device token di-resolve delivery layer, bukan event domain.

Audit decision minimum: actor, tenant, assigned step snapshot, approval type, route,
scope snapshot, prior/current revision, request key digest, decision/reason code,
adapter version, domain result code, timestamp, dan correlation key. Note raw hanya
disimpan pada bounded encrypted/authorized surface bila repository mendukungnya;
umum/event projection menyimpan sanitized value.

## 13. Compatibility Contract

- Feature/policy default off mempertahankan endpoint dan behavior existing.
- Request existing tidak diberi synthetic instance/decision.
- `legacy_current` tidak melewati adapter baru.
- Type dimigrasikan satu per satu setelah adapter parity test.
- Existing endpoint dapat memanggil adapter yang sama selama compatibility window,
  tetapi tidak boleh menjadi second decision implementation.
- Generic `/api/approval/pending` tidak menjadi registry/inbox baru.
- Retirement endpoint memerlukan consumer scan, deterministic response, dan evidence;
  dead helper tidak boleh dihidupkan kembali.
- Kill switch membekukan command baru dan tidak mengubah task menjadi approved/direct.

## 14. Test Contract Phase Implementasi

Setiap adapter wajib membuktikan:

- same-tenant success serta cross-tenant/client/site opaque denial;
- role, permission, assigned step, scope, module, dan feature sebagai guard independen;
- self/same-actor/replacement separation-of-duty;
- stale domain/routing revision, checksum mismatch, double-click, replay, dan race;
- domain failure rollback dan tidak ada routing success parsial;
- invalidation/cancellation/re-submit menghasilkan immutable history;
- list/detail/action projection redaction;
- feature off dan legacy regression;
- owner-domain downstream invariant;
- reload/browser evidence ketika UI telah tersedia.

## 15. Gate Phase 1 Adapter

- [x] Interface resolve/projection/action/decision/lifecycle/consistency dibekukan.
- [x] Revision, checksum, idempotency, CAS, cancellation, dan invalidation memiliki
      satu contract.
- [x] Decision execution tidak memberi generic routing akses write domain.
- [x] Response, error code/HTTP, redaction, audit, dan notification vocabulary
      dibekukan.
- [x] Adapter-specific owner/downstream boundaries tercatat.
- [x] Feature-off compatibility dan minimum regression contract tercatat.

