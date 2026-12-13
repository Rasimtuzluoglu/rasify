FROM python:3.12-alpine AS base

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DATA_DIR=/data \
    PORT=8765

# ffmpeg: MP3 dönüşümü ve kapak gömme için gerekli.
# Alpine tabanı imajı ~330 MB'ta tutuyor (Debian tabanlı ~890 MB).
RUN apk add --no-cache ffmpeg ca-certificates

# yt-dlp: güncel sürüm şart (YouTube sık değişiyor)
# mutagen: ID3 etiketleri (albüm, parça no, kapak)
# segno: "telefondan aç" QR kodu (saf Python, ~50 KB)
RUN pip install "fastapi>=0.110" "uvicorn>=0.29" "yt-dlp" "mutagen" "segno"

# Opsiyonel: YouTube'un JS challenge çözücüsü (deno + yt-dlp-ejs).
# Ses indirmede gerekmiyor; bazı videolarda "formats may be missing"
# hatası alırsan .env içine WITH_DENO=1 yazıp imajı yeniden derle.
ARG WITH_DENO=0
RUN if [ "$WITH_DENO" = "1" ]; then \
      apk add --no-cache deno && pip install "yt-dlp-ejs"; \
    fi

WORKDIR /srv

# --- test aşaması: docker build --target test ---
FROM base AS test
RUN pip install "pytest>=8"
COPY app/ /srv/
COPY tests/ /srv/tests/
CMD ["python", "-m", "pytest", "-q"]

# --- çalışan imaj (varsayılan) ---
FROM base AS app
COPY app/ /srv/
RUN mkdir -p /data
EXPOSE 8765
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8765} --no-access-log"]
