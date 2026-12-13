"""Background conversion workers built on the yt-dlp command line."""

from __future__ import annotations

import asyncio
import contextlib
import re
import shutil
import sys
from pathlib import Path

from config import settings
from jobs import JOBS, Item, Job, purge_disk, sweep_expired
from naming import ascii_filename, clean_title
from youtube import _ytdlp_cmd, friendly_error

PERCENT_RE = re.compile(r"\[download\]\s+(\d+(?:\.\d+)?)%")
SPEED_RE = re.compile(r"\bat\s+([\d.]+\s*[KMG]?i?B/s)")
ETA_RE = re.compile(r"\bETA\s+(\d+(?::\d+)+)")
DEST_RE = re.compile(r"\[download\] Destination:\s+(.+?)\s*$")
ERROR_RE = re.compile(r"^ERROR:\s*(.+)$")
TERMINAL = ("done", "error", "canceled")

queue: asyncio.Queue[tuple[Job, Item]] = asyncio.Queue()
RUNNING: dict[str, asyncio.subprocess.Process] = {}
_started = False


def enqueue(job: Job, item: Item) -> None:
    queue.put_nowait((job, item))


async def _pump(stream: asyncio.StreamReader, item: Item) -> str:
    """Read yt-dlp output, keep the item state fresh, return the last ERROR line."""
    last_error = ""
    buffer = b""
    while True:
        chunk = await stream.read(4096)
        if not chunk:
            break
        buffer += chunk
        *lines, buffer = buffer.split(b"\n")
        for raw in lines:
            line = raw.decode("utf-8", "replace").replace("\r", "").strip()
            if not line:
                continue

            if line.startswith("[download]"):
                match = PERCENT_RE.search(line)
                if match:
                    item.percent = float(match.group(1))
                speed = SPEED_RE.search(line)
                if speed:
                    item.speed = speed.group(1)
                eta = ETA_RE.search(line)
                if eta:
                    item.eta = eta.group(1)
                dest = DEST_RE.search(line)
                if dest and not item.title:
                    item.title = Path(dest.group(1)).stem[:120]
            elif line.startswith("[ExtractAudio]"):
                item.status = "converting"
                item.percent = 100.0
            elif line.startswith("["):
                continue
            else:
                err = ERROR_RE.match(line)
                if err:
                    last_error = err.group(1)

    if buffer:
        err = ERROR_RE.match(buffer.decode("utf-8", "replace").strip())
        if err:
            last_error = err.group(1)
    return last_error


def _build_command(item: Item, out_dir: Path) -> list[str]:
    cmd = _ytdlp_cmd() + [
        "--no-playlist",
        "--newline",
        "--no-colors",
        "--no-mtime",
        "-f",
        "bestaudio/best",
        "-x",
        "--audio-format",
        "mp3",
        "--audio-quality",
        settings.mp3_bitrate,
        "--embed-thumbnail",
        "--convert-thumbnails",
        "jpg",
        "--embed-metadata",
        "--trim-filenames",
        "120",
        "--windows-filenames",
        "--retries",
        "3",
        "--fragment-retries",
        "3",
        "--concurrent-fragments",
        "4",
        "--socket-timeout",
        "20",
        "-o",
        str(out_dir / "%(title)s.%(ext)s"),
    ]
    if settings.normalize_audio:
        cmd[1:1] = [
            "--postprocessor-args",
            "ExtractAudio+ffmpeg:-af loudnorm=I=-16:TP=-1.5:LRA=11",
        ]
    cookies = settings.cookies_path
    if cookies:
        cmd[1:1] = ["--cookies", cookies]
    cmd.append(item.url)
    return cmd


def _finalize(job: Job, item: Item, out_dir: Path) -> None:
    """Pick the produced MP3, give it a clean name, drop leftover fragments."""
    mp3s = sorted(out_dir.glob("*.mp3"), key=lambda p: p.stat().st_size, reverse=True)
    if not mp3s:
        item.status = "error"
        item.error = item.error or "MP3 dosyası oluşmadı."
        return

    target = mp3s[0]
    display_title = clean_title(item.title or target.stem) or target.stem

    if settings.ascii_filenames:
        safe = ascii_filename(display_title)
        new_path = out_dir / f"{safe}.mp3"
        if new_path != target:
            with contextlib.suppress(OSError):
                if new_path.exists():
                    new_path.unlink()
                target.rename(new_path)
                target = new_path

    for leftover in out_dir.iterdir():
        if leftover != target:
            with contextlib.suppress(OSError):
                leftover.unlink()

    _write_tags(target, job, item, display_title)

    item.filepath = target
    item.title = display_title[:120]
    item.percent = 100.0
    item.status = "done"
    item.error = ""


def _write_tags(path: Path, job: Job, item: Item, title: str) -> None:
    """Albüm/parça numarası ve temizlenmiş başlığı ID3v2.3 olarak yaz."""
    try:
        from mutagen.id3 import ID3, TALB, TIT2, TRCK

        try:
            tags = ID3(path)
        except Exception:  # noqa: BLE001 - etiketsiz dosya
            tags = ID3()
        if title:
            tags.delall("TIT2")
            tags.add(TIT2(encoding=3, text=title[:120]))
        if job.album:
            tags.delall("TALB")
            tags.add(TALB(encoding=3, text=job.album[:120]))
        tags.delall("TRCK")
        tags.add(TRCK(encoding=3, text=f"{item.index}/{len(job.items)}"))
        tags.save(path, v2_version=3)
    except Exception:  # noqa: BLE001 - etiket yazımı işi bozmasın
        pass


def _clear_partials(out_dir: Path) -> None:
    with contextlib.suppress(OSError):
        for leftover in out_dir.iterdir():
            with contextlib.suppress(OSError):
                leftover.unlink()


async def convert(job: Job, item: Item) -> None:
    if item.status in TERMINAL:
        return

    free_mb = shutil.disk_usage(settings.data_dir).free // (1024 * 1024)
    if free_mb < settings.min_free_mb:
        item.status = "error"
        item.error = f"Diskte yeterli yer yok ({free_mb} MB). Eski dosyaları silip tekrar dene."
        return

    out_dir = job.dir / f"{item.index:03d}"
    out_dir.mkdir(parents=True, exist_ok=True)

    item.status = "downloading"
    item.percent = 0.0
    item.error = ""

    cmd = _build_command(item, out_dir)
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
    except (OSError, FileNotFoundError):
        item.status = "error"
        item.error = "yt-dlp çalıştırılamadı. Container imajını yeniden oluştur."
        return

    RUNNING[item.id] = proc
    pump = asyncio.create_task(_pump(proc.stdout, item))
    timed_out = False
    try:
        await asyncio.wait_for(proc.wait(), timeout=settings.item_timeout_seconds)
    except asyncio.TimeoutError:
        timed_out = True
        with contextlib.suppress(ProcessLookupError):
            proc.kill()
        with contextlib.suppress(Exception):
            await proc.wait()
    except asyncio.CancelledError:
        with contextlib.suppress(ProcessLookupError):
            proc.kill()
        raise
    finally:
        RUNNING.pop(item.id, None)

    last_error = await pump

    if item.status == "canceled":
        _clear_partials(out_dir)
        return

    if timed_out:
        item.status = "error"
        item.error = "İndirme zaman aşımına uğradı."
        return

    if proc.returncode != 0 or last_error:
        _finalize_if_usable(job, item, out_dir)
        if item.status != "done":
            item.status = "error"
            item.error = friendly_error(last_error or f"yt-dlp çıkış kodu {proc.returncode}")
        return

    _finalize(job, item, out_dir)


def _finalize_if_usable(job: Job, item: Item, out_dir: Path) -> None:
    """yt-dlp sometimes exits non-zero after a usable file was produced."""
    if any(out_dir.glob("*.mp3")):
        _finalize(job, item, out_dir)


async def cancel_item(item: Item) -> bool:
    """Stop a running download. Returns True when a process was killed."""
    if item.status not in ("downloading", "converting", "queued"):
        return False
    item.status = "canceled"
    item.error = "İptal edildi."
    item.percent = 0.0
    proc = RUNNING.get(item.id)
    if proc is None:
        return False
    with contextlib.suppress(ProcessLookupError):
        proc.kill()
    return True


async def cancel_job(job: Job) -> None:
    for item in job.items:
        await cancel_item(item)


def prepare_retry(job: Job, item: Item) -> None:
    """Reset one item so it can be queued again."""
    item.status = "queued"
    item.percent = 0.0
    item.speed = ""
    item.eta = ""
    item.error = ""
    item.title = ""
    item.filepath = None
    shutil.rmtree(job.dir / f"{item.index:03d}", ignore_errors=True)
    job.zip_path = None
    job.zip_signature = ()


async def _consumer() -> None:
    while True:
        job, item = await queue.get()
        try:
            if JOBS.get(job.id) is None:
                continue
            if item.status == "canceled":
                continue
            await convert(job, item)
            if JOBS.get(job.id) is None:
                shutil.rmtree(job.dir, ignore_errors=True)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - never let a worker die
            item.status = "error"
            item.error = f"Beklenmeyen hata: {type(exc).__name__}"
        finally:
            queue.task_done()


async def _sweeper() -> None:
    while True:
        await asyncio.sleep(60)
        try:
            for job_id in sweep_expired():
                shutil.rmtree(settings.data_dir / job_id, ignore_errors=True)
            purge_disk(set(JOBS.keys()))
        except Exception:  # noqa: BLE001 - cleanup must never crash the loop
            pass


async def start_workers() -> list[asyncio.Task]:
    global _started
    tasks = [asyncio.create_task(_consumer()) for _ in range(settings.max_parallel)]
    tasks.append(asyncio.create_task(_sweeper()))
    _started = True
    return tasks


def stop_workers(tasks: list[asyncio.Task]) -> None:
    for task in tasks:
        task.cancel()


def ytdlp_version() -> str:
    return _version(["yt-dlp", "--version"])


def ffmpeg_version() -> str:
    return _version(["ffmpeg", "-version"])


_VERSION_CACHE: dict[tuple[str, ...], str] = {}


def _version(cmd: list[str]) -> str:
    key = tuple(cmd)
    if key in _VERSION_CACHE:
        return _VERSION_CACHE[key]
    if cmd[0] != "yt-dlp" and shutil.which(cmd[0]) is None:
        _VERSION_CACHE[key] = "yok"
        return "yok"

    value = "bilinmiyor"
    try:
        from subprocess import run

        result = run(cmd, capture_output=True, text=True, timeout=15, encoding="utf-8", errors="replace")
        line = (result.stdout or result.stderr).strip().splitlines()
        value = line[0].strip() if line else "bilinmiyor"
    except Exception:  # noqa: BLE001
        value = "bilinmiyor"

    _VERSION_CACHE[key] = value
    return value


if __name__ == "__main__":  # pragma: no cover - manual smoke test
    print(sys.version)
