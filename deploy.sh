#!/bin/bash
set -e

APP_NAME="hris-saas"
CONTAINER_NAME="hris-saas"
IMAGE_NAME="hris-saas-app"
APP_PORT="5010"
REPO_DIR="/opt/apps/hris-saas"
NETWORK_NAME="hosting_web"
ENV_FILE="$REPO_DIR/.env"

generate_secret() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex 32
    return
  fi
  python3 -c 'import secrets; print(secrets.token_hex(32))'
}

ensure_env_file() {
  if [ ! -f "$ENV_FILE" ]; then
    echo "==> .env belum ada, membuat $ENV_FILE"
    touch "$ENV_FILE"
    chmod 600 "$ENV_FILE"
  fi

  if ! grep -Eq '^FLASK_SECRET=.+' "$ENV_FILE"; then
    echo "==> FLASK_SECRET belum ada di .env, membuat secret produksi"
    printf '\nFLASK_SECRET=%s\n' "$(generate_secret)" >> "$ENV_FILE"
    chmod 600 "$ENV_FILE"
  fi

  if ! grep -Eq '^FLASK_ENV=.+' "$ENV_FILE"; then
    echo "==> FLASK_ENV belum ada di .env, set production"
    printf 'FLASK_ENV=production\n' >> "$ENV_FILE"
  fi
}

echo "==> Masuk repo"
cd "$REPO_DIR"

ensure_env_file

echo "==> Build Docker image"
docker build -t "$IMAGE_NAME:latest" .

echo "==> Stop container lama jika ada"
docker stop "$CONTAINER_NAME" 2>/dev/null || true
docker rm "$CONTAINER_NAME" 2>/dev/null || true

docker run -d \
  --name "$CONTAINER_NAME" \
  --restart unless-stopped \
  --network "$NETWORK_NAME" \
  --env-file "$ENV_FILE" \
  -p "$APP_PORT:$APP_PORT" \
  "$IMAGE_NAME:latest"

echo "==> Cek container"
docker ps | grep "$CONTAINER_NAME"

echo "==> Health check lokal"
sleep 3
curl -I "http://127.0.0.1:$APP_PORT" || true

echo "==> Deploy selesai"
echo "Aplikasi jalan di port $APP_PORT"
