#!/usr/bin/env bash
set -Eeuo pipefail

readonly CONTAINER_NAME="hris-saas"
readonly IMAGE_NAME="hris-saas-app"
readonly APP_PORT="5010"
readonly REPO_DIR="/opt/hris-saas"
readonly DATA_DIR="/opt/hris-saas-data"
readonly DB_FILE="$DATA_DIR/presensi.db"
readonly UPLOAD_DIR="$DATA_DIR/uploads"
readonly BACKUP_DIR="$DATA_DIR/backups"
readonly HEALTH_URL="http://127.0.0.1:$APP_PORT/"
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
source = sqlite3.connect(f"file:{source_path}?mode=ro", uri=True, timeout=30)
target = sqlite3.connect(destination_path)
try:
    source.backup(target)
    integrity = target.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity != "ok":
        raise RuntimeError(f"backup integrity_check={integrity}")
    foreign_key_count = len(target.execute("PRAGMA foreign_key_check").fetchall())
finally:
    target.close()
    source.close()

os.chmod(destination_path, 0o600)
print(foreign_key_count)
PY
}

validate_live_database() {
    local database_path="$1"
    local baseline_foreign_keys="$2"
    python3 - "$database_path" "$baseline_foreign_keys" <<'PY'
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

    for command_name in git docker curl python3 seq flock install; do
        require_command "$command_name"
    done

    log "Siapkan storage persistent dan deployment lock"
    umask 077
    mkdir -p "$DATA_DIR" "$UPLOAD_DIR" "$BACKUP_DIR"
    exec 9>"$DATA_DIR/deploy.lock"
    flock -n 9 || die "deployment lain sedang berjalan"

    cd "$REPO_DIR"
    [ -d .git ] || die "$REPO_DIR bukan checkout Git"
    [ -f .env ] || die "$REPO_DIR/.env tidak tersedia"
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
    validate_live_database "$DB_FILE" "$baseline_foreign_keys" || rollback_application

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

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    main "$@"
fi
