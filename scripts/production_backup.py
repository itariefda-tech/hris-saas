#!/usr/bin/env python3
"""Provider-neutral production snapshot, transfer, verification, and rehearsal."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tarfile
import tempfile
from datetime import datetime, timezone


REQUIRED_FILE_ROOTS = ("uploads", "generated", "employee-imports")
ARCHIVE_PREFIX = "hris-backup-"
os.umask(0o077)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _snapshot_database(source: Path, destination: Path) -> dict:
    if not source.is_file() or source.is_symlink():
        raise RuntimeError(f"SQLite source tidak valid: {source}")
    source_conn = sqlite3.connect(f"file:{source}?mode=ro", uri=True, timeout=30)
    target_conn = sqlite3.connect(destination)
    try:
        source_conn.backup(target_conn)
        integrity = str(target_conn.execute("PRAGMA integrity_check").fetchone()[0])
        foreign_keys = len(target_conn.execute("PRAGMA foreign_key_check").fetchall())
    finally:
        target_conn.close()
        source_conn.close()
    if integrity != "ok":
        raise RuntimeError(f"Snapshot SQLite gagal integrity_check: {integrity}")
    os.chmod(destination, 0o600)
    return {
        "integrity_check": integrity,
        "foreign_key_violations": foreign_keys,
        "sha256": _sha256(destination),
        "bytes": destination.stat().st_size,
    }


def _reject_symlinks(root: Path) -> None:
    for path in root.rglob("*"):
        if path.is_symlink():
            raise RuntimeError(f"Symlink tidak diizinkan dalam backup root: {path}")


def _file_manifest(snapshot_root: Path) -> list[dict]:
    rows = []
    for path in sorted(item for item in snapshot_root.rglob("*") if item.is_file()):
        rows.append(
            {
                "path": path.relative_to(snapshot_root).as_posix(),
                "bytes": path.stat().st_size,
                "sha256": _sha256(path),
            }
        )
    return rows


def _filesystem_target(target: str) -> Path | None:
    if not target.startswith("file:"):
        return None
    destination = Path(target[5:]).expanduser()
    if not destination.is_absolute():
        raise RuntimeError("file: backup target wajib absolute path")
    return destination.resolve()


def _transfer(archive: Path, checksum_file: Path, target: str) -> dict:
    filesystem = _filesystem_target(target)
    if filesystem is not None:
        filesystem.mkdir(parents=True, exist_ok=True)
        destination = filesystem / archive.name
        partial = filesystem / f".{archive.name}.partial"
        shutil.copy2(archive, partial)
        if _sha256(partial) != _sha256(archive):
            partial.unlink(missing_ok=True)
            raise RuntimeError("Checksum transfer filesystem tidak cocok")
        os.replace(partial, destination)
        shutil.copy2(checksum_file, filesystem / checksum_file.name)
        return {"transport": "filesystem", "destination": str(destination), "verified": True}

    if target.startswith("rclone:"):
        if shutil.which("rclone") is None:
            raise RuntimeError("rclone tidak tersedia")
        remote_dir = target[len("rclone:") :].rstrip("/")
        if not remote_dir or ":" not in remote_dir:
            raise RuntimeError("Target rclone harus berbentuk rclone:remote:path")
        remote_archive = f"{remote_dir}/{archive.name}"
        remote_checksum = f"{remote_dir}/{checksum_file.name}"
        subprocess.run(["rclone", "copyto", str(archive), remote_archive], check=True)
        subprocess.run(["rclone", "copyto", str(checksum_file), remote_checksum], check=True)
        with tempfile.TemporaryDirectory(prefix="hris-rclone-verify-") as temp_name:
            downloaded = Path(temp_name) / archive.name
            subprocess.run(["rclone", "copyto", remote_archive, str(downloaded)], check=True)
            if _sha256(downloaded) != _sha256(archive):
                raise RuntimeError("Remote archive checksum tidak cocok")
        observed = subprocess.run(
            ["rclone", "cat", remote_checksum], check=True, capture_output=True, text=True
        ).stdout.strip()
        expected = checksum_file.read_text(encoding="utf-8").strip()
        if observed != expected:
            raise RuntimeError("Remote checksum sidecar tidak cocok")
        return {"transport": "rclone", "destination": remote_archive, "verified": True}

    raise RuntimeError("Target harus file:/absolute/path atau rclone:remote:path")


def _apply_local_retention(staging_dir: Path, keep: int) -> int:
    if keep < 1:
        return 0
    archives = sorted(
        staging_dir.glob(f"{ARCHIVE_PREFIX}*.tar.gz"),
        key=lambda item: item.stat().st_mtime,
        reverse=True,
    )
    removed = 0
    for archive in archives[keep:]:
        checksum = archive.with_name(f"{archive.name}.sha256")
        archive.unlink()
        checksum.unlink(missing_ok=True)
        removed += 1
    return removed


def create_backup(data_dir: Path, staging_dir: Path, target: str, retention: int) -> dict:
    if retention < 1:
        raise RuntimeError("Local retention count wajib minimal 1")
    data_dir = data_dir.resolve()
    staging_dir = staging_dir.resolve()
    filesystem_target = _filesystem_target(target)
    if filesystem_target is not None and (
        filesystem_target == data_dir or data_dir in filesystem_target.parents
    ):
        raise RuntimeError("Off-host filesystem target tidak boleh berada di dalam data directory")
    database = data_dir / "presensi.db"
    for name in REQUIRED_FILE_ROOTS:
        root = data_dir / name
        if not root.is_dir():
            raise RuntimeError(f"Persistent file root tidak tersedia: {root}")
        _reject_symlinks(root)
    staging_dir.mkdir(parents=True, exist_ok=True)

    lock_path = staging_dir / ".production-backup.lock"
    with lock_path.open("a+", encoding="utf-8") as lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Backup lain sedang berjalan") from exc

        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        archive = staging_dir / f"{ARCHIVE_PREFIX}{stamp}.tar.gz"
        if archive.exists():
            raise RuntimeError(f"Archive target sudah ada: {archive}")

        print("BACKUP START")
        with tempfile.TemporaryDirectory(prefix=".snapshot-", dir=staging_dir) as temp_name:
            snapshot_root = Path(temp_name) / "snapshot"
            snapshot_root.mkdir()
            database_result = _snapshot_database(database, snapshot_root / "presensi.db")
            print("Database snapshot   PASS")

            for name in REQUIRED_FILE_ROOTS:
                shutil.copytree(data_dir / name, snapshot_root / name)
            print("Files snapshot      PASS")

            manifest = {
                "created_at": datetime.now(timezone.utc).isoformat(),
                "database": database_result,
                "files": _file_manifest(snapshot_root),
            }
            (snapshot_root / "manifest.json").write_text(
                json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
            )
            partial_archive = staging_dir / f".{archive.name}.partial"
            with tarfile.open(partial_archive, "w:gz") as bundle:
                bundle.add(snapshot_root, arcname="snapshot", recursive=True)
            os.replace(partial_archive, archive)
            os.chmod(archive, 0o600)

        archive_checksum = _sha256(archive)
        checksum_file = archive.with_name(f"{archive.name}.sha256")
        checksum_file.write_text(f"{archive_checksum}  {archive.name}\n", encoding="utf-8")
        os.chmod(checksum_file, 0o600)
        print("Integrity           PASS")
        transfer = _transfer(archive, checksum_file, target)
        print("Transfer            PASS")
        print("Remote verification PASS")
        removed = _apply_local_retention(staging_dir, retention)
        print("BACKUP COMPLETE")
        return {
            "archive": str(archive),
            "sha256": archive_checksum,
            "database": database_result,
            "file_count": len(manifest["files"]),
            "transfer": transfer,
            "local_retention_count": retention,
            "local_archives_removed": removed,
        }


def _safe_extract(archive: Path, destination: Path) -> None:
    destination = destination.resolve()
    with tarfile.open(archive, "r:gz") as bundle:
        for member in bundle.getmembers():
            target = (destination / member.name).resolve()
            if target != destination and destination not in target.parents:
                raise RuntimeError("Archive memiliki path traversal")
            if member.issym() or member.islnk():
                raise RuntimeError("Archive symlink tidak diizinkan")
        bundle.extractall(destination)


def verify_archive(archive: Path) -> dict:
    archive = archive.resolve()
    checksum_file = archive.with_name(f"{archive.name}.sha256")
    expected = checksum_file.read_text(encoding="utf-8").split()[0]
    observed = _sha256(archive)
    if expected != observed:
        raise RuntimeError("Archive checksum tidak cocok")
    with tempfile.TemporaryDirectory(prefix="hris-backup-verify-") as temp_name:
        restore_root = Path(temp_name)
        _safe_extract(archive, restore_root)
        snapshot = restore_root / "snapshot"
        database = snapshot / "presensi.db"
        connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
        try:
            integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            connection.close()
        if integrity != "ok":
            raise RuntimeError(f"Restored database integrity gagal: {integrity}")
        manifest = json.loads((snapshot / "manifest.json").read_text(encoding="utf-8"))
        for row in manifest["files"]:
            path = snapshot / row["path"]
            if not path.is_file() or _sha256(path) != row["sha256"]:
                raise RuntimeError(f"Restored file gagal verification: {row['path']}")
    return {"archive_sha256": observed, "integrity_check": integrity, "verified": True}


def rehearse(workdir: Path | None = None) -> dict:
    context = tempfile.TemporaryDirectory(prefix="hris-release-rehearsal-", dir=workdir)
    try:
        root = Path(context.name)
        data_dir = root / "data"
        staging = root / "staging"
        remote = root / "remote"
        data_dir.mkdir()
        for name in REQUIRED_FILE_ROOTS:
            target = data_dir / name
            target.mkdir()
            (target / "sample.txt").write_text(f"sample:{name}\n", encoding="utf-8")
        connection = sqlite3.connect(data_dir / "presensi.db")
        connection.execute("CREATE TABLE rehearsal (id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
        connection.execute("INSERT INTO rehearsal (value) VALUES ('restore-ready')")
        connection.commit()
        connection.close()

        backup = create_backup(data_dir, staging, f"file:{remote.resolve()}", retention=7)
        remote_archive = Path(backup["transfer"]["destination"])
        verification = verify_archive(remote_archive)

        disposable_target = root / "restored"
        disposable_target.mkdir()
        (disposable_target / "remove-before-restore").write_text("disposable", encoding="utf-8")
        shutil.rmtree(disposable_target)
        disposable_target.mkdir()
        _safe_extract(remote_archive, disposable_target)
        restored = disposable_target / "snapshot"
        connection = sqlite3.connect(f"file:{restored / 'presensi.db'}?mode=ro", uri=True)
        try:
            value = connection.execute("SELECT value FROM rehearsal").fetchone()[0]
        finally:
            connection.close()
        samples = all((restored / name / "sample.txt").is_file() for name in REQUIRED_FILE_ROOTS)
        if value != "restore-ready" or not samples:
            raise RuntimeError("Disposable restore content tidak lengkap")
        return {"ok": True, "database_value": value, "sample_files_exist": samples, **verification}
    finally:
        context.cleanup()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    backup_parser = subparsers.add_parser("backup")
    backup_parser.add_argument("--data-dir", default="/opt/hris-saas-data")
    backup_parser.add_argument("--staging-dir", default="/opt/hris-saas-data/offsite-staging")
    backup_parser.add_argument("--target", required=True, help="file:/absolute/path atau rclone:remote:path")
    backup_parser.add_argument(
        "--local-retention-count",
        type=int,
        default=int(os.environ.get("BACKUP_LOCAL_RETENTION_COUNT", "7")),
    )
    verify_parser = subparsers.add_parser("verify")
    verify_parser.add_argument("--archive", required=True)
    rehearsal_parser = subparsers.add_parser("rehearse")
    rehearsal_parser.add_argument("--workdir", default=None)
    args = parser.parse_args()

    if args.command == "backup":
        result = create_backup(
            Path(args.data_dir), Path(args.staging_dir), args.target, args.local_retention_count
        )
    elif args.command == "verify":
        result = verify_archive(Path(args.archive))
    else:
        result = rehearse(Path(args.workdir).resolve() if args.workdir else None)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
