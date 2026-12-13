"""Dosya adı ve başlık normalizasyonu."""

from __future__ import annotations

import re
import unicodedata

_TRANSLIT = str.maketrans(
    {
        "ç": "c",
        "Ç": "C",
        "ğ": "g",
        "Ğ": "G",
        "ı": "i",
        "İ": "I",
        "ö": "o",
        "Ö": "O",
        "ş": "s",
        "Ş": "S",
        "ü": "u",
        "Ü": "U",
        "â": "a",
        "Â": "A",
        "î": "i",
        "Î": "I",
        "û": "u",
        "Û": "U",
    }
)

_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f]')
_SPACES = re.compile(r"\s+")

# "(Official Video)", "[4K]", "(Lyrics)" gibi gürültü grupları
_BRACKET_NOISE = re.compile(
    r"[\(\[]\s*[^\)\]]*\b(?:official|lyrics?|audio|video|visuali[sz]er|"
    r"remaster(?:ed)?|4k|8k|hd|hq|m/?v|explicit)\b[^\)\]]*[\)\]]",
    re.IGNORECASE,
)
# " - Official Video", " | Lyrics" gibi sonda kalan ekler
_TRAILING_NOISE = re.compile(
    r"\s*[-–—|/]\s*(?:official\s*)?(?:music\s*)?"
    r"(?:video|audio|lyric\s*video|visuali[sz]er)\s*$",
    re.IGNORECASE,
)
_TRAILING_RES = re.compile(r"\s+(?:4k|8k|hd|hq|2160p|1080p)\s*$", re.IGNORECASE)
_EDGE_JUNK = " -–—|_.,:;"


def clean_title(title: str) -> str:
    """ID3/dosya adı için başlıktaki yayın gürültüsünü temizler."""
    original = (title or "").strip()
    if not original:
        return ""

    text = original
    for _ in range(3):
        before = text
        text = _BRACKET_NOISE.sub(" ", text)
        text = _TRAILING_NOISE.sub("", text)
        text = _TRAILING_RES.sub("", text)
        text = _SPACES.sub(" ", text).strip(_EDGE_JUNK)
        if text == before:
            break

    # Aşırı temizlik başlığı yok ettiyse dokunma.
    if len(text) < 2:
        return original
    return text


def ascii_filename(name: str, max_length: int = 96) -> str:
    """FAT/Windows/araç üniteleriyle uyumlu, okunabilir dosya adı üretir.

    Latin dışı bir başlık (Kiril, Arapça, emoji) tamamen boşalırsa, dosya adının
    "ses" olması yerine Unicode hâli korunur.
    """
    text = (name or "").translate(_TRANSLIT)
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("ascii")
    text = _INVALID.sub("", text)
    text = _SPACES.sub(" ", text).strip(" .-_")

    if len(text) < 2:
        fallback = _INVALID.sub(" ", name or "")
        fallback = _SPACES.sub(" ", fallback).strip(" .-_")
        text = fallback or "ses"

    if len(text) > max_length:
        text = text[:max_length].rstrip(" .-_")
    return text or "ses"
