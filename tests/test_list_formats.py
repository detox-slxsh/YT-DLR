"""Tests for list_formats(), which prints a formatted table of formats."""


class FakeYDL:
    """Minimal stand-in for yt_dlp.YoutubeDL used as a context manager."""

    info = {}

    def __init__(self, opts):
        self.opts = opts

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def extract_info(self, url, download=False):
        return FakeYDL.info


def patch_ydl(ytdlr, monkeypatch, info):
    FakeYDL.info = info
    monkeypatch.setattr(ytdlr, "YoutubeDL", FakeYDL)


def test_single_video_table(ytdlr, monkeypatch, capsys):
    patch_ydl(ytdlr, monkeypatch, {
        "title": "Vid",
        "formats": [
            {"format_id": "137", "ext": "mp4", "vcodec": "avc1", "acodec": "none",
             "height": 1080, "fps": 30},
            {"format_id": "140", "ext": "m4a", "vcodec": "none", "acodec": "mp4a",
             "abr": 128},
            {"format_id": "22", "ext": "mp4", "vcodec": "avc1", "acodec": "mp4a",
             "height": 720},
            # storyboard / metadata-only entries are skipped:
            {"format_id": "sb0", "ext": "mhtml", "vcodec": "none", "acodec": "none"},
        ],
    })
    ytdlr.list_formats("URL")
    out = capsys.readouterr().out
    assert "video only" in out
    assert "audio only" in out
    assert "video+audio" in out
    assert "1080p 30fps" in out
    assert "128kbps" in out
    assert "sb0" not in out  # skipped
    assert "137" in out and "140" in out and "22" in out


def test_format_note_fallback(ytdlr, monkeypatch, capsys):
    patch_ydl(ytdlr, monkeypatch, {
        "title": "V",
        "formats": [
            {"format_id": "x", "ext": "mp4", "vcodec": "avc1", "acodec": "none",
             "format_note": "tiny"},
            {"format_id": "z", "ext": "mp4", "vcodec": "avc1", "acodec": "none"},
        ],
    })
    ytdlr.list_formats("URL")
    out = capsys.readouterr().out
    assert "tiny" in out
    # Missing height/abr/format_note falls back to "-".
    assert "-" in out


def test_playlist_uses_first_entry(ytdlr, monkeypatch, capsys):
    patch_ydl(ytdlr, monkeypatch, {
        "entries": [
            None,
            {"title": "First", "formats": [
                {"format_id": "18", "ext": "mp4", "vcodec": "avc1", "acodec": "mp4a",
                 "height": 360},
            ]},
        ],
    })
    ytdlr.list_formats("URL")
    out = capsys.readouterr().out
    assert "Playlist" in out
    assert "First" in out
    assert "360p" in out


def test_empty_playlist(ytdlr, monkeypatch, capsys):
    patch_ydl(ytdlr, monkeypatch, {"entries": [None, None]})
    ytdlr.list_formats("URL")
    assert "No videos found." in capsys.readouterr().out
