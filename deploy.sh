#!/usr/bin/env bash
set -Eeuo pipefail

readonly CONTAINER_NAME="hris-saas"
readonly IMAGE_NAME="hris-saas-app"
readonly APP_PORT="5010"
readonly REPO_DIR="/opt/hris-saas"
readonly DATA_DIR="/opt/hris-saas-data"
readonly DB_FILE="$DATA_DIR/presensi.db"
readonly UPLOAD_DIR="$DATA_DIR/uploads"
readonly GENERATED_DIR="$DATA_DIR/generated"
readonly EMPLOYEE_IMPORT_DIR="$DATA_DIR/employee-imports"
readonly BACKUP_DIR="$DATA_DIR/backups"
readonly HEALTH_URL="http://127.0.0.1:$APP_PORT/healthz"
readonly PUBLIC_URL="https://app.feira.my.id/"

BACKUP_FILE=""
PREVIOUS_IMAGE_ID=""

log() {
    printf '==> %s\n' "$*"
}

warn() {
    printf 'WARNING: %s\n' "$*" >&2
}

die() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

require_command() {
    command -v "$1" >/dev/null 2>&1 || die "command '$1' tidak tersedia"
}

validate_production_env_file() {
    local env_file="$1"
    python3 - "$env_file" <<'PY'
import sys

env_file = sys.argv[1]
values = {}
with open(env_file, encoding="utf-8") as handle:
    for raw_line in handle:
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")

errors = []
secret = values.get("FLASK_SECRET", "")
if len(secret) < 32:
    errors.append("FLASK_SECRET wajib tersedia dan minimal 32 karakter")
if any(marker in secret.lower() for marker in ("replace", "change_me", "example", "generate", "placeholder")):
    errors.append("FLASK_SECRET masih berupa placeholder")
if secret.lower().startswith(("dev-", "test-", "rehearsal-")):
    errors.append("FLASK_SECRET memakai prefix development/test")

truthy = {"1", "true", "yes", "on"}
if values.get("SESSION_COOKIE_SECURE", "").lower() not in truthy:
    errors.append("SESSION_COOKIE_SECURE wajib true untuk deployment HTTPS")
for key in ("ENABLE_SEED_DATA", "DEMO_TENANT_ENABLED"):
    if values.get(key, "").lower() in truthy:
        errors.append(f"{key} wajib nonaktif di production")
if values.get("FLASK_DEBUG", "").lower() in truthy:
    errors.append("FLASK_DEBUG wajib nonaktif di production")
if values.get("FLASK_ENV", "production").lower() != "production":
    errors.append("FLASK_ENV wajib production")

expected_paths = {
    "PRESENSI_DB_PATH": "/data/presensi.db",
    "PRESENSI_UPLOAD_ROOT": "/data/uploads",
    "PRESENSI_GENERATED_ROOT": "/data/generated",
    "EMPLOYEE_IMPORT_STORAGE_ROOT": "/data/employee-imports",
}
for key, expected in expected_paths.items():
    configured = values.get(key, "")
    if configured and configured != expected:
        errors.append(f"{key} harus {expected} untuk kontrak deploy saat ini")

boolean_flags = (
    "MOBILE_API_ENABLED",
    "EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED",
    "DUTY_COVERAGE_ENABLED",
    "APPROVAL_ROUTING_ENABLED",
)
valid_booleans = truthy | {"0", "false", "no", "off", ""}
for key in boolean_flags:
    if values.get(key, "").lower() not in valid_booleans:
        errors.append(f"{key} harus memakai nilai boolean eksplisit")

if errors:
    raise SystemExit("; ".join(errors))
print("OK: konfigurasi production minimum valid (nilai secret tidak ditampilkan)")
PY
}

production_preflight() {
    local env_file="$1"
    local data_dir="$2"
    local db_file="$data_dir/presensi.db"
    local storage_dir

    printf 'PRODUCTION PREFLIGHT\n'
    validate_production_env_file "$env_file" >/dev/null || return 1
    printf '%-20s PASS\n' "Secret"
    printf '%-20s PASS\n' "Secure Cookie"
    printf '%-20s PASS\n' "Debug"
    printf '%-20s PASS\n' "Seed"
    printf '%-20s PASS\n' "Demo"
    printf '%-20s PASS\n' "Feature Flags"

    [ -d "$data_dir" ] || die "persistent data directory tidak tersedia: $data_dir"
    [ -w "$data_dir" ] && [ -x "$data_dir" ] || die "persistent data directory tidak writable"
    for storage_dir in uploads generated employee-imports backups; do
        [ -d "$data_dir/$storage_dir" ] || die "persistent storage belum tersedia: $data_dir/$storage_dir"
        [ -w "$data_dir/$storage_dir" ] && [ -x "$data_dir/$storage_dir" ] \
            || die "persistent storage tidak writable: $data_dir/$storage_dir"
    done
    local backup_probe
    backup_probe="$(mktemp "$data_dir/backups/.hris-write-probe.XXXXXX")" \
        || die "persistent storage tidak dapat membuat file backup: $data_dir/backups"
    chmod 600 "$backup_probe" || die "persistent storage tidak dapat mengatur mode file backup"
    rm -f "$backup_probe" || die "persistent storage tidak dapat membersihkan probe backup"
    printf '%-20s PASS\n' "Persistent Storage"

    if [ -s "$db_file" ]; then
        python3 - "$db_file" <<'PY' || return 1
import sqlite3
import sys

database = sys.argv[1]
connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True, timeout=30)
try:
    integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
finally:
    connection.close()
if integrity != "ok":
    raise SystemExit(f"database integrity_check gagal: {integrity}")
PY
    elif [ -e "$db_file" ]; then
        [ -w "$db_file" ] || die "database kosong tidak writable"
    else
        [ -w "$data_dir" ] || die "database belum ada dan data directory tidak writable"
    fi
    printf '%-20s PASS\n' "Database"
    printf '\nRESULT: PASS\n'
}

wait_for_health() {
    local attempt
    for attempt in $(seq 1 30); do
        if curl --connect-timeout 2 --max-time 5 -fsS "$HEALTH_URL" >/dev/null; then
            return 0
        fi
        sleep 2
    done
    return 1
}

run_container() {
    local image="$1"
    docker run -d \
        --name "$CONTAINER_NAME" \
        --restart unless-stopped \
        --env-file "$REPO_DIR/.env" \
        -e PRESENSI_DB_PATH="/data/presensi.db" \
        -e PRESENSI_UPLOAD_ROOT="/data/uploads" \
        -e PRESENSI_GENERATED_ROOT="/data/generated" \
        -e EMPLOYEE_IMPORT_STORAGE_ROOT="/data/employee-imports" \
        -v "$DATA_DIR:/data" \
        -p "127.0.0.1:$APP_PORT:$APP_PORT" \
        "$image" >/dev/null
}

create_consistent_db_backup() {
    local source_database="$1"
    local destination="$2"
    python3 - "$source_database" "$destination" <<'PY'
import os
import sqlite3
import sys

source_path, destination_path = sys.argv[1:]
try:
    descriptor = os.open(destination_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
except FileExistsError:
    raise SystemExit(f"file backup sudah ada dan tidak akan ditimpa: {destination_path}")
except OSError as exc:
    reason = exc.strerror or str(exc)
    raise SystemExit(f"tidak dapat membuat file backup {destination_path}: {reason}")
else:
    os.close(descriptor)

source = None
target = None
completed = False
try:
    source = sqlite3.connect(f"file:{source_path}?mode=ro", uri=True, timeout=30)
    target = sqlite3.connect(destination_path, timeout=30)
    source.backup(target)
    integrity = target.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity != "ok":
        raise RuntimeError(f"backup integrity_check={integrity}")
    foreign_key_count = len(target.execute("PRAGMA foreign_key_check").fetchall())
    completed = True
finally:
    if target is not None:
        target.close()
    if source is not None:
        source.close()
    if not completed:
        try:
            os.unlink(destination_path)
        except FileNotFoundError:
            pass

os.chmod(destination_path, 0o600)
print(foreign_key_count)
PY
}

validate_live_database() {
    local database_path="$1"
    local baseline_foreign_keys="$2"
    local check_location="${3:-host}"
    local -a python_command=(python3)
    if [ "$check_location" = container ]; then
        python_command=(docker exec -i "$CONTAINER_NAME" python3)
    elif [ "$check_location" != host ]; then
        die "lokasi validasi database tidak dikenal: $check_location"
    fi
    "${python_command[@]}" - "$database_path" "$baseline_foreign_keys" <<'PY'
import sqlite3
import sys

database_path, baseline_raw = sys.argv[1:]
baseline = int(baseline_raw)
connection = sqlite3.connect(f"file:{database_path}?mode=ro", uri=True, timeout=30)
try:
    integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
    current = len(connection.execute("PRAGMA foreign_key_check").fetchall())
finally:
    connection.close()

if integrity != "ok":
    raise SystemExit(f"integrity_check gagal: {integrity}")
if current > baseline:
    raise SystemExit(
        f"foreign-key violation bertambah: sebelum={baseline}, sesudah={current}"
    )
print(f"OK: integrity=ok; foreign-key violations sebelum={baseline}, sesudah={current}")
PY
}

rollback_application() {
    warn "deployment baru gagal; log container terakhir:"
    docker logs --tail 150 "$CONTAINER_NAME" 2>&1 || true
    docker stop "$CONTAINER_NAME" >/dev/null 2>&1 || true
    docker rm "$CONTAINER_NAME" >/dev/null 2>&1 || true

    if [ -z "$PREVIOUS_IMAGE_ID" ]; then
        die "tidak ada image aplikasi sebelumnya untuk rollback; backup DB: ${BACKUP_FILE:-tidak dibuat}"
    fi

    log "Rollback aplikasi ke image sebelumnya $PREVIOUS_IMAGE_ID"
    run_container "$PREVIOUS_IMAGE_ID" || die "container rollback gagal dibuat"
    wait_for_health || die "container rollback tidak sehat; backup DB: ${BACKUP_FILE:-tidak dibuat}"
    die "deployment dibatalkan dan image aplikasi sebelumnya telah dipulihkan; database tidak di-restore otomatis; backup: ${BACKUP_FILE:-tidak dibuat}"
}

main() {
    local command_name
    local release_sha
    local release_image
    local baseline_foreign_keys=0

    for command_name in git docker curl python3 seq flock install mktemp; do
        require_command "$command_name"
    done

    log "Siapkan storage persistent dan deployment lock"
    umask 077
    mkdir -p "$DATA_DIR" "$UPLOAD_DIR" "$GENERATED_DIR" "$EMPLOYEE_IMPORT_DIR" "$BACKUP_DIR"
    exec 9>"$DATA_DIR/deploy.lock"
    flock -n 9 || die "deployment lain sedang berjalan"

    cd "$REPO_DIR"
    umask 022
    local unreadable_count
    unreadable_count="$(find "$REPO_DIR" -not -readable 2>/dev/null | wc -l)"
    [ "$unreadable_count" -eq 0 ] || die "terdapat $unreadable_count file di $REPO_DIR yang tidak dapat dibaca oleh user saat ini; periksa ownership atau permissions file"
    [ -d .git ] || die "$REPO_DIR bukan checkout Git"
    [ -f .env ] || die "$REPO_DIR/.env tidak tersedia"
    production_preflight "$REPO_DIR/.env" "$DATA_DIR" \
        || die "konfigurasi production tidak memenuhi minimum security gate"
    [ -z "$(git status --porcelain)" ] || die "working tree server tidak bersih; periksa dengan git status"
    docker info >/dev/null 2>&1 || die "Docker daemon tidak dapat diakses"

    log "Sinkronkan source deployment dari origin/main"
    git fetch origin
    git switch main
    git pull --ff-only origin main
    [ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ] || die "HEAD tidak sama dengan origin/main"

    release_sha="$(git rev-parse --short=12 HEAD)"
    release_image="$IMAGE_NAME:$release_sha"

    log "Build immutable Docker image $release_image"
    docker build -t "$release_image" .

    if docker inspect "$CONTAINER_NAME" >/dev/null 2>&1; then
        PREVIOUS_IMAGE_ID="$(docker inspect --format '{{.Image}}' "$CONTAINER_NAME")"
        log "Image rollback tersedia: $PREVIOUS_IMAGE_ID"
    fi

    if [ -s "$DB_FILE" ]; then
        BACKUP_FILE="$BACKUP_DIR/presensi-${release_sha}-$(date +%Y%m%d-%H%M%S).db"
        log "Buat backup SQLite konsisten ke $BACKUP_FILE"
        baseline_foreign_keys="$(create_consistent_db_backup "$DB_FILE" "$BACKUP_FILE")"
        log "Backup lolos integrity check; baseline foreign-key violations: $baseline_foreign_keys"
    elif [ ! -e "$DB_FILE" ]; then
        install -m 600 /dev/null "$DB_FILE"
        log "Database belum ada; file baru disiapkan dengan mode 600"
    else
        chmod 600 "$DB_FILE"
        log "Database masih kosong; backup belum diperlukan"
    fi

    log "Ganti container aplikasi"
    docker stop "$CONTAINER_NAME" >/dev/null 2>&1 || true
    docker rm "$CONTAINER_NAME" >/dev/null 2>&1 || true
    run_container "$release_image" || rollback_application

    log "Tunggu health check aplikasi"
    wait_for_health || rollback_application

    log "Validasi database setelah startup"
    validate_live_database "/data/presensi.db" "$baseline_foreign_keys" container || rollback_application

    docker tag "$release_image" "$IMAGE_NAME:latest"

    if ! curl --connect-timeout 3 --max-time 10 -fsS "$PUBLIC_URL" >/dev/null; then
        warn "health publik $PUBLIC_URL gagal; aplikasi lokal sehat, periksa reverse proxy/DNS"
    fi

    log "Status deployment"
    docker ps --filter "name=^/${CONTAINER_NAME}$"
    printf 'OK: deploy %s selesai\n' "$release_sha"
    printf 'URL: %s\n' "$PUBLIC_URL"
    printf 'Backup: %s\n' "${BACKUP_FILE:-tidak dibuat karena database kosong}"
    printf 'INFO: script tidak menjalankan migration/cutover domain atau restore database otomatis.\n'
}

usage() {
    printf 'Usage:\n'
    printf '  %s                  Deploy origin/main\n' "$0"
    printf '  %s --preflight [ENV_FILE] [DATA_DIR]\n' "$0"
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    case "${1:-}" in
        "") main ;;
        --preflight)
            require_command python3
            require_command mktemp
            production_preflight "${2:-$REPO_DIR/.env}" "${3:-$DATA_DIR}"
            ;;
        --help|-h) usage ;;
        *) usage >&2; exit 2 ;;
    esac
fi
