#!/bin/bash
set -e

APP_NAME="hris-saas"
CONTAINER_NAME="hris-saas"
IMAGE_NAME="hris-saas-app"
APP_PORT="5010"
REPO_DIR="/opt/apps/hris-saas"
NETWORK_NAME="hosting_web"
DATA_DIR="${DATA_DIR:-/opt/apps/hris-saas-data}"
DB_FILE="${DB_FILE:-$DATA_DIR/presensi.db}"
UPLOAD_DIR="${UPLOAD_DIR:-$DATA_DIR/uploads}"
BACKUP_DIR="${BACKUP_DIR:-$DATA_DIR/backups}"

echo "==> Masuk repo"
cd "$REPO_DIR"

echo "==> Siapkan storage persistent"
mkdir -p "$DATA_DIR" "$UPLOAD_DIR" "$BACKUP_DIR"

if [ ! -f "$DB_FILE" ] && docker ps -a --format '{{.Names}}' | grep -qx "$CONTAINER_NAME"; then
  echo "==> DB persistent belum ada, coba ambil DB dari container lama"
  docker cp "$CONTAINER_NAME:/app/presensi.db" "$DB_FILE" 2>/dev/null || true
fi

if [ ! -f "$DB_FILE" ]; then
  echo "==> DB persistent belum ada, buat file kosong untuk inisialisasi pertama"
  touch "$DB_FILE"
fi

if [ -s "$DB_FILE" ]; then
  BACKUP_FILE="$BACKUP_DIR/presensi-$(date +%Y%m%d-%H%M%S).db"
  echo "==> Backup DB existing ke $BACKUP_FILE"
  cp "$DB_FILE" "$BACKUP_FILE"
fi

echo "==> Pull update dari GitHub"
git pull origin main

echo "==> Build Docker image"
docker build -t "$IMAGE_NAME:latest" .

echo "==> Stop container lama jika ada"
docker stop "$CONTAINER_NAME" 2>/dev/null || true
docker rm "$CONTAINER_NAME" 2>/dev/null || true

echo "==> Jalankan container baru"
docker run -d \
  --name "$CONTAINER_NAME" \
  --restart unless-stopped \
  --network "$NETWORK_NAME" \
  --env-file "$REPO_DIR/.env" \
  -e PRESENSI_DB_PATH="/data/presensi.db" \
  -e PRESENSI_UPLOAD_ROOT="/data/uploads" \
  -v "$DATA_DIR:/data" \
  -p "$APP_PORT:$APP_PORT" \
  "$IMAGE_NAME:latest"

echo "==> Cek container"
docker ps | grep "$CONTAINER_NAME"

echo "==> Health check lokal"
sleep 3
curl -I "http://127.0.0.1:$APP_PORT" || true

echo "==> Deploy selesai"
echo "Aplikasi jalan di port $APP_PORT"
