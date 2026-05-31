#!/bin/bash
set -e

APP_NAME="hris-saas"
CONTAINER_NAME="hris-saas"
IMAGE_NAME="hris-saas-app"
APP_PORT="5010"
REPO_DIR="/opt/apps/hris-saas"
NETWORK_NAME="hosting_web"

echo "==> Masuk repo"
cd "$REPO_DIR"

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
  -p "$APP_PORT:$APP_PORT" \
  "$IMAGE_NAME:latest"

echo "==> Cek container"
docker ps | grep "$CONTAINER_NAME"

echo "==> Health check lokal"
sleep 3
curl -I "http://127.0.0.1:$APP_PORT" || true

echo "==> Deploy selesai"
echo "Aplikasi jalan di port $APP_PORT"
