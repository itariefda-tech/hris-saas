#!/usr/bin/env bash
set -Eeuo pipefail

readonly CONTAINER_NAME="${HRIS_CONTAINER_NAME:-hris-saas}"
readonly LOCK_DIR="${HRIS_JOB_LOCK_DIR:-/opt/hris-saas-data/job-locks}"
readonly JOB_NAME="${1:-}"

umask 077

case "$JOB_NAME" in
    attendance-auto-checkout)
        job_command=(attendance-auto-checkout-process --limit 500 --json-output)
        ;;
    employee-effective-date)
        job_command=(employee-effective-date-apply --limit 100 --json-output)
        ;;
    employee-import-cleanup)
        job_command=(employee-import-cleanup)
        ;;
    *)
        printf 'ERROR: unsupported scheduled job: %s\n' "$JOB_NAME" >&2
        exit 2
        ;;
esac

command -v docker >/dev/null 2>&1 || { printf 'ERROR: docker tidak tersedia\n' >&2; exit 1; }
command -v flock >/dev/null 2>&1 || { printf 'ERROR: flock tidak tersedia\n' >&2; exit 1; }
mkdir -p "$LOCK_DIR"
exec 9>"$LOCK_DIR/$JOB_NAME.lock"
if ! flock -n 9; then
    printf 'SKIP: %s masih berjalan; overlap dicegah\n' "$JOB_NAME"
    exit 0
fi

if [ "$(docker inspect --format '{{.State.Running}}' "$CONTAINER_NAME" 2>/dev/null || true)" != "true" ]; then
    printf 'ERROR: container %s tidak berjalan\n' "$CONTAINER_NAME" >&2
    exit 1
fi

printf 'JOB START: %s\n' "$JOB_NAME"
docker exec "$CONTAINER_NAME" python -m flask --app app "${job_command[@]}"
printf 'JOB COMPLETE: %s\n' "$JOB_NAME"
