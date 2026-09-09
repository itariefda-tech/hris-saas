import os
from pathlib import Path
import sqlite3
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy.sh"
BACKUP = ROOT / "scripts" / "production_backup.py"
SCHEDULER = ROOT / "scripts" / "run_scheduled_job.sh"
SYSTEMD = ROOT / "ops" / "systemd"


def _production_env(path: Path, *, placeholder: bool = False) -> None:
    secret = "REPLACE_WITH_AT_LEAST_32_RANDOM_CHARACTERS" if placeholder else "x" * 48
    path.write_text(
        "\n".join(
            (
                "FLASK_ENV=production",
                "FLASK_DEBUG=0",
                f"FLASK_SECRET={secret}",
                "SESSION_COOKIE_SECURE=true",
                "ENABLE_SEED_DATA=0",
                "DEMO_TENANT_ENABLED=0",
                "MOBILE_API_ENABLED=0",
                "EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=0",
                "DUTY_COVERAGE_ENABLED=0",
                "APPROVAL_ROUTING_ENABLED=0",
            )
        )
        + "\n",
        encoding="utf-8",
    )


def test_explicit_production_preflight_is_fail_closed_and_passes_ready_fixture(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    for name in ("uploads", "generated", "employee-imports", "backups"):
        (data_dir / name).mkdir()
    connection = sqlite3.connect(data_dir / "presensi.db")
    connection.execute("CREATE TABLE preflight (id INTEGER PRIMARY KEY)")
    connection.commit()
    connection.close()

    env_file = tmp_path / "production.env"
    _production_env(env_file, placeholder=True)
    rejected = subprocess.run(
        [str(DEPLOY), "--preflight", str(env_file), str(data_dir)],
        capture_output=True,
        text=True,
    )
    assert rejected.returncode != 0
    assert "placeholder" in rejected.stderr
    assert "REPLACE_WITH" not in rejected.stdout + rejected.stderr

    _production_env(env_file)
    accepted = subprocess.run(
        [str(DEPLOY), "--preflight", str(env_file), str(data_dir)],
        capture_output=True,
        text=True,
    )
    assert accepted.returncode == 0, accepted.stderr
    assert "PRODUCTION PREFLIGHT" in accepted.stdout
    assert "Persistent Storage   PASS" in accepted.stdout
    assert "RESULT: PASS" in accepted.stdout
    assert "x" * 48 not in accepted.stdout + accepted.stderr


def test_backup_and_restore_rehearsal_covers_database_and_file_roots(tmp_path):
    result = subprocess.run(
        [sys.executable, str(BACKUP), "rehearse", "--workdir", str(tmp_path)],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "Database snapshot   PASS" in result.stdout
    assert "Files snapshot      PASS" in result.stdout
    assert "Remote verification PASS" in result.stdout
    assert '"integrity_check": "ok"' in result.stdout
    assert '"sample_files_exist": true' in result.stdout


def _fake_host_commands(tmp_path: Path) -> Path:
    command_dir = tmp_path / "bin"
    command_dir.mkdir()
    docker = command_dir / "docker"
    docker.write_text(
        "#!/usr/bin/env bash\n"
        "if [ \"$1\" = inspect ]; then echo true; exit 0; fi\n"
        "if [ \"$1\" = exec ]; then printf 'docker-exec:%s\\n' \"$*\"; exit \"${FAKE_DOCKER_EXIT:-0}\"; fi\n"
        "exit 2\n",
        encoding="utf-8",
    )
    flock = command_dir / "flock"
    flock.write_text(
        "#!/usr/bin/env bash\nexit \"${FAKE_FLOCK_EXIT:-0}\"\n",
        encoding="utf-8",
    )
    docker.chmod(0o755)
    flock.chmod(0o755)
    return command_dir


def test_scheduler_wrapper_resolves_commands_prevents_overlap_and_exposes_failure(tmp_path):
    command_dir = _fake_host_commands(tmp_path)
    env = {
        **os.environ,
        "PATH": f"{command_dir}:{os.environ['PATH']}",
        "HRIS_JOB_LOCK_DIR": str(tmp_path / "locks"),
    }
    success = subprocess.run(
        [str(SCHEDULER), "attendance-auto-checkout"],
        capture_output=True,
        text=True,
        env=env,
    )
    assert success.returncode == 0, success.stderr
    assert "attendance-auto-checkout-process --limit 500 --json-output" in success.stdout
    assert "JOB COMPLETE" in success.stdout

    overlap = subprocess.run(
        [str(SCHEDULER), "employee-effective-date"],
        capture_output=True,
        text=True,
        env={**env, "FAKE_FLOCK_EXIT": "1"},
    )
    assert overlap.returncode == 0
    assert "overlap dicegah" in overlap.stdout

    failed = subprocess.run(
        [str(SCHEDULER), "employee-import-cleanup"],
        capture_output=True,
        text=True,
        env={**env, "FAKE_DOCKER_EXIT": "7"},
    )
    assert failed.returncode == 7
    assert "JOB COMPLETE" not in failed.stdout


def test_systemd_templates_register_only_three_conditionally_required_jobs():
    service = (SYSTEMD / "hris-saas-job@.service").read_text(encoding="utf-8")
    assert "run_scheduled_job.sh %i" in service
    assert "StandardOutput=journal" in service
    timers = {
        path.name: path.read_text(encoding="utf-8")
        for path in SYSTEMD.glob("*.timer")
    }
    core_timers = {name for name in timers if "offsite-backup" not in name}
    assert core_timers == {
        "hris-saas-attendance-auto-checkout.timer",
        "hris-saas-employee-effective-date.timer",
        "hris-saas-employee-import-cleanup.timer",
    }
    assert all("Persistent=true" in source for source in timers.values())
    assert "duty-coverage" not in "\n".join(timers.values())
    assert "work-time-sla" not in "\n".join(timers.values())
    backup_service = (SYSTEMD / "hris-saas-offsite-backup.service").read_text(encoding="utf-8")
    assert "EnvironmentFile=/etc/hris-saas/backup.env" in backup_service
    assert "production_backup.py backup" in backup_service
