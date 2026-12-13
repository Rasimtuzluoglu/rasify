import pytest

from youtube import friendly_error, parse_sources


def kinds_and_ids(text):
    sources, rejected = parse_sources(text)
    return [(s.kind, s.id) for s in sources], rejected


def test_watch_and_short_links_dedupe():
    sources, rejected = kinds_and_ids(
        "https://www.youtube.com/watch?v=jNQXAC9IVRw\n"
        "https://youtu.be/jNQXAC9IVRw?t=10\n"
        "https://www.youtube.com/shorts/jNQXAC9IVRw"
    )
    assert sources == [("video", "jNQXAC9IVRw")]
    assert rejected == []


def test_watch_with_list_is_video():
    sources, _ = kinds_and_ids(
        "https://www.youtube.com/watch?v=jNQXAC9IVRw&list=PL1234567890abc"
    )
    assert sources == [("video", "jNQXAC9IVRw")]


def test_playlist_only():
    sources, _ = kinds_and_ids(
        "https://www.youtube.com/playlist?list=PL1234567890abc"
    )
    assert sources == [("playlist", "PL1234567890abc")]


def test_channel_is_rejected():
    sources, rejected = kinds_and_ids("https://www.youtube.com/@MeatTheZoo")
    assert sources == []
    assert rejected == ["https://www.youtube.com/@MeatTheZoo"]


def test_mixed_text_extraction():
    text = (
        "bak şu şarkıya: https://youtu.be/jNQXAC9IVRw?t=3 çok iyi, "
        "listesi de https://music.youtube.com/playlist?list=PL1234567890abc"
    )
    sources, _ = kinds_and_ids(text)
    assert sources == [
        ("video", "jNQXAC9IVRw"),
        ("playlist", "PL1234567890abc"),
    ]


def test_links_side_by_side_without_spaces():
    sources, _ = kinds_and_ids(
        "https://youtu.be/jNQXAC9IVRw,https://youtu.be/dQw4w9WgXcQ;"
        "https://youtu.be/qgfLk8Uksxo"
    )
    assert sources == [
        ("video", "jNQXAC9IVRw"),
        ("video", "dQw4w9WgXcQ"),
        ("video", "qgfLk8Uksxo"),
    ]


def test_bulleted_list():
    sources, _ = kinds_and_ids(
        "• https://youtu.be/jNQXAC9IVRw\n- https://youtu.be/dQw4w9WgXcQ"
    )
    assert [s[1] for s in sources] == ["jNQXAC9IVRw", "dQw4w9WgXcQ"]


def test_non_youtube_links_are_ignored():
    sources, rejected = kinds_and_ids("https://vimeo.com/12345 https://example.com")
    assert sources == []
    assert rejected == []


def test_empty_text():
    assert kinds_and_ids("") == ([], [])


@pytest.mark.parametrize(
    ("raw", "needle"),
    [
        ("This video is unavailable", "kullanılamıyor"),
        ("Private video", "gizli"),
        ("Sign in to confirm you're not a bot", "cookies"),
        ("HTTP Error 429: Too Many Requests", "çok fazla istek"),
        ("Something exploded", "İndirilemedi"),
    ],
)
def test_friendly_error(raw, needle):
    assert needle in friendly_error(raw)
