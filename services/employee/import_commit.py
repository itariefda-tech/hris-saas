"""Phase 5 atomic commit of READY Employee import batches."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import secrets
import sqlite3
import time
from typing import Any, Callable

from .create_service import EmployeeCreateCoordinator, validate_draft_employee_create_command
from .core_service import (
    AdditionalInfoService, AddressService, EducationExperienceService, EmergencyContactService,
    EmploymentService, FamilyMemberService,
    LegalComplianceService, PayrollFinanceService, PersonalProfileService,
)
from .errors import (
    EmployeeCreateConflict, EmployeeCreateInvariantError, EmployeeImportBufferConflict, EmployeeServiceError,
    EmployeeServiceForbidden, EmployeeServiceNotFound, EmployeeValidationError,
)
from .import_parser import EmployeeImportParserError, ParsedEmployeeWorkbook, parse_employee_import_xlsx
from .import_template import EmployeeImportReferenceResolver, reference_snapshot_hash
from .import_validation import (
    EmployeeImportValidationService, ensure_employee_import_phase4_schema,
    import_compatibility_value_is_valid,
    prepare_import_child_payload,
    prepare_import_employee_command,
    resolve_import_structure_codes,
)
from .permissions import EmployeeActor, EmployeePermissionChecker


IDEMPOTENCY_KEY_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{7,199}")
COMMIT_PERMISSIONS = {"manage_employees", "manage_employees_add", "employee.manage"}
SUPPORTED_DATA_SHEETS = {
    "Employees", "Addresses", "Family_Members", "Emergency_Contacts", "Contracts",
    "Educations", "Work_Experiences", "Certifications",
    "Bank_Accounts", "Payroll_Finance", "Legal_Compliance",
    "Additional_Profile", "Medical_Notes", "Skills", "Languages",
}


class _ImportMutationPermissionChecker(EmployeePermissionChecker):
    def __init__(self, actor: EmployeeActor, tenant_id: int):
        self.actor = actor
        self.tenant_id = int(tenant_id)

    def _check(self, actor, employee_tenant_id):
        normalized = EmployeeActor.from_obj(actor)
        if normalized.user_id != self.actor.user_id:
            raise EmployeeServiceForbidden("Actor mutation import tidak konsisten.")
        if employee_tenant_id is not None and int(employee_tenant_id) != self.tenant_id:
            raise EmployeeServiceForbidden("Actor mutation import tidak konsisten.")
        return self.actor

    def assert_can_view(self, actor, *, employee_tenant_id=None):
        return self._check(actor, employee_tenant_id)

    def assert_can_manage(self, actor, *, employee_tenant_id=None):
        return self._check(actor, employee_tenant_id)

    def assert_can_view_restricted(self, actor, *, employee_tenant_id=None):
        normalized = self._check(actor, employee_tenant_id)
        if not normalized.has_any({"employee.sensitive.view", "employee.manage", "manage_employees_actions"}):
            raise EmployeeServiceForbidden(
                "Permission data sensitif Employee diperlukan untuk import Medical Notes.")
        return normalized


@dataclass(frozen=True)
class CommitResult:
    batch_id: str
    tenant_id: int
    status: str
    created_count: int
    created_records: list[dict[str, Any]]
    committed_at: str
    replay: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class EmployeeImportCommitService:
    def __init__(self, conn: sqlite3.Connection, *, storage_root: str | Path,
                 manifest_secret: bytes, clock=None,
                 failure_hook: Callable[[str, int | None], None] | None = None,
                 require_review_buffer: bool = False):
        self.conn = conn
        self.root = Path(storage_root).resolve()
        self.secret = manifest_secret
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.failure_hook = failure_hook
        self.require_review_buffer = bool(require_review_buffer)
        ensure_employee_import_phase4_schema(conn)

    def commit(self, actor: object, *, tenant_id: int, batch_id: str,
               idempotency_key: str, confirmed: bool, warnings_acknowledged: bool) -> dict[str, Any]:
        commit_started_clock = time.perf_counter()
        user = self._authorize(actor, tenant_id)
        key = str(idempotency_key or "").strip()
        if not IDEMPOTENCY_KEY_PATTERN.fullmatch(key):
            raise EmployeeValidationError("Idempotency-Key wajib 8-200 karakter aman.",
                                          details={"field": "Idempotency-Key"})
        if confirmed is not True:
            raise EmployeeValidationError("Konfirmasi commit Employee wajib diberikan.",
                                          details={"field": "confirmed"})
        if warnings_acknowledged is not True:
            raise EmployeeValidationError("Warning preview wajib diakui sebelum commit.",
                                          details={"field": "warnings_acknowledged"})
        batch = self._batch(batch_id, tenant_id, int(user.user_id or 0))
        if self.require_review_buffer and str(batch["review_status"] or "NOT_STAGED") != "NOT_STAGED":
            raise EmployeeImportBufferConflict(
                "Batch berada di review buffer; setujui kandidat terpilih dari workspace buffer.",
                details={"review_status": batch["review_status"]},
            )
        replay = self._replay(batch, key)
        if replay is not None:
            self._cleanup_file(batch_id, batch["storage_key"])
            replay["replay"] = True
            return replay
        now = self._now()
        if batch["status"] != "READY" or int(batch["error_count"] or 0) != 0:
            raise EmployeeValidationError("Hanya batch READY tanpa error yang dapat di-commit.",
                                          details={"batch_status": batch["status"]})
        if batch["expires_at"] <= self._iso(now):
            raise EmployeeValidationError("Batch import sudah kedaluwarsa.", details={"code": "BATCH_EXPIRED"})
        claim = secrets.token_urlsafe(24)
        committed_at = self._iso(now)
        result: dict[str, Any] | None = None
        validator = EmployeeImportValidationService(self.conn, storage_root=self.root,
                                                    manifest_secret=self.secret, clock=self.clock)
        transaction_started_clock: float | None = None
        try:
            self.conn.execute("BEGIN IMMEDIATE")
            transaction_started_clock = time.perf_counter()
            updated = self.conn.execute(
                """UPDATE employee_import_batches
                   SET commit_status='COMMITTING',claim_token=?,idempotency_key=?,commit_started_at=?,
                       commit_error_code=NULL,updated_at=?
                   WHERE batch_id=? AND tenant_id=? AND actor_user_id=? AND status='READY'
                     AND commit_status IN ('NOT_STARTED','FAILED_RETRYABLE')""",
                (claim, key, committed_at, committed_at, batch_id, tenant_id, int(user.user_id or 0))).rowcount
            if updated != 1:
                current = self._batch(batch_id, tenant_id, int(user.user_id or 0))
                replay = self._replay(current, key)
                if replay is not None:
                    self.conn.rollback()
                    replay["replay"] = True
                    return replay
                raise EmployeeCreateConflict("Batch sedang atau sudah diproses.",
                                             details={"commit_status": current["commit_status"]})
            claimed_batch = self._batch(batch_id, tenant_id, int(user.user_id or 0))
            payload = self._read_staged(claimed_batch)
            parsed = self._revalidate(claimed_batch, payload, tenant_id, now, user, validator)
            commands = self._commands(parsed, tenant_id)
            hierarchy = self._hierarchy_plan(parsed, tenant_id)
            coordinator = EmployeeCreateCoordinator(
                self.conn, failure_hook=lambda stage, employee_id: self._employee_failure(stage, employee_id))
            created: list[dict[str, Any]] = []
            created_by_number: dict[str, int] = {}
            command_by_number = {number.casefold(): command for _, number, command in commands}
            repeatable_actions: list[str] = []
            for index, (row_number, number, command) in enumerate(commands):
                self._fail(f"before_employee:{index}", index)
                draft = coordinator.create_draft(actor, tenant_id=tenant_id, payload=command)
                self._fail(f"after_employee:{index}", draft.employee_id)
                self.conn.execute(
                    """INSERT INTO employee_import_created_records
                       (tenant_id,batch_id,employee_id,employee_number,row_number,created_at)
                       VALUES(?,?,?,?,?,?)""",
                    (tenant_id, batch_id, draft.employee_id, number, row_number, committed_at))
                self._fail(f"trace:{index}", draft.employee_id)
                created.append({"employee_id": draft.employee_id, "employee_number": number,
                                "row_number": row_number, "employment_status": "draft", "is_active": 0,
                                "family_count": 0, "emergency_count": 0, "contract_count": 0,
                                "education_count": 0, "work_experience_count": 0,
                                "certification_count": 0, "bank_account_count": 0,
                                "payroll_finance_count": 0, "legal_compliance_count": 0,
                                "additional_profile_count": 0, "medical_notes_count": 0,
                                "skill_count": 0, "language_count": 0})
                created_by_number[number.casefold()] = draft.employee_id
            self._apply_hierarchy(actor, user, tenant_id, hierarchy, command_by_number,
                                  created_by_number, repeatable_actions)
            child_counts = self._create_repeatable_children(
                actor, user, tenant_id, parsed, created_by_number, repeatable_actions)
            for item in created:
                counts = child_counts.get(str(item["employee_number"]).casefold(), {})
                item["family_count"] = counts.get("family", 0)
                item["emergency_count"] = counts.get("emergency", 0)
                item["contract_count"] = counts.get("contract", 0)
                item["education_count"] = counts.get("education", 0)
                item["work_experience_count"] = counts.get("work_experience", 0)
                item["certification_count"] = counts.get("certification", 0)
                item["bank_account_count"] = counts.get("bank_account", 0)
                item["payroll_finance_count"] = counts.get("payroll_finance", 0)
                item["legal_compliance_count"] = counts.get("legal_compliance", 0)
                item["additional_profile_count"] = counts.get("additional_profile", 0)
                item["medical_notes_count"] = counts.get("medical_notes", 0)
                item["skill_count"] = counts.get("skill", 0)
                item["language_count"] = counts.get("language", 0)
            self._insert_batch_audit(actor, tenant_id, batch_id, created, committed_at,
                                     repeatable_actions)
            self._fail("batch_audit", None)
            result = CommitResult(batch_id, tenant_id, "COMMITTED", len(created), created,
                                  committed_at).to_dict()
            self.conn.execute(
                """UPDATE employee_import_batches
                   SET commit_status='COMMITTED',commit_result_json=?,committed_at=?,updated_at=?,
                       commit_duration_ms=?,transaction_duration_ms=?
                   WHERE batch_id=? AND claim_token=? AND commit_status='COMMITTING'""",
                (json.dumps(result, ensure_ascii=True, separators=(",", ":")), committed_at,
                 committed_at, round((time.perf_counter() - commit_started_clock) * 1000, 3),
                 round((time.perf_counter() - transaction_started_clock) * 1000, 3),
                 batch_id, claim))
            self._fail("finalize", None)
            self.conn.commit()
        except Exception as exc:
            if self.conn.in_transaction:
                self.conn.rollback()
            self._record_failure(batch_id, tenant_id, int(user.user_id or 0), exc, committed_at)
            self.conn.execute(
                "UPDATE employee_import_batches SET commit_duration_ms=? WHERE batch_id=? AND tenant_id=?",
                (round((time.perf_counter() - commit_started_clock) * 1000, 3), batch_id, tenant_id),
            )
            self.conn.commit()
            raise
        self._cleanup_file(batch_id, batch["storage_key"])
        return result or {}

    def result(self, actor: object, *, tenant_id: int, batch_id: str) -> dict[str, Any]:
        user = self._authorize(actor, tenant_id)
        batch = self._batch(batch_id, tenant_id, int(user.user_id or 0))
        if batch["commit_status"] != "COMMITTED" or not batch["commit_result_json"]:
            raise EmployeeServiceNotFound("Hasil commit batch belum tersedia.")
        result = json.loads(batch["commit_result_json"])
        result["created_records"] = [dict(row) for row in self.conn.execute(
            """SELECT r.employee_id,r.employee_number,r.row_number,'draft' AS employment_status,0 AS is_active,
                      (SELECT COUNT(*) FROM employee_family_members f WHERE f.employee_id=r.employee_id AND f.deleted_at IS NULL) AS family_count,
                      (SELECT COUNT(*) FROM employee_emergency_contacts c WHERE c.employee_id=r.employee_id AND c.deleted_at IS NULL) AS emergency_count,
                      (SELECT COUNT(*) FROM employee_contracts c WHERE c.employee_id=r.employee_id AND c.deleted_at IS NULL) AS contract_count
                      ,(SELECT COUNT(*) FROM employee_educations e WHERE e.employee_id=r.employee_id AND e.deleted_at IS NULL) AS education_count
                      ,(SELECT COUNT(*) FROM employee_work_experiences w WHERE w.employee_id=r.employee_id AND w.deleted_at IS NULL) AS work_experience_count
                      ,(SELECT COUNT(*) FROM employee_certifications c WHERE c.employee_id=r.employee_id AND c.deleted_at IS NULL) AS certification_count
                      ,(SELECT COUNT(*) FROM employee_bank_accounts b WHERE b.employee_id=r.employee_id AND b.deleted_at IS NULL) AS bank_account_count
                      ,(SELECT COUNT(*) FROM employee_payroll_finance_profiles p WHERE p.employee_id=r.employee_id AND p.deleted_at IS NULL) AS payroll_finance_count
                      ,(SELECT COUNT(*) FROM employee_compliance_records l WHERE l.employee_id=r.employee_id AND l.deleted_at IS NULL) AS legal_compliance_count
                      ,(SELECT COUNT(*) FROM employee_additional_profiles a WHERE a.employee_id=r.employee_id AND a.deleted_at IS NULL) AS additional_profile_count
                      ,(SELECT COUNT(*) FROM employee_medical_notes m WHERE m.employee_id=r.employee_id AND m.deleted_at IS NULL) AS medical_notes_count
                      ,(SELECT COUNT(*) FROM employee_skills s WHERE s.employee_id=r.employee_id AND s.deleted_at IS NULL) AS skill_count
                      ,(SELECT COUNT(*) FROM employee_languages l WHERE l.employee_id=r.employee_id AND l.deleted_at IS NULL) AS language_count
               FROM employee_import_created_records r
               WHERE tenant_id=? AND batch_id=? ORDER BY row_number,id""", (tenant_id, batch_id)).fetchall()]
        return result

    def _revalidate(self, batch, payload, tenant_id, now, actor, validator):
        if sha256(payload).hexdigest() != batch["file_sha256"] or len(payload) != int(batch["file_size"]):
            raise EmployeeValidationError("File staging berubah sejak preview.", details={"code": "FILE_HASH_MISMATCH"})
        try:
            parsed = parse_employee_import_xlsx(payload, filename=batch["original_filename"],
                                                secret=self.secret, expected_tenant_id=tenant_id, now=now)
        except EmployeeImportParserError as exc:
            raise EmployeeValidationError(exc.message, details={"code": exc.code}) from exc
        if parsed.manifest.reference_snapshot_hash != batch["reference_snapshot_hash"]:
            raise EmployeeValidationError("Snapshot reference batch tidak konsisten.",
                                          details={"code": "REFERENCE_SNAPSHOT_MISMATCH"})
        current = EmployeeImportReferenceResolver(self.conn).resolve(tenant_id=tenant_id)
        if reference_snapshot_hash(current) != parsed.manifest.reference_snapshot_hash:
            raise EmployeeValidationError("Reference berubah sejak preview; validasi ulang diperlukan.",
                                          details={"code": "REFERENCE_SNAPSHOT_STALE"})
        issues = validator._validate_domain(parsed, actor, tenant_id)
        blocking_issues = [issue for issue in issues if issue.severity == "error"]
        if blocking_issues:
            raise EmployeeValidationError("Batch tidak lagi valid untuk commit.",
                                          details={"code": blocking_issues[0].code})
        unsupported = [sheet.name for sheet in parsed.sheets
                       if sheet.rows and sheet.name not in SUPPORTED_DATA_SHEETS
                       and sheet.name not in {"Instructions", "References"}]
        if unsupported:
            raise EmployeeValidationError("Batch berisi sheet yang belum didukung Phase 5.",
                                          details={"unsupported_sheets": sorted(unsupported)})
        employee_rows = parsed.sheet("Employees").rows
        if not employee_rows:
            raise EmployeeValidationError("Batch tidak memiliki Employee untuk di-commit.",
                                          details={"code": "BATCH_EMPTY"})
        deferred_columns = {"grade_code", "reports_to_position_code"}
        if parsed.manifest.template_version != "5":
            deferred_columns.update({"position_code", "job_level_code"})
        for row in employee_rows:
            populated = sorted(column for column in deferred_columns if row.to_dict().get(column) is not None)
            if populated:
                raise EmployeeValidationError("Batch memakai field hierarchy yang belum didukung Phase 5.",
                                              details={"unsupported_columns": populated,
                                                       "row": row.row_number})
        family_keys: set[tuple[str, str, str, str]] = set()
        for row in parsed.sheet("Family_Members").rows:
            values = row.to_dict()
            key = (str(values.get("employee_number") or "").casefold(),
                   str(values.get("relationship") or "").strip().casefold(),
                   str(values.get("full_name") or "").strip().casefold(),
                   str(values.get("birth_date") or ""))
            if key in family_keys:
                raise EmployeeValidationError("Anggota keluarga duplikat dalam batch.",
                                              details={"code": "FAMILY_DUPLICATE", "row": row.row_number})
            family_keys.add(key)
        emergency_priorities: set[tuple[str, int]] = set()
        primary_counts: dict[str, int] = {}
        for row in parsed.sheet("Emergency_Contacts").rows:
            values = row.to_dict(); number = str(values.get("employee_number") or "").casefold()
            key = (number, int(values.get("priority_order") or 1))
            if key in emergency_priorities:
                raise EmployeeValidationError("Priority kontak darurat duplikat dalam batch.",
                                              details={"code": "EMERGENCY_PRIORITY_DUPLICATE",
                                                       "row": row.row_number})
            emergency_priorities.add(key)
            if values.get("is_primary") is True:
                primary_counts[number] = primary_counts.get(number, 0) + 1
                if primary_counts[number] > 1:
                    raise EmployeeValidationError("Maksimal satu kontak darurat primary per Employee.",
                                                  details={"code": "EMERGENCY_PRIMARY_DUPLICATE",
                                                           "row": row.row_number})
        contract_keys: set[tuple[str, str]] = set()
        for row in parsed.sheet("Contracts").rows:
            values = row.to_dict()
            key = (str(values.get("employee_number") or "").casefold(),
                   str(values.get("contract_number") or "").strip().casefold())
            if key in contract_keys:
                raise EmployeeValidationError("Nomor kontrak duplikat untuk Employee yang sama.",
                                              details={"code": "CONTRACT_DUPLICATE", "row": row.row_number})
            contract_keys.add(key)
        duplicate_specs = (
            ("Educations", "EDUCATION_DUPLICATE", "Data pendidikan duplikat dalam batch.",
             ("institution_name", "education_level", "major", "graduation_year")),
            ("Work_Experiences", "WORK_EXPERIENCE_DUPLICATE", "Pengalaman kerja duplikat dalam batch.",
             ("company_name", "position_name", "start_date")),
            ("Certifications", "CERTIFICATION_DUPLICATE", "Sertifikasi duplikat dalam batch.",
             ("certification_name", "issuing_organization", "certificate_number", "issue_date")),
        )
        for sheet_name, code, message, columns in duplicate_specs:
            seen: set[tuple[str, ...]] = set()
            for row in parsed.sheet(sheet_name).rows:
                values = row.to_dict()
                key = (str(values.get("employee_number") or "").strip().casefold(),) + tuple(
                    str(values.get(column) or "").strip().casefold() for column in columns)
                if key in seen:
                    raise EmployeeValidationError(message, details={"code": code, "row": row.row_number})
                seen.add(key)
        return parsed

    def _hierarchy_plan(self, parsed: ParsedEmployeeWorkbook, tenant_id: int):
        existing_rows = self.conn.execute(
            """SELECT e.id,e.employee_number,em.supervisor_employee_id,em.manager_employee_id
               FROM employees e LEFT JOIN employee_employments em ON em.employee_id=e.id
               WHERE e.tenant_id=? AND e.deleted_at IS NULL AND COALESCE(e.is_active,0)=1""",
            (tenant_id,)).fetchall()
        id_to_number = {int(row["id"]): str(row["employee_number"]).casefold() for row in existing_rows}
        existing = {str(row["employee_number"]).casefold(): int(row["id"]) for row in existing_rows}
        graph: dict[str, set[str]] = {}
        for row in existing_rows:
            source = str(row["employee_number"]).casefold()
            graph[source] = {
                id_to_number[target] for target in (row["supervisor_employee_id"], row["manager_employee_id"])
                if target is not None and int(target) in id_to_number
            }
        batch_numbers = {
            str(row.to_dict()["employee_number"]).casefold() for row in parsed.sheet("Employees").rows
        }
        plan: dict[str, dict[str, str | None]] = {}
        allowed = set(existing) | batch_numbers
        for row in parsed.sheet("Employees").rows:
            values = row.to_dict()
            source = str(values["employee_number"]).casefold()
            supervisor = str(values.get("supervisor_employee_number") or "").strip().casefold() or None
            manager = str(values.get("manager_employee_number") or "").strip().casefold() or None
            for field, target in (("supervisor_employee_number", supervisor),
                                  ("manager_employee_number", manager)):
                if target and target not in allowed:
                    raise EmployeeValidationError("Hierarchy Employee tidak ditemukan pada tenant aktif.",
                                                  details={"field": field, "row": row.row_number})
                if target == source:
                    raise EmployeeValidationError("Employee tidak boleh menjadi atasan dirinya sendiri.",
                                                  details={"field": field, "row": row.row_number})
            plan[source] = {"supervisor": supervisor, "manager": manager}
            graph[source] = {target for target in (supervisor, manager) if target}
        self._assert_no_hierarchy_cycle(graph, batch_numbers)
        return {"plan": plan, "existing": existing}

    @staticmethod
    def _assert_no_hierarchy_cycle(graph: dict[str, set[str]], batch_numbers: set[str]):
        for start in batch_numbers:
            visiting: set[str] = set()
            visited: set[str] = set()
            def visit(node: str):
                if node in visiting:
                    raise EmployeeValidationError("Hierarchy supervisor/manager membentuk cycle.",
                                                  details={"code": "HIERARCHY_CYCLE"})
                if node in visited:
                    return
                visiting.add(node)
                for target in graph.get(node, set()):
                    visit(target)
                visiting.remove(node)
                visited.add(node)
            visit(start)

    def _apply_hierarchy(self, actor, actor_user, tenant_id, hierarchy, command_by_number,
                         created_by_number, actions):
        checker = _ImportMutationPermissionChecker(actor_user, tenant_id)
        service = EmploymentService(self.conn, permission_checker=checker,
                                    audit_hook=lambda event: actions.append(str(event.get("action") or "")))
        resolved = {**hierarchy["existing"], **created_by_number}
        for index, (number, targets) in enumerate(hierarchy["plan"].items()):
            if not targets["supervisor"] and not targets["manager"]:
                continue
            payload = asdict(command_by_number[number].employment)
            payload["supervisor_employee_id"] = resolved.get(targets["supervisor"])
            payload["manager_employee_id"] = resolved.get(targets["manager"])
            self._fail(f"hierarchy:{index}", created_by_number[number])
            service.update_employment(actor, created_by_number[number], payload)

    def _create_repeatable_children(self, actor, actor_user, tenant_id, parsed, created_by_number,
                                    actions):
        checker = _ImportMutationPermissionChecker(actor_user, tenant_id)
        audit_hook = lambda event: actions.append(str(event.get("action") or ""))
        address_service = AddressService(self.conn, permission_checker=checker, audit_hook=audit_hook)
        family_service = FamilyMemberService(self.conn, permission_checker=checker, audit_hook=audit_hook)
        emergency_service = EmergencyContactService(self.conn, permission_checker=checker, audit_hook=audit_hook)
        employment_service = EmploymentService(self.conn, permission_checker=checker, audit_hook=audit_hook)
        education_service = EducationExperienceService(
            self.conn, permission_checker=checker, audit_hook=audit_hook)
        payroll_service = PayrollFinanceService(
            self.conn, permission_checker=checker, audit_hook=audit_hook)
        legal_service = LegalComplianceService(
            self.conn, permission_checker=checker, audit_hook=audit_hook)
        additional_service = AdditionalInfoService(
            self.conn, permission_checker=checker, audit_hook=audit_hook)
        personal_service = PersonalProfileService(
            self.conn, permission_checker=checker, audit_hook=audit_hook)
        counts = {number: {"address": 1, "family": 0, "emergency": 0, "contract": 0,
                           "education": 0, "work_experience": 0, "certification": 0,
                           "bank_account": 0, "payroll_finance": 0, "legal_compliance": 0,
                           "additional_profile": 0, "medical_notes": 0,
                           "skill": 0, "language": 0}
                  for number in created_by_number}
        for index, row in enumerate(parsed.sheet("Addresses").rows):
            values = row.to_dict(); number = str(values.pop("employee_number")).casefold()
            if values.get("address_type") == "registered" and values.get("is_primary") is True:
                continue
            self._fail(f"address:{index}", created_by_number[number])
            address_service.upsert_address(actor, created_by_number[number], values)
            counts[number]["address"] += 1
        for index, row in enumerate(parsed.sheet("Family_Members").rows):
            values = row.to_dict(); number = str(values.pop("employee_number")).casefold()
            self._fail(f"family:{index}", created_by_number[number])
            family_service.upsert_member(actor, created_by_number[number], values)
            counts[number]["family"] += 1
        for index, row in enumerate(parsed.sheet("Emergency_Contacts").rows):
            values = row.to_dict(); number = str(values.pop("employee_number")).casefold()
            self._fail(f"emergency:{index}", created_by_number[number])
            emergency_service.upsert_contact(actor, created_by_number[number], values)
            counts[number]["emergency"] += 1
        for index, row in enumerate(parsed.sheet("Contracts").rows):
            values = row.to_dict(); number = str(values.pop("employee_number")).casefold()
            values.update({"contract_status": "draft", "is_active": False})
            self._fail(f"contract:{index}", created_by_number[number])
            employment_service.create_contract(actor, created_by_number[number], values)
            counts[number]["contract"] += 1
        for sheet_name, record_type, count_key, failure_prefix in (
            ("Educations", "education", "education", "education"),
            ("Work_Experiences", "experience", "work_experience", "work_experience"),
            ("Certifications", "certification", "certification", "certification"),
        ):
            for index, row in enumerate(parsed.sheet(sheet_name).rows):
                values = row.to_dict(); number = str(values.pop("employee_number")).casefold()
                if values.pop("document_id", None) is not None:
                    raise EmployeeValidationError(
                        "Dokumen tidak didukung pada import education/experience Phase 7.",
                        details={"code": "DOCUMENT_NOT_SUPPORTED", "row": row.row_number})
                values["document_id"] = None
                self._fail(f"{failure_prefix}:{index}", created_by_number[number])
                education_service.upsert_record(
                    actor, created_by_number[number], record_type, values)
                counts[number][count_key] += 1
        try:
            bank_rows = parsed.sheet("Bank_Accounts").rows
        except KeyError:
            bank_rows = ()
        for index, row in enumerate(bank_rows):
            values = row.to_dict(); number = str(values.pop("employee_number")).casefold()
            if values.pop("bank_code", None):
                raise EmployeeValidationError(
                    "bank_code belum didukung tanpa master bank aktif; gunakan bank_name_fallback.",
                    details={"code": "BANK_MASTER_UNAVAILABLE", "row": row.row_number})
            values["bank_name"] = values.pop("bank_name_fallback", None)
            values.update({"verification_status": "unverified", "document_id": None})
            self._fail(f"bank_account:{index}", created_by_number[number])
            payroll_service.upsert_bank_account(actor, created_by_number[number], values)
            counts[number]["bank_account"] += 1
        payroll_payloads: dict[str, dict[str, Any]] = {}
        for index, row in enumerate(parsed.sheet("Payroll_Finance").rows):
            values = row.to_dict(); number = str(values.pop("employee_number")).casefold()
            values["verification_status"] = "unverified"
            self._fail(f"payroll_finance:{index}", created_by_number[number])
            payroll_service.update_profile(actor, created_by_number[number], values)
            payroll_payloads[number] = values
            counts[number]["payroll_finance"] += 1
        compatibility: dict[str, dict[str, str]] = {}
        for index, row in enumerate(parsed.sheet("Legal_Compliance").rows):
            values = row.to_dict(); number = str(values.pop("employee_number")).casefold()
            values.update({"status": "pending_verification", "document_id": None})
            self._fail(f"legal_compliance:{index}", created_by_number[number])
            legal_service.upsert_record(actor, created_by_number[number], values)
            document_number = str(values.get("document_number") or "").strip()
            compliance_type = str(values.get("compliance_type") or "").strip().casefold()
            compatibility_fields = {
                "ktp": None, "npwp": "tax_number", "bpjs_kesehatan": "bpjs_health_number", "bpjs_tk": "bpjs_employment_number",
            }
            compatibility_field = compatibility_fields.get(compliance_type)
            if document_number and compliance_type == "ktp":
                compatibility.setdefault(number, {})[compliance_type] = document_number
            elif document_number and compatibility_field and import_compatibility_value_is_valid(
                compatibility_field, document_number
            ):
                compatibility.setdefault(number, {})[compliance_type] = document_number
            counts[number]["legal_compliance"] += 1
        for number, mirrors in compatibility.items():
            personal_payload: dict[str, Any] = {}
            if mirrors.get("ktp"):
                personal_payload["national_id_number"] = mirrors["ktp"]
            if mirrors.get("npwp"):
                personal_payload["tax_number"] = mirrors["npwp"]
            if personal_payload:
                personal_service.update_profile(actor, created_by_number[number], personal_payload)
            finance_payload = dict(payroll_payloads.get(number, {}))
            finance_payload.update({
                "tax_number": mirrors.get("npwp"),
                "bpjs_health_number": mirrors.get("bpjs_kesehatan"),
                "bpjs_employment_number": mirrors.get("bpjs_tk"),
                "verification_status": "unverified",
            })
            if any(finance_payload.get(field) for field in
                   ("tax_number", "bpjs_health_number", "bpjs_employment_number")):
                payroll_service.update_profile(actor, created_by_number[number], finance_payload)
        for index, row in enumerate(parsed.sheet("Additional_Profile").rows):
            values = row.to_dict(); number = str(values.pop("employee_number")).casefold()
            self._assert_no_add_on_document_input(values, row.row_number)
            self._fail(f"additional_profile:{index}", created_by_number[number])
            additional_service.update_profile(actor, created_by_number[number], values)
            counts[number]["additional_profile"] += 1
        try:
            medical_rows = parsed.sheet("Medical_Notes").rows
        except KeyError:
            medical_rows = ()
        for index, row in enumerate(medical_rows):
            values = row.to_dict(); number = str(values.pop("employee_number")).casefold()
            self._assert_no_add_on_document_input(values, row.row_number)
            self._fail(f"medical_notes:{index}", created_by_number[number])
            additional_service.update_medical(actor, created_by_number[number], values)
            counts[number]["medical_notes"] += 1
        for sheet_name, record_type, count_key, failure_prefix in (
            ("Skills", "skill", "skill", "skill"),
            ("Languages", "language", "language", "language"),
        ):
            for index, row in enumerate(parsed.sheet(sheet_name).rows):
                values = row.to_dict(); number = str(values.pop("employee_number")).casefold()
                self._assert_no_add_on_document_input(values, row.row_number)
                self._fail(f"{failure_prefix}:{index}", created_by_number[number])
                additional_service.upsert_repeatable(
                    actor, created_by_number[number], record_type, values)
                counts[number][count_key] += 1
        return counts

    @staticmethod
    def _assert_no_add_on_document_input(values: dict[str, Any], row_number: int) -> None:
        forbidden = {
            "document_id", "document_type", "storage_key", "original_filename",
            "file_name", "file_url", "file_content", "attachment",
        }
        populated = sorted(key for key in forbidden if values.get(key) is not None)
        if populated:
            raise EmployeeValidationError(
                "Document/file tidak didukung pada import Add On.",
                details={"code": "DOCUMENT_NOT_SUPPORTED", "row": row_number,
                         "unsupported_columns": populated})

    def _commands(self, parsed: ParsedEmployeeWorkbook, tenant_id: int):
        addresses: dict[str, dict[str, Any]] = {}
        for row in parsed.sheet("Addresses").rows:
            values, _warnings = prepare_import_child_payload("Addresses", row.to_dict())
            if values.get("address_type") == "registered" and values.get("is_primary") is True:
                addresses[str(values["employee_number"]).casefold()] = {
                    key: value for key, value in values.items() if key != "employee_number"}
        commands = []
        excluded = {"grade_code", "supervisor_employee_number",
                    "manager_employee_number", "reports_to_position_code"}
        if parsed.manifest.template_version != "5":
            excluded.update({"position_code", "job_level_code"})
        for row in parsed.sheet("Employees").rows:
            values = {key: value for key, value in row.to_dict().items() if key not in excluded}
            number = str(values["employee_number"])
            values, _warnings = prepare_import_employee_command(
                values, tenant_id=tenant_id,
                allow_legacy_fallback=parsed.manifest.template_version not in {"4", "5"},
            )
            if parsed.manifest.template_version == "5":
                values = resolve_import_structure_codes(self.conn, tenant_id=tenant_id, values=values)
            values["registered_address"] = addresses[number.casefold()]
            commands.append((row.row_number, number,
                             validate_draft_employee_create_command(values)))
        return commands

    def _read_staged(self, batch):
        target = self._storage_path(batch["storage_key"])
        try:
            return target.read_bytes()
        except OSError as exc:
            raise EmployeeValidationError("File staging batch tidak tersedia.",
                                          details={"code": "STAGED_FILE_MISSING"}) from exc

    def _batch(self, batch_id, tenant_id, actor_id):
        if not re.fullmatch(r"[A-Za-z0-9_-]{24,128}", str(batch_id)):
            raise EmployeeServiceNotFound("Batch import tidak ditemukan.")
        row = self.conn.execute(
            "SELECT * FROM employee_import_batches WHERE batch_id=? AND tenant_id=? AND actor_user_id=?",
            (batch_id, tenant_id, actor_id)).fetchone()
        if row is None:
            raise EmployeeServiceNotFound("Batch import tidak ditemukan.")
        return row

    @staticmethod
    def _replay(batch, key):
        if batch["commit_status"] == "COMMITTED" and batch["commit_result_json"]:
            result = json.loads(batch["commit_result_json"])
            result["idempotency_key_match"] = batch["idempotency_key"] == key
            return result
        return None

    def _record_failure(self, batch_id, tenant_id, actor_id, exc, timestamp):
        retryable = isinstance(exc, (sqlite3.DatabaseError, EmployeeCreateInvariantError, RuntimeError))
        code = getattr(exc, "code", "commit_internal_error")
        self.conn.execute(
            """UPDATE employee_import_batches SET commit_status=?,claim_token=NULL,
               commit_error_code=?,updated_at=? WHERE batch_id=? AND tenant_id=? AND actor_user_id=?
               AND commit_status != 'COMMITTED'""",
            ("FAILED_RETRYABLE" if retryable else "FAILED_FINAL", str(code)[:100], timestamp,
             batch_id, tenant_id, actor_id))
        self.conn.commit()

    def _insert_batch_audit(self, actor, tenant_id, batch_id, created, timestamp, service_actions):
        normalized = EmployeeActor.from_obj(actor)
        getter = actor.get if isinstance(actor, dict) else lambda key, default=None: getattr(actor, key, default)
        actor_email = str(getter("email", None) or f"user:{normalized.user_id}")
        repeatable_counts = {
            "family": sum(item.get("family_count", 0) for item in created),
            "emergency": sum(item.get("emergency_count", 0) for item in created),
            "contract": sum(item.get("contract_count", 0) for item in created),
            "education": sum(item.get("education_count", 0) for item in created),
            "work_experience": sum(item.get("work_experience_count", 0) for item in created),
            "certification": sum(item.get("certification_count", 0) for item in created),
            "bank_account": sum(item.get("bank_account_count", 0) for item in created),
            "payroll_finance": sum(item.get("payroll_finance_count", 0) for item in created),
            "legal_compliance": sum(item.get("legal_compliance_count", 0) for item in created),
            "additional_profile": sum(item.get("additional_profile_count", 0) for item in created),
            "medical_notes": sum(item.get("medical_notes_count", 0) for item in created),
            "skill": sum(item.get("skill_count", 0) for item in created),
            "language": sum(item.get("language_count", 0) for item in created),
        }
        details = {"source": "employee_import", "batch_id": batch_id,
                   "tenant_id": tenant_id, "created_count": len(created),
                   "employee_ids": [item["employee_id"] for item in created],
                   "repeatable_counts": {key: value for key, value in repeatable_counts.items()
                                         if value},
                   "service_actions": sorted(set(action for action in service_actions if action))}
        self.conn.execute(
            """INSERT INTO audit_logs
               (entity_type,entity_id,action,actor_email,actor_user_id,tenant_id,actor_role,
                summary,details_json,created_at)
               VALUES('employee_import_batch',NULL,'EMPLOYEE_IMPORT_BATCH_COMMIT',?,?,?,?,?,?,?)""",
            (actor_email, normalized.user_id, tenant_id, normalized.role,
             "Batch import Employee draft berhasil di-commit.",
             json.dumps(details, ensure_ascii=True, sort_keys=True, separators=(",", ":")), timestamp))

    def _cleanup_file(self, batch_id, storage_key):
        target = self._storage_path(storage_key)
        try:
            target.unlink(missing_ok=True)
        except OSError:
            return
        timestamp = self._iso(self._now())
        self.conn.execute("UPDATE employee_import_batches SET file_cleaned_at=?,updated_at=? WHERE batch_id=?",
                          (timestamp, timestamp, batch_id))
        self.conn.commit()

    def _authorize(self, actor, tenant_id):
        user = EmployeeActor.from_obj(actor)
        if not user.user_id or not user.has_any(COMMIT_PERMISSIONS):
            raise EmployeeServiceForbidden("Permission commit import Employee diperlukan.")
        if user.role not in {"owner", "hr_superadmin"} and user.tenant_id != int(tenant_id):
            raise EmployeeServiceForbidden("Batch import berada di tenant berbeda.")
        return user

    def _storage_path(self, key):
        target = (self.root / str(key)).resolve()
        if self.root != target and self.root not in target.parents:
            raise EmployeeValidationError("Storage key import tidak valid.")
        return target

    def _employee_failure(self, stage, employee_id):
        self._fail(f"employee:{stage}", employee_id)

    def _fail(self, stage, identifier):
        if self.failure_hook:
            self.failure_hook(stage, identifier)

    def _now(self):
        value = self.clock()
        if value.tzinfo is None:
            raise ValueError("Commit clock must be timezone-aware")
        return value.astimezone(timezone.utc).replace(microsecond=0)

    @staticmethod
    def _iso(value):
        return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
