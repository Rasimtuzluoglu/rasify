"""rasify: bulk YouTube -> MP3 converter with a tiny web UI."""

from __future__ import annotations

import asyncio
import io
import shutil
import subprocess
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import history
import worker
from config import APP_VERSION, settings
from jobs import JOBS, Item, Job, build_zip, get_job, purge_disk
from naming import clean_title
from youtube import VIDEO_ID_RE, WATCH_URL, Source, expand_source, parse_sources

STATIC_DIR = Path(__file__).parent / "static"
MAX_ITEMS = settings.max_urls
BACKGROUND_TASKS: list[asyncio.Task] = []


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    purge_disk(set())
    history.load()
    if settings.auto_update:
        await asyncio.to_thread(_auto_update)
    BACKGROUND_TASKS.extend(await worker.start_workers())
    print(f"[rasify] yt-dlp: {worker.ytdlp_version()}", flush=True)
    print(f"[rasify] ffmpeg: {worker.ffmpeg_version()}", flush=True)
    print(f"[rasify] port: {settings.port} · bitrate: {settings.mp3_bitrate}", flush=True)
    try:
        yield
    finally:
        worker.stop_workers(BACKGROUND_TASKS)
        for task in BACKGROUND_TASKS:
            try:
                await asyncio.wait_for(task, timeout=5)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                pass
        BACKGROUND_TASKS.clear()


def _auto_update() -> None:
    print("[rasify] yt-dlp güncelleniyor (YTDLP_AUTO_UPDATE=1)...", flush=True)
    try:
        subprocess.run(
            ["python", "-m", "pip", "install", "--no-cache-dir", "-q", "-U", "yt-dlp[default]"],
            capture_output=True,
            timeout=180,
            check=False,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[rasify] güncelleme atlandı: {exc}", flush=True)


app = FastAPI(title="rasify", lifespan=lifespan)


class JobRequest(BaseModel):
    text: str | None = None
    urls: list[str] | None = None


def _free_mb() -> int:
    try:
        return shutil.disk_usage(settings.data_dir).free // (1024 * 1024)
    except OSError:
        return 0


@app.get("/api/health")
async def health() -> dict:
    return {
        "ok": True,
        "version": APP_VERSION,
        "ytdlp": worker.ytdlp_version(),
        "ffmpeg": worker.ffmpeg_version(),
        "bitrate": settings.mp3_bitrate,
        "parallel": settings.max_parallel,
        "ttlMinutes": settings.file_ttl_minutes,
        "maxUrls": settings.max_urls,
        "maxPlaylistItems": settings.max_playlist_items,
        "zipName": "rasify-mp3.zip",
        "freeDiskMb": _free_mb(),
        "lanUrl": f"http://{settings.lan_ip}:{settings.port}" if settings.lan_ip else None,
        "cookies": bool(settings.cookies_path),
        "asciiFilenames": settings.ascii_filenames,
        "normalizeAudio": settings.normalize_audio,
        "historyLimit": settings.history_limit,
    }


@app.post("/api/jobs")
async def create_job(payload: JobRequest) -> dict:
    raw = payload.text or ""
    if payload.urls:
        raw = "\n".join([raw, *payload.urls])

    sources, rejected = parse_sources(raw)
    if not sources:
        raise HTTPException(
            status_code=400,
            detail=(
                "Geçerli YouTube linki bulunamadı."
                if not rejected
                else "Bu linkler video ya da playlist değil. Kanal/ana sayfa linkleri desteklenmiyor."
            ),
        )

    expansions = await _expand_all(sources)
    items: list[Source] = []
    warnings: list[str] = [_short(url) for url in rejected]
    truncated = False
    album = ""

    for source, result in zip(sources, expansions):
        if isinstance(result, Exception):
            warnings.append(f"{_short(source.url)}: {result}")
            continue
        truncated = truncated or result.truncated
        items.extend(result.items)
        if source.kind == "playlist" and result.title:
            album = clean_title(result.title) or result.title

    if not items:
        detail = warnings[0] if warnings else "Video listesi boş çıktı."
        raise HTTPException(status_code=400, detail=detail)

    if len(items) > MAX_ITEMS:
        items = items[:MAX_ITEMS]
        truncated = True

    # Tek bir playlist'ten gelmiyorsa albüm adı anlamsız olur.
    if len(sources) > 1:
        album = ""

    job = Job(items=[], album=album, playlist_truncated=truncated, rejected=warnings)
    job.items = [
        Item(url=source.url, video_id=source.id, index=index)
        for index, source in enumerate(items, start=1)
    ]
    JOBS[job.id] = job
    job.dir.mkdir(parents=True, exist_ok=True)

    for item in job.items:
        worker.enqueue(job, item)

    await history.record(
        {
            "id": job.id,
            "createdAt": int(job.created_at),
            "album": album,
            "total": len(job.items),
            "ids": [item.video_id for item in job.items],
        }
    )
    return job.to_dict()


@app.get("/api/jobs/{job_id}")
async def read_job(job_id: str) -> dict:
    return get_job(job_id).to_dict()


@app.delete("/api/jobs/{job_id}")
async def delete_job(job_id: str) -> dict:
    job = JOBS.pop(job_id, None)
    if job is None:
        return {"ok": True}
    await worker.cancel_job(job)
    job.cleanup()
    return {"ok": True}


@app.post("/api/jobs/{job_id}/items/{item_id}/cancel")
async def cancel_item(job_id: str, item_id: str) -> dict:
    job = get_job(job_id)
    item = job.item_by_id(item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Satır bulunamadı.")
    if item.status not in ("queued", "downloading", "converting"):
        raise HTTPException(status_code=409, detail="Bu satır zaten bitmiş.")
    await worker.cancel_item(item)
    return job.to_dict()


@app.post("/api/jobs/{job_id}/items/{item_id}/retry")
async def retry_item(job_id: str, item_id: str) -> dict:
    job = get_job(job_id)
    item = job.item_by_id(item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Satır bulunamadı.")
    if item.status not in ("error", "canceled"):
        raise HTTPException(status_code=409, detail="Yalnızca başarısız satırlar yeniden denenebilir.")
    worker.prepare_retry(job, item)
    worker.enqueue(job, item)
    return job.to_dict()


@app.get("/api/history")
async def list_history() -> dict:
    return {"entries": history.entries()}


@app.delete("/api/history")
async def clear_history() -> dict:
    await history.clear()
    return {"ok": True}


@app.post("/api/history/{entry_id}/repeat")
async def repeat_history(entry_id: str) -> dict:
    entry = history.find(entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Geçmiş kaydı bulunamadı.")

    video_ids = [vid for vid in entry.get("ids", []) if isinstance(vid, str) and VIDEO_ID_RE.match(vid)]
    video_ids = video_ids[:MAX_ITEMS]
    if not video_ids:
        raise HTTPException(status_code=400, detail="Bu kayıtta yeniden indirilecek video yok.")

    job = Job(items=[], album=str(entry.get("album") or ""))
    job.items = [
        Item(url=WATCH_URL.format(vid), video_id=vid, index=index)
        for index, vid in enumerate(video_ids, start=1)
    ]
    JOBS[job.id] = job
    job.dir.mkdir(parents=True, exist_ok=True)
    for item in job.items:
        worker.enqueue(job, item)

    await history.record(
        {
            "id": job.id,
            "createdAt": int(job.created_at),
            "album": job.album,
            "total": len(job.items),
            "ids": video_ids,
        }
    )
    return job.to_dict()


@app.get("/api/qr.svg")
async def qr_svg(url: str = Query(..., min_length=8, max_length=300)) -> Response:
    if not url.lower().startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="Yalnızca http(s) adresleri destekleniyor.")
    try:
        import segno
    except ImportError:  # pragma: no cover - imajda kurulu
        raise HTTPException(status_code=501, detail="QR desteği bu imajda yok.") from None

    buffer = io.BytesIO()
    segno.make(url, error="m").save(
        buffer,
        kind="svg",
        scale=5,
        border=2,
        dark="#1c1a16",
        light="#faf9f5",
    )
    return Response(
        content=buffer.getvalue(),
        media_type="image/svg+xml",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@app.api_route("/api/jobs/{job_id}/zip", methods=["GET", "HEAD"])
async def download_zip(job_id: str, background: BackgroundTasks) -> FileResponse:
    job = get_job(job_id)
    async with job._lock:
        path = await asyncio.to_thread(build_zip, job)
    if path is None:
        raise HTTPException(status_code=409, detail="İndirilecek hazır MP3 yok.")

    background.add_task(job.touch)
    return FileResponse(
        path,
        media_type="application/zip",
        filename="rasify-mp3.zip",
    )


@app.api_route("/api/jobs/{job_id}/files/{item_id}", methods=["GET", "HEAD"])
async def download_file(job_id: str, item_id: str, background: BackgroundTasks) -> FileResponse:
    job = get_job(job_id)
    item = job.item_by_id(item_id)
    if item is None or item.status != "done" or not item.filepath or not item.filepath.is_file():
        raise HTTPException(status_code=404, detail="Dosya hazır değil.")

    background.add_task(job.touch)
    return FileResponse(
        item.filepath,
        media_type="audio/mpeg",
        filename=f"{item.index:02d} - {item.filepath.name}",
    )


async def _expand_all(sources: list[Source]) -> list:
    semaphore = asyncio.Semaphore(4)

    async def one(source: Source):
        async with semaphore:
            return await asyncio.to_thread(expand_source, source)

    return await asyncio.gather(*(one(source) for source in sources), return_exceptions=True)


def _short(url: str) -> str:
    return url if len(url) <= 52 else url[:49] + "..."


app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
