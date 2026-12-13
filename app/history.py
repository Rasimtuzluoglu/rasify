"""Kalıcı dönüşüm geçmişi: son N iş diskte tutulur."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from config import settings

PATH: Path = settings.data_dir / "history.json"
_lock = asyncio.Lock()
_entries: list[dict] = []


def load() -> list[dict]:
    """Container açılışında geçmişi diskten oku."""
    global _entries
    try:
        data = json.loads(PATH.read_text("utf-8"))
        if isinstance(data, list):
            _entries = [e for e in data if isinstance(e, dict)][-settings.history_limit :]
    except (OSError, ValueError):
        _entries = []
    return _entries


def entries() -> list[dict]:
    """En yeni kayıt önce."""
    return list(reversed(_entries))


def find(entry_id: str) -> dict | None:
    return next((e for e in _entries if e.get("id") == entry_id), None)


def _write() -> None:
    if settings.history_limit == 0:
        return
    tmp = PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(_entries, ensure_ascii=False), "utf-8")
    tmp.replace(PATH)


async def record(entry: dict) -> None:
    if settings.history_limit == 0:
        return
    async with _lock:
        _entries.append(entry)
        del _entries[: max(0, len(_entries) - settings.history_limit)]
        _write()


async def clear() -> None:
    global _entries
    async with _lock:
        _entries = []
        _write()
