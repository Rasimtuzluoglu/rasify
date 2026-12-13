"""YouTube URL parsing and playlist expansion."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass

from config import settings

VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
LIST_ID_RE = re.compile(r"^[A-Za-z0-9_-]{10,}$")

URL_RE = re.compile(r"https?://[^\s<>\"'\)\],;]+", re.IGNORECASE)
VIDEO_PATH_RE = re.compile(
    r"(?:youtube\.com/(?:watch\?(?:[^\s#]*&)?v=|shorts/|embed/|live/|v/)"
    r"|music\.youtube\.com/watch\?(?:[^\s#]*&)?v="
    r"|youtu\.be/)"
    r"([A-Za-z0-9_-]{11})",
    re.IGNORECASE,
)
LIST_PARAM_RE = re.compile(r"[?&]list=([A-Za-z0-9_-]{10,})", re.IGNORECASE)
YOUTUBE_HOST_RE = re.compile(r"(?:^|\.)(?:youtube\.com|youtu\.be|youtube-nocookie\.com)$", re.IGNORECASE)

WATCH_URL = "https://www.youtube.com/watch?v={}"
PLAYLIST_URL = "https://www.youtube.com/playlist?list={}"


@dataclass(frozen=True)
class Source:
    kind: str  # "video" | "playlist"
    id: str
    url: str


@dataclass
class Expansion:
    items: list[Source]
    truncated: bool = False
    title: str = ""


def _host(url: str) -> str:
    match = re.match(r"https?://([^/:]+)", url, re.IGNORECASE)
    return match.group(1).lower() if match else ""


def parse_sources(text: str) -> tuple[list[Source], list[str]]:
    """Extract deduplicated video/playlist sources and a list of rejected URLs."""
    sources: list[Source] = []
    rejected: list[str] = []
    seen: set[str] = set()

    for raw in URL_RE.findall(text or ""):
        url = raw.rstrip(".,;:!?»\"'")
        if not YOUTUBE_HOST_RE.search(_host(url)):
            continue

        video_match = VIDEO_PATH_RE.search(url)
        if video_match and VIDEO_ID_RE.match(video_match.group(1)):
            video_id = video_match.group(1)
            key = f"v:{video_id}"
            if key not in seen:
                seen.add(key)
                sources.append(Source("video", video_id, WATCH_URL.format(video_id)))
            continue

        list_match = LIST_PARAM_RE.search(url)
        if list_match and LIST_ID_RE.match(list_match.group(1)):
            list_id = list_match.group(1)
            key = f"p:{list_id}"
            if key not in seen:
                seen.add(key)
                sources.append(Source("playlist", list_id, PLAYLIST_URL.format(list_id)))
            continue

        rejected.append(url)

    return sources, rejected


def _ytdlp_cmd() -> list[str]:
    exe = shutil.which("yt-dlp")
    if exe:
        return [exe]
    return [sys.executable, "-m", "yt_dlp"]


def _run_json(url: str) -> dict:
    cmd = _ytdlp_cmd() + [
        "--flat-playlist",
        "-J",
        "--playlist-end",
        str(settings.max_playlist_items),
        "--no-warnings",
        "--socket-timeout",
        "20",
        url,
    ]
    cookies = settings.cookies_path
    if cookies:
        cmd[1:1] = ["--cookies", cookies]

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            timeout=settings.playlist_timeout_seconds,
            encoding="utf-8",
            errors="replace",
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Playlist bilgisi zaman aşımına uğradı.") from exc

    if proc.returncode != 0 or not proc.stdout.strip():
        message = (proc.stderr or proc.stdout).strip().splitlines()
        detail = message[-1] if message else "YouTube'dan bilgi alınamadı."
        raise RuntimeError(friendly_error(detail))

    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("YouTube yanıtı okunamadı.") from exc


def expand_source(source: Source) -> Expansion:
    """Turn a source into concrete video items (playlists are expanded)."""
    if source.kind == "video":
        return Expansion([source])

    data = _run_json(source.url)
    entries = [e for e in (data.get("entries") or []) if e and e.get("id")]

    if not entries and data.get("id"):
        # Bazı URL'ler playlist gibi görünse de tek videoya çözümlenir.
        return Expansion([Source("video", data["id"], WATCH_URL.format(data["id"]))])

    items = [
        Source("video", entry["id"], WATCH_URL.format(entry["id"]))
        for entry in entries
        if VIDEO_ID_RE.match(entry["id"])
    ]
    total = data.get("playlist_count") or len(items)
    return Expansion(items, truncated=bool(total and total > len(items)), title=str(data.get("title") or ""))


ERROR_HINTS: list[tuple[tuple[str, ...], str]] = [
    (
        ("sign in to confirm", "not a bot", "cookies", "confirm you're not a bot"),
        "YouTube bot doğrulaması istedi. README'deki cookies.txt adımını uygula.",
    ),
    (("private video", "this video is private"), "Video gizli, erişim yok."),
    (
        ("video unavailable", "is unavailable", "has been removed", "no longer available"),
        "Video kullanılamıyor (silinmiş veya bölge kısıtlı).",
    ),
    (("members-only", "join this channel"), "Video üyelere özel."),
    (("age-restricted", "confirm your age"), "Video yaş kısıtlı."),
    (("live event", "is live", "premieres in"), "Canlı yayın veya prömiyer desteklenmiyor."),
    (("http error 429", "too many requests"), "YouTube çok fazla istek gördü, birkaç dakika sonra tekrar dene."),
    (("unsupported url", "is not a valid url"), "Geçersiz YouTube linki."),
    (
        ("playlist does not exist", "the playlist does not exist", "playlist is empty"),
        "Playlist bulunamadı (silinmiş ya da gizli olabilir).",
    ),
    (("requested format is not available",), "Bu video için uygun ses formatı bulunamadı."),
    (("timed out", "timeout"), "Bağlantı zaman aşımına uğradı, tekrar dene."),
    (("http error 403", "forbidden"), "YouTube erişimi reddetti (403). Birkaç dakika sonra tekrar dene."),
    (("name or service not known", "temporary failure in name resolution", "getaddrinfo"), "İnternet bağlantısı kurulamadı."),
    (("ffmpeg", "postprocessing"), "Ses dönüştürme adımı başarısız oldu (ffmpeg)."),
]


def friendly_error(raw: str) -> str:
    """Map yt-dlp noise to a short Turkish sentence."""
    text = (raw or "").lower()
    for needles, message in ERROR_HINTS:
        if any(needle in text for needle in needles):
            return message
    cleaned = re.sub(r"^ERROR:\s*", "", (raw or "").strip(), flags=re.IGNORECASE)
    cleaned = cleaned.split("\n")[0][:180]
    return f"İndirilemedi: {cleaned}" if cleaned else "İndirilemedi."
