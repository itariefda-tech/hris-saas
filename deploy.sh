#!/bin/bash
set -euo pipefail

APP_NAME="hris-saas"
CONTAINER_NAME="hris-saas"
IMAGE_NAME="hris-saas-app"
APP_PORT="5010"

REPO_DIR="/opt/hris-saas"
DATA_DIR="/opt/hris-saas-data"
DB_FILE="$DATA_DIR/presensi.db"
UPLOAD_DIR="$DATA_DIR/uploads"
BACKUP_DIR="$DATA_DIR/backups"

echo "==> Masuk repo"
cd "$REPO_DIR"

echo "==> Siapkan storage persistent"
mkdir -p "$DATA_DIR" "$UPLOAD_DIR" "$BACKUP_DIR"

if [ ! -f "$DB_FILE" ]; then
    touch "$DB_FILE"
fi

if [ -s "$DB_FILE" ]; then
    BACKUP_FILE="$BACKUP_DIR/presensi-$(date +%Y%m%d-%H%M%S).db"
    echo "==> Backup DB ke $BACKUP_FILE"
    cp "$DB_FILE" "$BACKUP_FILE"
fi

echo "==> Pull update GitHub"
git fetch origin
git checkout main
git pull --ff-only origin main

echo "==> Build Docker image"
docker build -t "$IMAGE_NAME:latest" .

echo "==> Stop container lama"
docker stop "$CONTAINER_NAME" 2>/dev/null || true
docker rm "$CONTAINER_NAME" 2>/dev/null || true

echo "==> Jalankan container baru"
docker run -d \
  --name "$CONTAINER_NAME" \
  --restart unless-stopped \
  --env-file "$REPO_DIR/.env" \
  -e PRESENSI_DB_PATH="/data/presensi.db" \
  -e PRESENSI_UPLOAD_ROOT="/data/uploads" \
  -v "$DATA_DIR:/data" \
  -p 127.0.0.1:$APP_PORT:$APP_PORT \
  "$IMAGE_NAME:latest"

echo "==> Tunggu aplikasi"
sleep 5

echo "==> Health check"
if curl -fsS "http://127.0.0.1:$APP_PORT" >/dev/null; then
    echo "OK: aplikasi sehat"
else
    echo "ERROR: health check gagal"
    docker logs --tail 100 "$CONTAINER_NAME"
    exit 1
fi

echo "==> Status"
docker ps --filter "name=$CONTAINER_NAME"

echo "==> Deploy selesai"
echo "URL: https://app.feira.my.id"