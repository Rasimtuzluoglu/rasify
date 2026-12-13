import asyncio

import pytest
from mutagen.id3 import ID3

import worker
from config import settings
from jobs import Item, Job


def make_mp3(path, size=2048):
    path.write_bytes(b"\xff\xfb\x90\x00" + b"\x00" * (size - 4))


def test_finalize_cleans_name_and_writes_tags(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    monkeypatch.setattr(settings, "ascii_filenames", True)

    out_dir = tmp_path / "001"
    out_dir.mkdir()
    source = out_dir / "Sezen Aksu - Gülümse (Official Video).mp3"
    make_mp3(source)

    job = Job(items=[], album="Gülümse")
    item = Item(url="u", video_id="vid00000001", index=1)
    item.title = "Sezen Aksu - Gülümse (Official Video)"
    job.items = [item]

    worker._finalize(job, item, out_dir)

    assert item.status == "done"
    assert item.title == "Sezen Aksu - Gülümse"
    assert item.filepath.name == "Sezen Aksu - Gulumse.mp3"
    assert not source.exists()

    tags = ID3(item.filepath)
    assert str(tags.getall("TIT2")[0].text[0]) == "Sezen Aksu - Gülümse"
    assert str(tags.getall("TALB")[0].text[0]) == "Gülümse"
    assert str(tags.getall("TRCK")[0].text[0]) == "1/1"


def test_finalize_keeps_unicode_when_disabled(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    monkeypatch.setattr(settings, "ascii_filenames", False)

    out_dir = tmp_path / "001"
    out_dir.mkdir()
    make_mp3(out_dir / "Şarkı.mp3")

    job = Job(items=[])
    item = Item(url="u", video_id="vid00000002", index=1)
    job.items = [item]

    worker._finalize(job, item, out_dir)
    assert item.filepath.name == "Şarkı.mp3"


def test_finalize_without_mp3_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    out_dir = tmp_path / "001"
    out_dir.mkdir()

    job = Job(items=[])
    item = Item(url="u", video_id="vid00000003", index=1)
    job.items = [item]

    worker._finalize(job, item, out_dir)
    assert item.status == "error"
    assert "MP3" in item.error


def test_cancel_item_marks_canceled():
    item = Item(url="u", video_id="vid00000004", index=1)
    assert item.status == "queued"

    killed = asyncio.run(worker.cancel_item(item))
    assert killed is False
    assert item.status == "canceled"
    assert item.error == "İptal edildi."


def test_prepare_retry_resets_item(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    job = Job(items=[])
    job.dir.mkdir(parents=True)
    out_dir = job.dir / "001"
    out_dir.mkdir()
    (out_dir / "eski.mp3").write_bytes(b"x")

    item = Item(url="u", video_id="vid00000005", index=1)
    item.status = "error"
    item.error = "hata"
    item.filepath = out_dir / "eski.mp3"
    job.items = [item]

    worker.prepare_retry(job, item)

    assert item.status == "queued"
    assert item.error == ""
    assert item.filepath is None
    assert not out_dir.exists()
