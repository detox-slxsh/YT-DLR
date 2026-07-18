"""End-to-end style tests for main(), exercising its branching logic.

External effects (yt-dlp downloads, interactive prompts, argument parsing)
are all stubbed so the control flow can be asserted deterministically.
"""

from types import SimpleNamespace

import pytest


def make_args(**overrides):
    base = dict(
        url="https://youtu.be/x",
        single=False,
        audio_only=False,
        audio_format="mp3",
        audio_bitrate=192,
        format=None,
        download_sections=None,
        precise_cuts=False,
        output=None,
        list_formats=False,
        yes=True,
        verbose=False,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


class FakeYDL:
    """Records the URLs passed to download(); optionally raises."""

    instances = []

    def __init__(self, opts):
        self.opts = opts
        self.downloaded = None
        FakeYDL.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def download(self, urls):
        self.downloaded = urls
        if getattr(FakeYDL, "raise_on_download", None):
            raise FakeYDL.raise_on_download


@pytest.fixture
def patched_ydl(ytdlr, monkeypatch):
    FakeYDL.instances = []
    FakeYDL.raise_on_download = None
    monkeypatch.setattr(ytdlr, "YoutubeDL", FakeYDL)
    return FakeYDL


def set_args(ytdlr, monkeypatch, **overrides):
    monkeypatch.setattr(ytdlr, "parse_args", lambda: make_args(**overrides))


def test_list_formats_short_circuits(ytdlr, monkeypatch):
    set_args(ytdlr, monkeypatch, list_formats=True)
    called = {}
    monkeypatch.setattr(ytdlr, "list_formats", lambda url: called.setdefault("url", url))
    ytdlr.main()
    assert called["url"] == "https://youtu.be/x"


def test_prompts_for_url_when_missing(ytdlr, monkeypatch, patched_ydl):
    set_args(ytdlr, monkeypatch, url=None)
    monkeypatch.setattr("builtins.input", lambda prompt="": "https://youtu.be/typed")
    ytdlr.main()
    assert patched_ydl.instances[0].downloaded == ["https://youtu.be/typed"]


def test_empty_url_exits(ytdlr, monkeypatch, capsys):
    set_args(ytdlr, monkeypatch, url=None)
    monkeypatch.setattr("builtins.input", lambda prompt="": "")
    with pytest.raises(SystemExit) as exc:
        ytdlr.main()
    assert exc.value.code == 1
    assert "No URL provided" in capsys.readouterr().out


def test_yes_uses_default_format(ytdlr, monkeypatch, patched_ydl):
    set_args(ytdlr, monkeypatch, yes=True, format=None)
    ytdlr.main()
    assert patched_ydl.instances[0].opts["format"] == ytdlr.build_smart_format("720p", "best")


def test_audio_only_default_format(ytdlr, monkeypatch, patched_ydl):
    set_args(ytdlr, monkeypatch, yes=False, audio_only=True, format=None)
    monkeypatch.setattr("builtins.input", lambda prompt="": "n")
    ytdlr.main()
    assert patched_ydl.instances[0].opts["format"] == "bestaudio/best"


def test_interactive_quality_invoked(ytdlr, monkeypatch, patched_ydl):
    set_args(ytdlr, monkeypatch, yes=False, audio_only=False, format=None)
    monkeypatch.setattr(ytdlr, "interactive_quality_select", lambda: "chosen-format")
    monkeypatch.setattr("builtins.input", lambda prompt="": "n")
    ytdlr.main()
    assert patched_ydl.instances[0].opts["format"] == "chosen-format"


def test_playlist_range_prompt_yes(ytdlr, monkeypatch, patched_ydl):
    set_args(
        ytdlr, monkeypatch,
        url="https://youtube.com/playlist?list=PL1",
        yes=False, format="f",
    )
    monkeypatch.setattr("builtins.input", lambda prompt="": "y")
    monkeypatch.setattr(ytdlr, "interactive_playlist_range", lambda: (2, 4))
    ytdlr.main()
    assert patched_ydl.instances[0].opts["playlist_items"] == "2-4"


def test_playlist_range_prompt_no(ytdlr, monkeypatch, patched_ydl):
    set_args(
        ytdlr, monkeypatch,
        url="https://youtube.com/playlist?list=PL1",
        yes=False, format="f",
    )
    monkeypatch.setattr("builtins.input", lambda prompt="": "n")
    ytdlr.main()
    assert "playlist_items" not in patched_ydl.instances[0].opts


def test_segment_prompt_declined(ytdlr, monkeypatch, patched_ydl):
    set_args(ytdlr, monkeypatch, url="https://youtu.be/x", yes=False, format="f")
    monkeypatch.setattr("builtins.input", lambda prompt="": "n")
    ytdlr.main()
    assert "download_ranges" not in patched_ydl.instances[0].opts


def test_segment_prompt_accepted(ytdlr, monkeypatch, patched_ydl):
    set_args(ytdlr, monkeypatch, url="https://youtu.be/x", yes=False, format="f")
    answers = iter(["y", "30-90", "y"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    ytdlr.main()
    opts = patched_ydl.instances[0].opts
    assert "download_ranges" in opts
    assert opts["force_keyframes_at_cuts"] is True


def test_segment_prompt_reprompts_on_bad_range(ytdlr, monkeypatch, patched_ydl, capsys):
    set_args(ytdlr, monkeypatch, url="https://youtu.be/x", yes=False, format="f")
    answers = iter(["y", "bogus", "30-90", "n"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    ytdlr.main()
    assert "Invalid format" in capsys.readouterr().out
    assert "download_ranges" in patched_ydl.instances[0].opts


def test_download_success_message(ytdlr, monkeypatch, patched_ydl, capsys):
    set_args(ytdlr, monkeypatch, format="f")
    ytdlr.main()
    assert "completed successfully" in capsys.readouterr().out


def test_download_failure_exits(ytdlr, monkeypatch, patched_ydl, capsys):
    set_args(ytdlr, monkeypatch, format="f")
    patched_ydl.raise_on_download = RuntimeError("boom")
    with pytest.raises(SystemExit) as exc:
        ytdlr.main()
    assert exc.value.code == 1
    assert "Download failed: boom" in capsys.readouterr().out


def test_sections_without_single_on_playlist_exits(ytdlr, monkeypatch, capsys):
    # download_sections on a playlist URL (not single) triggers the guard.
    set_args(
        ytdlr, monkeypatch,
        url="https://youtube.com/playlist?list=PL1",
        yes=True, format="f", download_sections="30-60",
    )
    with pytest.raises(SystemExit) as exc:
        ytdlr.main()
    assert exc.value.code == 2
    assert "needs -i/--single" in capsys.readouterr().err
