import time
import zipfile

import jobs
from config import settings
from jobs import Item, Job, build_zip, purge_disk, sweep_expired


def make_job(tmp_path, monkeypatch, album="", total=2):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    job = Job(items=[], album=album)
    job.items = [Item(url="u", video_id=f"vid{i:08d}", index=i) for i in range(1, total + 1)]
    job.dir.mkdir(parents=True, exist_ok=True)
    return job


def test_counts_include_canceled(tmp_path, monkeypatch):
    job = make_job(tmp_path, monkeypatch, total=3)
    job.items[0].status = "done"
    job.items[1].status = "error"
    job.items[2].status = "canceled"
    counts = job.counts
    assert counts == {
        "total": 3,
        "done": 1,
        "active": 0,
        "error": 1,
        "canceled": 1,
        "queued": 0,
        "finished": True,
    }


def test_has_active(tmp_path, monkeypatch):
    job = make_job(tmp_path, monkeypatch, total=2)
    assert job.has_active
    job.items[0].status = "done"
    job.items[1].status = "downloading"
    assert job.has_active
    job.items[1].status = "canceled"
    assert not job.has_active


def test_build_zip_uses_album_folder(tmp_path, monkeypatch):
    job = make_job(tmp_path, monkeypatch, album="Test Albüm", total=2)
    for index, item in enumerate(job.items, start=1):
        item.status = "done"
        path = job.dir / f"{index:03d}" / f"Sarki {index}.mp3"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x" * 32)
        item.filepath = path

    archive = build_zip(job)
    with zipfile.ZipFile(archive) as zf:
        assert zf.namelist() == [
            "Test Albüm/01 - Sarki 1.mp3",
            "Test Albüm/02 - Sarki 2.mp3",
        ]


def test_build_zip_without_album(tmp_path, monkeypatch):
    job = make_job(tmp_path, monkeypatch, total=1)
    item = job.items[0]
    item.status = "done"
    path = job.dir / "001" / "Sarki.mp3"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    item.filepath = path

    with zipfile.ZipFile(build_zip(job)) as zf:
        assert zf.namelist() == ["01 - Sarki.mp3"]


def test_build_zip_empty(tmp_path, monkeypatch):
    job = make_job(tmp_path, monkeypatch, total=1)
    assert build_zip(job) is None


def test_sweep_skips_active_jobs(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    old = time.time() - 60

    active = Job(items=[Item(url="u", video_id="vid00000001", index=1)])
    active.expires_at = old
    jobs.JOBS["active000001"] = active

    idle = Job(items=[Item(url="u", video_id="vid00000002", index=1)])
    idle.items[0].status = "done"
    idle.expires_at = old
    jobs.JOBS["idle00000001"] = idle

    try:
        removed = sweep_expired()
        assert removed == ["idle00000001"]
        assert "active000001" in jobs.JOBS
        assert "idle00000001" not in jobs.JOBS
    finally:
        jobs.JOBS.clear()


def test_purge_disk_keeps_history_and_live_jobs(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    (tmp_path / "history.json").write_text("[]", encoding="utf-8")
    (tmp_path / "live00000001").mkdir()
    (tmp_path / "dead00000001").mkdir()

    purge_disk({"live00000001"})

    assert (tmp_path / "history.json").is_file()
    assert (tmp_path / "live00000001").is_dir()
    assert not (tmp_path / "dead00000001").exists()
