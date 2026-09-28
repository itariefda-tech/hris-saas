"""Explicit, lossless migration of policy storage into Employee Capability.

This module deliberately does not import the Flask application: an old database
must be migrated before the new application is allowed to bootstrap it.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


TABLES = {
    "attendance_policies": "employee_capability_attendance_rules",
    "leave_policies": "employee_capability_leave_rules",
}
MARKER = "employee_capability_storage_migrations"
VERSION = "employee_capability_policy_storage_v1"


def _quote(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def _exists(conn, table):
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone() is not None


def _marker(conn):
    if not _exists(conn, MARKER):
        return None
    row = conn.execute(f"SELECT manifest_json FROM {MARKER} WHERE version=?", (VERSION,)).fetchone()
    return json.loads(row[0]) if row else None


def require_canonical_storage(conn):
    """Fail closed instead of silently starting with empty replacement tables."""
    legacy = any(_exists(conn, table) for table in TABLES)
    marker = _marker(conn)
    if legacy and not marker:
        raise RuntimeError(
            "Employee Capability storage migration required. Stop writers and run "
            "scripts/migrate_employee_capability_storage.py preflight/apply before startup."
        )
    if marker and any(not _exists(conn, table) for table in TABLES.values()):
        raise RuntimeError("Employee Capability canonical storage is incomplete; restore the verified backup.")


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      default=lambda item: {"bytes_hex": item.hex()} if isinstance(item, bytes) else str(item))


def _table_digest(conn, table, columns=None):
    columns = columns or [row[1] for row in conn.execute(f"PRAGMA table_info({_quote(table)})")]
    digest = hashlib.sha256()
    digest.update(_json(columns).encode())
    count = 0
    for row in conn.execute(f"SELECT {','.join(_quote(c) for c in columns)} FROM {_quote(table)} ORDER BY id"):
        digest.update(_json(tuple(row)).encode())
        digest.update(b"\n")
        count += 1
    return {"count": count, "sha256": digest.hexdigest(), "columns": columns}


def _source_manifest(conn):
    manifest = {}
    for source in TABLES:
        if not _exists(conn, source):
            continue
        schema = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (source,)).fetchone()[0]
        indexes = [tuple(row) for row in conn.execute(
            "SELECT name,sql FROM sqlite_master WHERE type='index' AND tbl_name=? AND sql IS NOT NULL ORDER BY name", (source,))]
        sequence = None
        if _exists(conn, "sqlite_sequence"):
            row = conn.execute("SELECT seq FROM sqlite_sequence WHERE name=?", (source,)).fetchone()
            sequence = row[0] if row else None
        manifest[source] = {**_table_digest(conn, source), "schema": schema, "indexes": indexes, "sequence": sequence}
    return manifest


def _database_digest(conn):
    """Verify the recovery copy contains all data, not merely the two sources."""
    digest = hashlib.sha256()
    schema = conn.execute("SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name").fetchall()
    digest.update(_json([tuple(row) for row in schema]).encode())
    for kind, table, _owner, _sql in schema:
        if kind != "table":
            continue
        columns = [row[1] for row in conn.execute(f"PRAGMA table_info({_quote(table)})")]
        selected = ",".join(_quote(column) for column in columns)
        digest.update(table.encode())
        for row in conn.execute(f"SELECT {selected} FROM {_quote(table)} ORDER BY {selected}"):
            digest.update(_json(tuple(row)).encode())
            digest.update(b"\n")
    for pragma in ("user_version", "application_id"):
        digest.update(_json(conn.execute(f"PRAGMA {pragma}").fetchone()[0]).encode())
    return digest.hexdigest()


def _dependencies(conn):
    dependencies = []
    for source in TABLES:
        if _exists(conn, source):
            for foreign_key in conn.execute(f"PRAGMA foreign_key_list({_quote(source)})"):
                if foreign_key[2] in TABLES:
                    dependencies.append({"type": "foreign_key", "name": source})
    for kind, name, table, sql in conn.execute(
        "SELECT type,name,tbl_name,sql FROM sqlite_master WHERE sql IS NOT NULL"
    ):
        if kind == "trigger" and name in {f"ec_retired_{source}_{operation}" for source in TABLES for operation in ("insert", "update", "delete")}:
            continue
        if kind in {"table", "index"} and table in TABLES:
            continue
        if any(re.search(r"\b" + re.escape(source) + r"\b", sql, re.I) for source in TABLES):
            dependencies.append({"type": kind, "name": name})
    return dependencies


def preflight_with_conn(conn):
    manifest = _source_manifest(conn)
    dependencies = _dependencies(conn)
    blockers = []
    if set(manifest) != set(TABLES):
        blockers.append("both_legacy_tables_required")
    if dependencies:
        blockers.append("legacy_sql_dependencies")
    if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        blockers.append("database_integrity_failed")
    if conn.execute("PRAGMA foreign_key_check").fetchone():
        blockers.append("foreign_key_violations")
    if not _marker(conn) and any(_exists(conn, table) for table in TABLES.values()):
        blockers.append("canonical_tables_already_exist_without_migration")
    return {
        "version": VERSION, "ready": not blockers, "blockers": blockers,
        "source_checksum": hashlib.sha256(_json(manifest).encode()).hexdigest(),
        "tables": {source: {"target": TABLES[source], "rows": data["count"], "sha256": data["sha256"]}
                   for source, data in manifest.items()},
        "dependencies": dependencies, "applied": bool(_marker(conn)),
    }


def _connect(path, *, readonly=False):
    path = Path(path).resolve(strict=True)
    conn = sqlite3.connect(path.as_uri() + ("?mode=ro" if readonly else "?mode=rw"), uri=True, timeout=30)
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def preflight(database):
    with closing(_connect(database, readonly=True)) as conn:
        conn.execute("BEGIN")
        return preflight_with_conn(conn)


def _verify_backup(database, backup_path, checksum, *, source_conn=None, expected_digest=None):
    if Path(database).resolve() == Path(backup_path).resolve() or Path(database).samefile(backup_path):
        raise ValueError("backup_must_be_a_separate_file")
    with closing(_connect(backup_path, readonly=True)) as backup:
        backup.execute("BEGIN")
        report = preflight_with_conn(backup)
        if report["applied"] or not report["ready"] or report["source_checksum"] != checksum:
            raise ValueError("backup_does_not_match_source")
        digest = _database_digest(backup)
        if expected_digest and digest != expected_digest:
            raise ValueError("recovery_backup_changed")
        if source_conn is not None and digest != _database_digest(source_conn):
            raise ValueError("backup_does_not_match_full_database")
        return digest


def _create_target(conn, source, target, data):
    # Preserve the actual source schema, constraints, defaults, and unknown
    # extension columns. No CREATE TABLE AS SELECT (which loses constraints).
    header = re.match(r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:"[^"]+"|`[^`]+`|\[[^\]]+\]|\w+)', data["schema"], re.I)
    if not header:
        raise ValueError("unsupported_table_schema")
    conn.execute("CREATE TABLE " + _quote(target) + data["schema"][header.end():])
    columns = ",".join(_quote(column) for column in data["columns"])
    conn.execute(f"INSERT INTO {_quote(target)} ({columns}) SELECT {columns} FROM {_quote(source)}")
    for name, sql in data["indexes"]:
        header = re.match(r'CREATE\s+(UNIQUE\s+)?INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:"[^"]+"|`[^`]+`|\[[^\]]+\]|\w+)\s+ON\s+(?:"[^"]+"|`[^`]+`|\[[^\]]+\]|\w+)', sql, re.I)
        if not header:
            raise ValueError("unsupported_index_schema")
        target_index = name.replace(source, target) if source in name else "ec_storage_" + name
        conn.execute("CREATE " + (header.group(1) or "") + "INDEX " + _quote(target_index)
                     + " ON " + _quote(target) + sql[header.end():])
    if data["sequence"] is not None:
        conn.execute("DELETE FROM sqlite_sequence WHERE name=?", (target,))
        conn.execute("INSERT INTO sqlite_sequence(name,seq) VALUES(?,?)", (target, data["sequence"]))
    if _table_digest(conn, target) != {key: data[key] for key in ("count", "sha256", "columns")}:
        raise ValueError("copy_verification_failed")


def apply(database, *, backup_path, expected_checksum):
    _verify_backup(database, backup_path, expected_checksum)
    conn = _connect(database)
    try:
        conn.execute("BEGIN IMMEDIATE")
        report = preflight_with_conn(conn)
        marker = _marker(conn)
        if marker and not any(_exists(conn, table) for table in TABLES):
            require_canonical_storage(conn)
            if marker["source_checksum"] != expected_checksum:
                raise ValueError("migration_checksum_mismatch")
            return {"status": "already_retired", "applied": True, "ready": True, "legacy_tables_deleted": True}
        if report["source_checksum"] != expected_checksum:
            raise ValueError("source_changed_since_preflight")
        if report["applied"]:
            require_canonical_storage(conn)
            return {**report, "status": "already_applied"}
        if not report["ready"]:
            raise ValueError("migration_blocked: " + ",".join(report["blockers"]))
        backup_digest = _verify_backup(database, backup_path, expected_checksum, source_conn=conn)
        manifest = _source_manifest(conn)
        for source, target in TABLES.items():
            _create_target(conn, source, target, manifest[source])
            # An old application must not continue to write the retired copy.
            for operation in ("insert", "update", "delete"):
                name = f"ec_retired_{source}_{operation}"
                conn.execute(f"CREATE TRIGGER {_quote(name)} BEFORE {operation.upper()} ON {_quote(source)} "
                             "BEGIN SELECT RAISE(ABORT, 'policy_storage_retired'); END")
        conn.execute(f"CREATE TABLE IF NOT EXISTS {MARKER} (version TEXT PRIMARY KEY, applied_at TEXT NOT NULL, manifest_json TEXT NOT NULL)")
        conn.execute(f"INSERT INTO {MARKER} VALUES (?,?,?)", (VERSION, datetime.now(timezone.utc).isoformat(), _json({
            "source_checksum": expected_checksum, "tables": report["tables"], "backup_digest": backup_digest,
        })))
        if conn.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("foreign_key_verification_failed")
        conn.commit()
        return {**report, "applied": True, "status": "applied", "legacy_tables_deleted": False}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def prepare_drop(database, *, backup_path):
    """Prepare guarded SQL only; execution is a separate maintenance decision."""
    with closing(_connect(database, readonly=True)) as conn:
        conn.execute("BEGIN")
        marker = _marker(conn)
        if not marker:
            raise ValueError("storage_cutover_required")
        require_canonical_storage(conn)
        report = preflight_with_conn(conn)
        if not report["ready"] or report["source_checksum"] != marker["source_checksum"]:
            raise ValueError("retirement_source_or_dependencies_changed")
        _verify_backup(database, backup_path, marker["source_checksum"], expected_digest=marker["backup_digest"])
        # Be conservative: all original rows must still exist with every value.
        # Additional canonical rows are allowed; edited originals require review.
        for source, target in TABLES.items():
            columns = _table_digest(conn, source)["columns"]
            selected = ",".join(_quote(column) for column in columns)
            missing = conn.execute(f"SELECT {selected} FROM {_quote(source)} EXCEPT SELECT {selected} FROM {_quote(target)} LIMIT 1").fetchone()
            if missing:
                raise ValueError("canonical_original_rows_changed_or_missing")
        sql = ["-- Run only in a stopped-writer maintenance window after a fresh prepare-drop.",
               "-- Abort and ROLLBACK on any error; never continue a failed script.",
               "PRAGMA foreign_keys=ON;", "BEGIN IMMEDIATE;",
               "CREATE TEMP TABLE ec_storage_drop_guard (ok INTEGER NOT NULL CHECK(ok=1));"]
        for source, target in TABLES.items():
            columns = _table_digest(conn, source)["columns"]
            selected = ",".join(_quote(column) for column in columns)
            sql.append(f"INSERT INTO ec_storage_drop_guard SELECT CASE WHEN NOT EXISTS (SELECT {selected} FROM {_quote(source)} EXCEPT SELECT {selected} FROM {_quote(target)}) THEN 1 ELSE 0 END;")
        for source in TABLES:
            for operation in ("insert", "update", "delete"):
                sql.append(f"DROP TRIGGER {_quote(f'ec_retired_{source}_{operation}')};")
            sql.append(f"DROP TABLE {_quote(source)};")
        sql.extend(["DROP TABLE ec_storage_drop_guard;", "COMMIT;", "PRAGMA integrity_check;", "PRAGMA foreign_key_check;"])
        return {"ready": True, "source_checksum": report["source_checksum"], "sql": "\n".join(sql)}
