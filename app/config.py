"""Environment driven settings for rasify."""

from __future__ import annotations

import os
from pathlib import Path

APP_VERSION = "1.1.0"


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


class Settings:
    data_dir: Path = Path(os.getenv("DATA_DIR", "/data"))
    mp3_bitrate: str = os.getenv("MP3_BITRATE", "192K")
    max_parallel: int = max(1, _int("MAX_PARALLEL", 2))
    max_playlist_items: int = max(1, _int("MAX_PLAYLIST_ITEMS", 50))
    max_urls: int = max(1, _int("MAX_URLS", 50))
    file_ttl_minutes: int = max(1, _int("FILE_TTL_MINUTES", 30))
    item_timeout_seconds: int = max(60, _int("ITEM_TIMEOUT_SECONDS", 900))
    playlist_timeout_seconds: int = max(20, _int("PLAYLIST_TIMEOUT_SECONDS", 60))
    min_free_mb: int = max(10, _int("MIN_FREE_MB", 200))
    history_limit: int = max(0, _int("HISTORY_LIMIT", 10))
    cookies_file: str = os.getenv("COOKIES_FILE", "").strip()
    ascii_filenames: bool = os.getenv("ASCII_FILENAMES", "1") == "1"
    normalize_audio: bool = os.getenv("NORMALIZE_AUDIO", "0") == "1"
    auto_update: bool = os.getenv("YTDLP_AUTO_UPDATE", "0") == "1"
    lan_ip: str = os.getenv("LAN_IP", "").strip()
    port: int = _int("PORT", 8765)

    @property
    def cookies_path(self) -> str | None:
        """Return the cookies file only when it actually exists on disk."""
        if not self.cookies_file:
            return None
        path = Path(self.cookies_file)
        return str(path) if path.is_file() else None


settings = Settings()
