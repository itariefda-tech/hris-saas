#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from services.assignment_identity_migration import (  # noqa: E402
    AssignmentIdentityMigration,
)


ACKNOWLEDGEMENT = "ASSIGNMENT-PHASE-C"


def _json(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=True, indent=2, sort_keys=True))


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _connect(path: Path, *, read_only: bool) -> sqlite3.Connection:
    if not path.is_file():
        raise ValueError(f"Database tidak ditemukan: {path}")
    if read_only:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=60)
    else:
        conn = sqlite3.connect(str(path), timeout=60)
    conn.row_factory = sqlite3.Row
    return conn


def _operational_counts(conn: sqlite3.Connection) -> dict[str, int | None]:
    counts: dict[str, int | None] = {}
    for table in (
        "tenants",
        "employees",
        "users",
        "assignments",
        "pending_employee_assignments",
        "employee_account_provisionings",
        "employee_rosters",
        "attendance",
        "attendance_events",
        "timesheets",
        "overtime_requests",
        "payroll_records",
        "pkwt_contracts",
    ):
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (table,),
        ).fetchone()
        counts[table] = (
            int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
            if exists
            else None
        )
    return counts


def _database_report(conn: sqlite3.Connection) -> dict[str, Any]:
    integrity = str(conn.execute("PRAGMA integrity_check").fetchone()[0])
    preview = AssignmentIdentityMigration(conn).cutover_preview()
    return {
        "integrity": integrity,
        "operational_counts": _operational_counts(conn),
        "cutover": preview,
    }


def _preview(database: Path) -> dict[str, Any]:
    conn = _connect(database, read_only=True)
    try:
        report = _database_report(conn)
    finally:
        conn.close()
    return {
        "mode": "PREVIEW",
        "database": str(database),
        "ready": bool(report["integrity"] == "ok" and report["cutover"]["ready"]),
        **report,
    }


def _create_verified_backup(
    source: sqlite3.Connection,
    *,
    source_path: Path,
    backup_path: Path,
    expected_source_checksum: str,
) -> dict[str, Any]:
    if backup_path.exists():
        raise ValueError(f"Backup target sudah ada dan tidak akan ditimpa: {backup_path}")
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    partial_path = backup_path.with_name(f".{backup_path.name}.partial")
    if partial_path.exists():
        raise ValueError(f"Partial backup sudah ada; audit terlebih dahulu: {partial_path}")
    target = sqlite3.connect(str(partial_path))
    try:
        source.backup(target)
        target.row_factory = sqlite3.Row
        report = _database_report(target)
    finally:
        target.close()
    if report["integrity"] != "ok":
        raise ValueError(f"Backup integrity_check gagal: {report['integrity']}")
    if report["cutover"]["source_checksum"] != expected_source_checksum:
        raise ValueError("Checksum backup tidak sama dengan preview live database.")
    partial_path.rename(backup_path)
    source_stat = source_path.stat()
    os.chown(backup_path, source_stat.st_uid, source_stat.st_gid)
    os.chmod(backup_path, 0o600)
    return {
        "path": str(backup_path),
        "sha256": _sha256_file(backup_path),
        "bytes": backup_path.stat().st_size,
        "mode": oct(backup_path.stat().st_mode & 0o777),
        "integrity": report["integrity"],
        "source_checksum": report["cutover"]["source_checksum"],
        "foreign_key_baseline_fingerprint": report["cutover"][
            "foreign_key_baseline_fingerprint"
        ],
        "foreign_key_violation_count": report["cutover"][
            "foreign_key_violation_count"
        ],
        "operational_counts": report["operational_counts"],
    }


def _apply(args: argparse.Namespace) -> dict[str, Any]:
    if args.acknowledge_non_disposable != ACKNOWLEDGEMENT:
        raise ValueError(
            f"Apply memerlukan --acknowledge-non-disposable {ACKNOWLEDGEMENT}."
        )
    if not args.application_stopped:
        raise ValueError("Apply memerlukan --application-stopped.")
    database = Path(args.database)
    backup_path = Path(args.backup_file)
    if database.resolve() == backup_path.resolve():
        raise ValueError("Database live dan backup tidak boleh memakai path yang sama.")
    conn = _connect(database, read_only=False)
    try:
        before = _database_report(conn)
        preview = before["cutover"]
        if before["integrity"] != "ok" or not preview["ready"]:
            raise ValueError("Live database belum lolos integrity/Phase C preview.")
        if args.expected_checksum != preview["source_checksum"]:
            raise ValueError("Checksum live database berubah sejak preview; apply dibatalkan.")
        backup = _create_verified_backup(
            conn,
            source_path=database,
            backup_path=backup_path,
            expected_source_checksum=args.expected_checksum,
        )
        result = AssignmentIdentityMigration(conn).apply(
            expected_source_checksum=args.expected_checksum,
            preserve_existing_foreign_key_baseline=True,
        )
        after = _database_report(conn)
        if after["integrity"] != "ok":
            raise RuntimeError(f"Post-cutover integrity_check gagal: {after['integrity']}")
        if before["operational_counts"] != after["operational_counts"]:
            raise RuntimeError("Operational row count berubah selama schema cutover.")
        if (
            preview["foreign_key_baseline_fingerprint"]
            != after["cutover"]["foreign_key_baseline_fingerprint"]
        ):
            raise RuntimeError("Foreign-key baseline fingerprint berubah selama cutover.")
        if not after["cutover"]["already_applied"]:
            raise RuntimeError("Target schema Phase C belum aktif setelah apply.")
    finally:
        conn.close()
    return {
        "mode": "APPLY",
        "status": result["status"],
        "database": str(database),
        "backup": backup,
        "before": before,
        "migration": result,
        "after": after,
        "recovery": {
            "automatic_restore": False,
            "instruction": "Stop application, verify backup SHA/integrity, then restore the verified backup only after an explicit recovery decision.",
        },
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Guarded Assignment Phase C SQLite cutover utility."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    preview = subparsers.add_parser("preview", help="Read-only Phase C inventory.")
    preview.add_argument("--database", required=True)

    apply_parser = subparsers.add_parser(
        "apply", help="Create a verified backup and atomically apply Phase C."
    )
    apply_parser.add_argument("--database", required=True)
    apply_parser.add_argument("--backup-file", required=True)
    apply_parser.add_argument("--expected-checksum", required=True)
    apply_parser.add_argument("--application-stopped", action="store_true")
    apply_parser.add_argument("--acknowledge-non-disposable", required=True)
    return parser


def main() -> int:
    parser = _build_parser()
    args = parser.parse_args()
    try:
        payload = (
            _preview(Path(args.database))
            if args.command == "preview"
            else _apply(args)
        )
    except Exception as exc:
        details = exc.args[1] if len(exc.args) > 1 and isinstance(exc.args[1], dict) else None
        _json(
            {
                "status": "BLOCKED",
                "error": str(exc.args[0] if exc.args else exc),
                "details": details,
            }
        )
        return 1
    _json(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
