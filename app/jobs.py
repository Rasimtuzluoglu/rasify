"""In-memory job store plus ZIP bundling."""

from __future__ import annotations

import asyncio
import re
import shutil
import time
import uuid
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from config import settings

PROTECTED_FILES = {"history.json"}
_INVALID_PATH = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _new_id() -> str:
    return uuid.uuid4().hex[:12]


def _safe_folder(name: str) -> str:
    text = _INVALID_PATH.sub(" ", name or "").strip(" .")
    text = re.sub(r"\s+", " ", text)[:80]
    return text or "playlist"


@dataclass
class Item:
    url: str
    video_id: str
    index: int
    title: str = ""
    status: str = "queued"  # queued | downloading | converting | done | error | canceled
    percent: float = 0.0
    speed: str = ""
    eta: str = ""
    error: str = ""
    filepath: Path | None = None
    id: str = field(default_factory=_new_id)

    def to_dict(self, job_id: str, total: int = 0) -> dict:
        size = 0
        if self.status == "done" and self.filepath and self.filepath.is_file():
            size = self.filepath.stat().st_size
        return {
            "id": self.id,
            "index": self.index,
            "track": f"{self.index}/{total}" if total else str(self.index),
            "videoId": self.video_id,
            "title": self.title or f"Video {self.video_id}",
            "status": self.status,
            "percent": round(self.percent, 1),
            "speed": self.speed,
            "eta": self.eta,
            "error": self.error,
            "size": size,
            "canRetry": self.status in ("error", "canceled"),
            "thumb": f"https://i.ytimg.com/vi/{self.video_id}/mqdefault.jpg",
            "downloadUrl": (
                f"/api/jobs/{job_id}/files/{self.id}"
                if self.status == "done" and self.filepath
                else None
            ),
        }


@dataclass
class Job:
    items: list[Item] = field(default_factory=list)
    album: str = ""
    playlist_truncated: bool = False
    rejected: list[str] = field(default_factory=list)
    id: str = field(default_factory=_new_id)
    created_at: float = field(default_factory=time.time)
    expires_at: float = field(default_factory=lambda: time.time() + 120 * 60)
    zip_path: Path | None = None
    zip_signature: tuple = ()
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock, repr=False)

    @property
    def dir(self) -> Path:
        return settings.data_dir / self.id

    @property
    def counts(self) -> dict:
        done = sum(1 for i in self.items if i.status == "done")
        active = sum(1 for i in self.items if i.status in ("downloading", "converting"))
        failed = sum(1 for i in self.items if i.status == "error")
        canceled = sum(1 for i in self.items if i.status == "canceled")
        queued = sum(1 for i in self.items if i.status == "queued")
        return {
            "total": len(self.items),
            "done": done,
            "active": active,
            "error": failed,
            "canceled": canceled,
            "queued": queued,
            "finished": done + failed + canceled == len(self.items),
        }

    @property
    def has_active(self) -> bool:
        """True while any item is queued or being processed (TTL must not delete it)."""
        return any(i.status in ("queued", "downloading", "converting") for i in self.items)

    def item_by_id(self, item_id: str) -> Item | None:
        return next((i for i in self.items if i.id == item_id), None)

    def touch(self) -> None:
        """Files are kept for the configured TTL after the last download."""
        self.expires_at = time.time() + settings.file_ttl_minutes * 60

    def to_dict(self) -> dict:
        total = len(self.items)
        return {
            "id": self.id,
            "album": self.album,
            "counts": self.counts,
            "playlistTruncated": self.playlist_truncated,
            "rejected": self.rejected,
            "expiresAt": int(self.expires_at),
            "zipUrl": f"/api/jobs/{self.id}/zip" if self.counts["done"] else None,
            "items": [i.to_dict(self.id, total) for i in self.items],
        }

    def cleanup(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)


JOBS: dict[str, Job] = {}


def get_job(job_id: str) -> Job:
    from fastapi import HTTPException

    job = JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Bu dönüşüm bulunamadı veya süresi doldu.")
    return job


def _mp3_files(job: Job) -> list[tuple[Item, Path]]:
    result = []
    for item in sorted(job.items, key=lambda i: i.index):
        if item.status == "done" and item.filepath and item.filepath.is_file():
            result.append((item, item.filepath))
    return result


def build_zip(job: Job) -> Path | None:
    """Bundle finished MP3s into one ZIP, reusing it while the file set is unchanged."""
    pairs = _mp3_files(job)
    if not pairs:
        return None

    signature = tuple((item.id, p.stat().st_size) for item, p in pairs)
    if job.zip_path and job.zip_signature == signature and job.zip_path.is_file():
        return job.zip_path

    folder = _safe_folder(job.album) + "/" if job.album else ""
    job.dir.mkdir(parents=True, exist_ok=True)
    target = job.dir / "rasify.zip"
    tmp = job.dir / "rasify.zip.part"
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as archive:
        for item, path in pairs:
            safe_title = path.stem or item.title or item.video_id
            archive.write(path, arcname=f"{folder}{item.index:02d} - {safe_title}.mp3")
    tmp.replace(target)

    job.zip_path = target
    job.zip_signature = signature
    return target


def sweep_expired() -> list[str]:
    """Drop jobs whose TTL passed, but never one that is still working."""
    now = time.time()
    expired = [
        jid
        for jid, job in JOBS.items()
        if job.expires_at <= now and not job.has_active
    ]
    for jid in expired:
        JOBS.pop(jid, None)
    return expired


def purge_disk(keep: set[str]) -> None:
    """Delete every data subfolder that no live job owns."""
    data_dir = settings.data_dir
    if not data_dir.is_dir():
        return
    for entry in data_dir.iterdir():
        if entry.is_dir() and entry.name not in keep:
            shutil.rmtree(entry, ignore_errors=True)
        elif entry.is_file() and entry.name not in PROTECTED_FILES:
            entry.unlink(missing_ok=True)
