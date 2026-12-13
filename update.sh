#!/usr/bin/env sh
set -e
cd "$(dirname "$0")"

docker info >/dev/null 2>&1 || {
  echo "Docker çalışmıyor. Docker Desktop'ı başlat ve tekrar dene." >&2
  exit 1
}

echo "yt-dlp güncelleniyor (YouTube değişikliklerine karşı)..."
docker compose build --no-cache
docker compose up -d --force-recreate
echo "Güncelleme tamam. Tarayıcıdan sayfayı yenile."
