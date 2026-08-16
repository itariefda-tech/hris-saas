"""Operator-safe diagnostics and recovery for Employee import batches."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import re
import sqlite3
import tempfile
from typing import Any

from .errors import EmployeeServiceNotFound, EmployeeValidationError
from .import_validation import ensure_employee_import_phase4_schema


class EmployeeImportOperationsService:
    def __init__(self, conn: sqlite3.Connection, *, storage_root: str | Path, clock=None):
        self.conn = conn
        self.root = Path(storage_root).resolve()
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        ensure_employee_import_phase4_schema(conn)

    def stale_committing_report(self, *, stale_minutes: int = 15) -> dict[str, Any]:
        threshold = self._threshold(stale_minutes)
        rows = self.conn.execute(
            """SELECT batch_id,tenant_id,actor_user_id,commit_started_at,updated_at,
                      commit_result_json,storage_key,file_sha256,file_size
               FROM employee_import_batches
               WHERE commit_status='COMMITTING' AND COALESCE(commit_started_at,updated_at) <= ?
               ORDER BY COALESCE(commit_started_at,updated_at),batch_id""",
            (threshold,),
        ).fetchall()
        items = [self._diagnose(dict(row)) for row in rows]
        return {"ok": True, "threshold": threshold, "count": len(items), "items": items}

    def recover_stale_committing(
        self,
        *,
        batch_id: str,
        tenant_id: int,
        stale_minutes: int = 15,
        apply: bool = False,
    ) -> dict[str, Any]:
        if not re.fullmatch(r"[A-Za-z0-9_-]{24,128}", str(batch_id or "")):
            raise EmployeeServiceNotFound("Batch import tidak ditemukan.")
        threshold = self._threshold(stale_minutes)
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            row = self.conn.execute(
                """SELECT batch_id,tenant_id,actor_user_id,commit_started_at,updated_at,
                          commit_result_json,storage_key,file_sha256,file_size
                   FROM employee_import_batches
                   WHERE batch_id=? AND tenant_id=? AND commit_status='COMMITTING'
                     AND COALESCE(commit_started_at,updated_at) <= ?""",
                (batch_id, int(tenant_id), threshold),
            ).fetchone()
            if row is None:
                raise EmployeeServiceNotFound("Batch COMMITTING stale tidak ditemukan.")
            diagnosis = self._diagnose(dict(row))
            if diagnosis["recovery_action"] != "RESET_RETRYABLE":
                self.conn.rollback()
                return {"ok": False, "applied": False, **diagnosis}
            if not apply:
                self.conn.rollback()
                return {"ok": True, "applied": False, **diagnosis}
            timestamp = self._iso(self._now())
            updated = self.conn.execute(
                """UPDATE employee_import_batches
                   SET commit_status='FAILED_RETRYABLE',claim_token=NULL,
                       commit_error_code='STALE_COMMITTING_RECOVERED',updated_at=?
                   WHERE batch_id=? AND tenant_id=? AND commit_status='COMMITTING'
                     AND COALESCE(commit_started_at,updated_at) <= ?""",
                (timestamp, batch_id, int(tenant_id), threshold),
            ).rowcount
            if updated != 1:
                raise EmployeeValidationError("Batch berubah selama recovery; ulangi diagnosis.")
            self.conn.commit()
            return {"ok": True, "applied": True, **diagnosis}
        except Exception:
            if self.conn.in_transaction:
                self.conn.rollback()
            raise

    def rollout_report(
        self,
        *,
        tenant_id: int,
        feature_state: dict[str, Any] | None = None,
        stale_minutes: int = 15,
    ) -> dict[str, Any]:
        tenant_id = int(tenant_id)
        threshold = self._threshold(stale_minutes)
        row = self.conn.execute(
            """SELECT COUNT(*) AS total_batches,
                      SUM(CASE WHEN status='READY' THEN 1 ELSE 0 END) AS ready_batches,
                      SUM(CASE WHEN status='INVALID' THEN 1 ELSE 0 END) AS invalid_batches,
                      SUM(CASE WHEN status='EXPIRED' THEN 1 ELSE 0 END) AS expired_batches,
                      SUM(CASE WHEN commit_status='COMMITTED' THEN 1 ELSE 0 END) AS committed_batches,
                      SUM(CASE WHEN commit_status IN ('FAILED_RETRYABLE','FAILED_FINAL') THEN 1 ELSE 0 END) AS failed_batches,
                      SUM(CASE WHEN commit_status='COMMITTING'
                                   AND COALESCE(commit_started_at,updated_at) <= ? THEN 1 ELSE 0 END) AS stale_committing_batches,
                      SUM(CASE WHEN commit_status!='COMMITTED' AND status!='EXPIRED'
                                   AND expires_at <= ? THEN 1 ELSE 0 END) AS cleanup_due_batches,
                      COALESCE(SUM(CASE WHEN commit_status='COMMITTED' THEN employee_count ELSE 0 END),0) AS committed_employees,
                      AVG(validation_duration_ms) AS avg_validation_duration_ms,
                      MAX(validation_duration_ms) AS max_validation_duration_ms,
                      AVG(CASE WHEN commit_status='COMMITTED' THEN commit_duration_ms END) AS avg_commit_duration_ms,
                      MAX(CASE WHEN commit_status='COMMITTED' THEN commit_duration_ms END) AS max_commit_duration_ms,
                      MAX(CASE WHEN commit_status='COMMITTED' THEN transaction_duration_ms END) AS max_transaction_duration_ms
               FROM employee_import_batches WHERE tenant_id=?""",
            (threshold, self._iso(self._now()), tenant_id),
        ).fetchone()
        values = dict(row)
        total = int(values.get("total_batches") or 0)
        failed = int(values.get("failed_batches") or 0)
        audit_count = int(self.conn.execute(
            """SELECT COUNT(*) FROM audit_logs
               WHERE tenant_id=? AND action='EMPLOYEE_IMPORT_BATCH_COMMIT'""",
            (tenant_id,),
        ).fetchone()[0])
        alerts: list[dict[str, str]] = []
        if int(values.get("stale_committing_batches") or 0):
            alerts.append({
                "severity": "error", "code": "STALE_COMMITTING",
                "action": "Jalankan employee-import-stale-report lalu recovery dry-run.",
            })
        if int(values.get("cleanup_due_batches") or 0):
            alerts.append({
                "severity": "warning", "code": "CLEANUP_DUE",
                "action": "Jalankan employee-import-cleanup dan review private staging.",
            })
        if failed:
            alerts.append({
                "severity": "warning", "code": "COMMIT_FAILURE_PRESENT",
                "action": "Review commit_error_code dan audit batch sebelum rollout dilanjutkan.",
            })
        if float(values.get("max_validation_duration_ms") or 0) >= 30_000:
            alerts.append({
                "severity": "warning", "code": "VALIDATION_BUDGET_EXCEEDED",
                "action": "Tahan kenaikan limit dan ulang benchmark pada environment target.",
            })
        if float(values.get("max_commit_duration_ms") or 0) >= 30_000:
            alerts.append({
                "severity": "warning", "code": "COMMIT_BUDGET_EXCEEDED",
                "action": "Tahan rollout dan review durasi transaksi database.",
            })
        committed = int(values.get("committed_batches") or 0)
        if committed and audit_count < committed:
            alerts.append({
                "severity": "error", "code": "COMMIT_AUDIT_MISSING",
                "action": "Hentikan rollout dan reconcile batch committed dengan audit log.",
            })
        return {
            "ok": True,
            "tenant_id": tenant_id,
            "feature": dict(feature_state or {}),
            "generated_at": self._iso(self._now()),
            "limits": {"employees": 500, "child_rows": 2500, "file_bytes": 10 * 1024 * 1024},
            "batches": {
                key: int(values.get(key) or 0)
                for key in (
                    "total_batches", "ready_batches", "invalid_batches", "expired_batches",
                    "committed_batches", "failed_batches", "stale_committing_batches",
                    "cleanup_due_batches", "committed_employees",
                )
            },
            "metrics_ms": {
                key: (round(float(values[key]), 3) if values.get(key) is not None else None)
                for key in (
                    "avg_validation_duration_ms", "max_validation_duration_ms",
                    "avg_commit_duration_ms", "max_commit_duration_ms",
                    "max_transaction_duration_ms",
                )
            },
            "error_rate": round(failed / total, 6) if total else 0.0,
            "commit_audit_count": audit_count,
            "alerts": alerts,
            "ready_for_pilot_review": bool(
                feature_state
                and feature_state.get("enabled")
                and int(values.get("stale_committing_batches") or 0) == 0
                and int(values.get("cleanup_due_batches") or 0) == 0
                and failed == 0
                and not alerts
            ),
        }

    def backup_restore_rehearsal(self, *, tenant_id: int) -> dict[str, Any]:
        """Exercise SQLite online backup and restore using disposable local files."""
        tenant_id = int(tenant_id)
        tracked_tables = (
            "employees", "employee_import_batches", "employee_import_issues",
            "employee_import_created_records", "audit_logs",
        )
        before = {
            table: int(self.conn.execute(
                f"SELECT COUNT(*) FROM {table} WHERE tenant_id=?", (tenant_id,)
            ).fetchone()[0])
            for table in tracked_tables
        }
        with tempfile.TemporaryDirectory(prefix="employee-import-restore-") as directory:
            backup_path = Path(directory) / "backup.sqlite3"
            restored_path = Path(directory) / "restored.sqlite3"
            backup_conn = sqlite3.connect(backup_path)
            try:
                self.conn.backup(backup_conn)
            finally:
                backup_conn.close()
            source_backup = sqlite3.connect(backup_path)
            restored_conn = sqlite3.connect(restored_path)
            try:
                source_backup.backup(restored_conn)
                integrity = str(restored_conn.execute("PRAGMA integrity_check").fetchone()[0])
                foreign_key_errors = len(restored_conn.execute("PRAGMA foreign_key_check").fetchall())
                after = {
                    table: int(restored_conn.execute(
                        f"SELECT COUNT(*) FROM {table} WHERE tenant_id=?", (tenant_id,)
                    ).fetchone()[0])
                    for table in tracked_tables
                }
            finally:
                restored_conn.close()
                source_backup.close()
        counts_match = before == after
        return {
            "ok": integrity == "ok" and foreign_key_errors == 0 and counts_match,
            "tenant_id": tenant_id,
            "integrity_check": integrity,
            "foreign_key_errors": foreign_key_errors,
            "counts_match": counts_match,
            "tenant_row_counts": after,
            "disposable_restore": True,
            "production_environment_proven": False,
        }

    def _diagnose(self, row: dict[str, Any]) -> dict[str, Any]:
        batch_id = str(row["batch_id"])
        created_count = int(self.conn.execute(
            "SELECT COUNT(*) FROM employee_import_created_records WHERE tenant_id=? AND batch_id=?",
            (int(row["tenant_id"]), batch_id),
        ).fetchone()[0])
        audit_count = int(self.conn.execute(
            """SELECT COUNT(*) FROM audit_logs
               WHERE tenant_id=? AND action='EMPLOYEE_IMPORT_BATCH_COMMIT'
                 AND details_json LIKE ?""",
            (int(row["tenant_id"]), f'%"batch_id":"{batch_id}"%'),
        ).fetchone()[0])
        target = self._storage_path(str(row["storage_key"]))
        storage_ok = False
        if target.is_file():
            payload = target.read_bytes()
            storage_ok = (
                len(payload) == int(row["file_size"])
                and sha256(payload).hexdigest() == str(row["file_sha256"])
            )
        has_commit_evidence = bool(row.get("commit_result_json")) or created_count > 0 or audit_count > 0
        if has_commit_evidence:
            action = "MANUAL_RECONCILIATION_REQUIRED"
            reason = "Created record, result, atau audit commit ditemukan."
        elif not storage_ok:
            action = "BLOCKED_STORAGE_MISSING_OR_CHANGED"
            reason = "File staging tidak tersedia atau hash berubah."
        else:
            action = "RESET_RETRYABLE"
            reason = "Tidak ada evidence mutation dan staging masih utuh."
        return {
            "batch_id": batch_id,
            "tenant_id": int(row["tenant_id"]),
            "actor_user_id": int(row["actor_user_id"]),
            "commit_started_at": row.get("commit_started_at"),
            "created_record_count": created_count,
            "batch_audit_count": audit_count,
            "storage_ok": storage_ok,
            "recovery_action": action,
            "reason": reason,
        }

    def _storage_path(self, key: str) -> Path:
        target = (self.root / key).resolve()
        if self.root != target and self.root not in target.parents:
            raise EmployeeValidationError("Storage key import tidak valid.")
        return target

    def _threshold(self, stale_minutes: int) -> str:
        minutes = max(5, min(int(stale_minutes), 1440))
        return self._iso(self._now() - timedelta(minutes=minutes))

    def _now(self) -> datetime:
        value = self.clock()
        if value.tzinfo is None:
            raise ValueError("Operations clock must be timezone-aware")
        return value.astimezone(timezone.utc).replace(microsecond=0)

    @staticmethod
    def _iso(value: datetime) -> str:
        return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
