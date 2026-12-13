import pytest

from naming import ascii_filename, clean_title


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Sezen Aksu - Gülümse (Official Video)", "Sezen Aksu - Gülümse"),
        ("Song [Official Music Video] 4K", "Song"),
        ("Song (Lyrics)", "Song"),
        ("Song - Official Audio", "Song"),
        ("Song | Lyric Video", "Song"),
        ("Song (feat. Someone)", "Song (feat. Someone)"),
        ("Video Games", "Video Games"),
        ("Nothing to clean", "Nothing to clean"),
        ("", ""),
    ],
)
def test_clean_title(raw, expected):
    assert clean_title(raw) == expected


def test_clean_title_never_empties():
    # Yalnızca gürültüden oluşan başlık korunur
    assert clean_title("(Official Video)") in {"(Official Video)", "Video"}


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Şarkı Çok Güzel", "Sarki Cok Guzel"),
        ("Iğdır'ın Güzel Şeyleri", "Igdir'in Guzel Seyleri"),
        ("Üsküdar'a Gider İken", "Uskudar'a Gider Iken"),
    ],
)
def test_ascii_turkish(raw, expected):
    assert ascii_filename(raw) == expected


def test_ascii_strips_invalid_path_chars():
    assert ascii_filename('A/B: "C" | D?') == "AB C D"


def test_ascii_keeps_non_latin_titles():
    # Kiril başlık "ses"e düşmemeli
    assert ascii_filename("Сектор Газа - Лирика") == "Сектор Газа - Лирика"
    assert ascii_filename("夜に駆ける") == "夜に駆ける"


def test_ascii_falls_back_to_ses():
    assert ascii_filename("???") == "ses"
    assert ascii_filename("") == "ses"


def test_ascii_respects_max_length():
    assert len(ascii_filename("a" * 300)) <= 96
