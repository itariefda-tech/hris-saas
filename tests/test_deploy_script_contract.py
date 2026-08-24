import os
from pathlib import Path
import shlex
import sqlite3
import subprocess


ROOT = Path(__file__).resolve().parents[1]
DEPLOY_SCRIPT = ROOT / "deploy.sh"


def test_deploy_script_is_executable_and_valid_bash():
    assert os.access(DEPLOY_SCRIPT, os.X_OK)
    subprocess.run(["bash", "-n", str(DEPLOY_SCRIPT)], check=True)


def test_deploy_script_preserves_release_and_database_guardrails():
    source = DEPLOY_SCRIPT.read_text(encoding="utf-8")

    assert "git pull --ff-only origin main" in source
    assert "source.backup(target)" in source
    assert "PRAGMA integrity_check" in source
    assert "PRAGMA foreign_key_check" in source
    assert 'release_image="$IMAGE_NAME:$release_sha"' in source
    assert "rollback_application" in source
    assert "database tidak di-restore otomatis" in source
    assert "script tidak menjalankan migration/cutover domain" in source

    assert 'cp "$DB_FILE"' not in source
    assert 'docker build -t "$IMAGE_NAME:latest"' not in source
    assert "git reset --hard" not in source
    assert "git clean" not in source
    assert "docker volume prune" not in source


def test_deploy_database_backup_is_consistent_and_fk_delta_is_enforced(tmp_path):
    database = tmp_path / "source.db"
    backup = tmp_path / "backup.db"
    connection = sqlite3.connect(database)
    connection.executescript(
        """
        PRAGMA foreign_keys = OFF;
        CREATE TABLE parents (id INTEGER PRIMARY KEY);
        CREATE TABLE children (
            id INTEGER PRIMARY KEY,
            parent_id INTEGER NOT NULL REFERENCES parents(id)
        );
        INSERT INTO children (id, parent_id) VALUES (1, 999);
        """
    )
    connection.commit()
    connection.close()

    script = shlex.quote(str(DEPLOY_SCRIPT))
    source = shlex.quote(str(database))
    destination = shlex.quote(str(backup))
    result = subprocess.run(
        ["bash", "-c", f"source {script}; create_consistent_db_backup {source} {destination}"],
        check=True,
        capture_output=True,
        text=True,
    )

    assert result.stdout.strip() == "1"
    assert backup.exists()
    assert backup.stat().st_mode & 0o777 == 0o600
    subprocess.run(
        ["bash", "-c", f"source {script}; validate_live_database {source} 1"],
        check=True,
    )

    connection = sqlite3.connect(database)
    connection.execute("INSERT INTO children (id, parent_id) VALUES (2, 998)")
    connection.commit()
    connection.close()
    failed = subprocess.run(
        ["bash", "-c", f"source {script}; validate_live_database {source} 1"],
        capture_output=True,
        text=True,
    )

    assert failed.returncode != 0
    assert "foreign-key violation bertambah" in failed.stderr
