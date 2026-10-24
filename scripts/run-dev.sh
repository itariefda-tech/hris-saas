#!/bin/sh
set -eu
cd "$(dirname "$0")/.."

FLASK_PY="${FLASK_PY:-}"

if [ -z "$FLASK_PY" ] && [ -x ".venv/bin/python" ]; then
  FLASK_PY=".venv/bin/python"
fi

if [ -z "$FLASK_PY" ] && command -v python3 >/dev/null 2>&1; then
  FLASK_PY="python3"
fi

if [ -z "$FLASK_PY" ] && command -v python >/dev/null 2>&1; then
  FLASK_PY="python"
fi

if [ -z "$FLASK_PY" ]; then
  echo "Python is not installed or not found on PATH."
  exit 1
fi

if [ -z "${FLASK_SECRET:-}" ] && [ -f ".env" ]; then
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in
      FLASK_SECRET=*)
        FLASK_SECRET=${line#FLASK_SECRET=}
        FLASK_SECRET=$(printf '%s' "$FLASK_SECRET" | sed "s/^[[:space:]]*//;s/[[:space:]]*$//;s/^['\"]//;s/['\"]$//")
        export FLASK_SECRET
        break
        ;;
    esac
  done < ".env"
fi

if [ -f ".env" ]; then
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in
      EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=*)
        if [ -z "${EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED:-}" ]; then
          EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=${line#EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=}
          EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=$(printf '%s' "$EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED" | sed "s/^[[:space:]]*//;s/[[:space:]]*$//;s/^['\"]//;s/['\"]$//")
          export EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED
        fi
        ;;
      DUTY_COVERAGE_ENABLED=*)
        if [ -z "${DUTY_COVERAGE_ENABLED:-}" ]; then
          DUTY_COVERAGE_ENABLED=${line#DUTY_COVERAGE_ENABLED=}
          DUTY_COVERAGE_ENABLED=$(printf '%s' "$DUTY_COVERAGE_ENABLED" | sed "s/^[[:space:]]*//;s/[[:space:]]*$//;s/^['\"]//;s/['\"]$//")
          export DUTY_COVERAGE_ENABLED
        fi
        ;;
    esac
  done < ".env"
fi

if [ -z "${FLASK_SECRET:-}" ]; then
  if command -v openssl >/dev/null 2>&1; then
    FLASK_SECRET="dev-$(openssl rand -hex 32)"
  else
    FLASK_SECRET="dev-$(date +%s)-$$"
  fi
  export FLASK_SECRET
  echo "Generated FLASK_SECRET for this dev session."
fi

FLASK_BIND_HOST="${FLASK_DEV_HOST:-0.0.0.0}"
<<<<<<< HEAD
FLASK_BIND_PORT="${FLASK_DEV_PORT:-5081}"
export HRIS_SESSION_COOKIE_NAME="${HRIS_SESSION_COOKIE_NAME:-hris_saas_1_dev_session}"
=======
FLASK_BIND_PORT="${FLASK_DEV_PORT:-5080}"
export HRIS_SESSION_COOKIE_NAME="${HRIS_SESSION_COOKIE_NAME:-session}"
>>>>>>> dev

if [ -x "node_modules/.bin/concurrently" ] && [ -x "node_modules/.bin/wait-on" ] && [ -x "node_modules/.bin/browser-sync" ]; then
  exec node_modules/.bin/concurrently \
    --kill-others-on-fail \
    -n flask,sync \
    -c blue,green \
    "$FLASK_PY -m flask --app app:create_app --debug run --host $FLASK_BIND_HOST --port $FLASK_BIND_PORT" \
    "node scripts/run-dev-sync.js"
fi

echo "Optional BrowserSync dependencies are not installed. Starting Flask on ${FLASK_BIND_HOST}:${FLASK_BIND_PORT}"
exec "$FLASK_PY" -m flask --app app:create_app --debug run --host "$FLASK_BIND_HOST" --port "$FLASK_BIND_PORT"
