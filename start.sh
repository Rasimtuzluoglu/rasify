#!/usr/bin/env sh
set -e
cd "$(dirname "$0")"

PORT=$(grep -E '^HOST_PORT=' .env 2>/dev/null | head -n1 | cut -d= -f2)
PORT=${PORT:-8765}

command -v docker >/dev/null 2>&1 || {
  echo "Docker bulunamadı. Önce Docker Desktop / Docker Engine kur." >&2
  exit 1
}

docker info >/dev/null 2>&1 || {
  echo "Docker çalışmıyor. Docker Desktop'ı başlat ve tekrar dene." >&2
  exit 1
}

if ! docker image inspect rasify:latest >/dev/null 2>&1; then
  echo "İlk kurulum: imaj oluşturuluyor, birkaç dakika sürebilir..."
  docker compose build
fi

# Telefondan erişim / QR için yerel IP
IP=$(hostname -I 2>/dev/null | awk '{print $1}')
[ -z "$IP" ] && IP=$(ipconfig getifaddr en0 2>/dev/null)
if [ -n "$IP" ]; then
  if [ -f .env ] && grep -q '^LAN_IP=' .env; then
    sed -i "s|^LAN_IP=.*|LAN_IP=$IP|" .env
  else
    echo "LAN_IP=$IP" >> .env
  fi
fi

docker compose up -d
echo "Hazır: http://localhost:$PORT"

if command -v open >/dev/null 2>&1; then
  open "http://localhost:$PORT" >/dev/null 2>&1 || true
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "http://localhost:$PORT" >/dev/null 2>&1 || true
fi
