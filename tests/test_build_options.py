"""Tests for build_options(), which translates parsed args into yt-dlp opts."""

from types import SimpleNamespace

import pytest


def make_args(**overrides):
    base = dict(
        format="bestvideo+bestaudio",
        output=None,
        single=False,
        url_contains_playlist=False,
        verbose=False,
        download_sections=None,
        precise_cuts=False,
        start_index=None,
        end_index=None,
        audio_only=False,
        audio_format="mp3",
        audio_bitrate=192,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def build(ytdlr, **overrides):
    return ytdlr.build_options(make_args(**overrides), progress_hook="P", postprocessor_hook="PP")


def test_core_options(ytdlr):
    opts = build(ytdlr)
    assert opts["format"] == "bestvideo+bestaudio"
    assert opts["quiet"] is True
    assert opts["ignoreerrors"] is False
    assert opts["merge_output_format"] == "mp4"
    assert opts["progress_hooks"] == ["P"]
    assert opts["postprocessor_hooks"] == ["PP"]


def test_default_output_single(ytdlr):
    opts = build(ytdlr, single=True)
    assert opts["outtmpl"] == ytdlr.DEFAULT_SINGLE_OUTPUT
    assert opts["noplaylist"] is True


def test_default_output_playlist(ytdlr):
    opts = build(ytdlr, single=False, url_contains_playlist=True)
    assert opts["outtmpl"] == ytdlr.DEFAULT_OUTPUT


def test_default_output_non_playlist_url(ytdlr):
    opts = build(ytdlr, single=False, url_contains_playlist=False)
    assert opts["outtmpl"] == ytdlr.DEFAULT_SINGLE_OUTPUT


def test_explicit_output_wins(ytdlr):
    opts = build(ytdlr, output="custom.%(ext)s")
    assert opts["outtmpl"] == "custom.%(ext)s"


def test_ffmpeg_args_quiet_default(ytdlr):
    opts = build(ytdlr)
    assert opts["postprocessor_args"]["ffmpeg_o"] == ["-hide_banner", "-loglevel", "warning"]


def test_ffmpeg_args_verbose(ytdlr):
    opts = build(ytdlr, verbose=True)
    assert opts["postprocessor_args"]["ffmpeg_o"] == [
        "-fflags", "+genpts", "-avoid_negative_ts", "make_zero",
    ]


def test_section_download_adds_sync_flags(ytdlr):
    opts = build(ytdlr, single=True, download_sections="30-60")
    ffmpeg_o = opts["postprocessor_args"]["ffmpeg_o"]
    assert "-fflags" in ffmpeg_o and "+genpts" in ffmpeg_o
    assert "download_ranges" in opts
    assert "force_keyframes_at_cuts" not in opts


def test_section_download_precise_cuts(ytdlr):
    opts = build(ytdlr, single=True, download_sections="30-60", precise_cuts=True)
    assert opts["force_keyframes_at_cuts"] is True


def test_playlist_items_range(ytdlr):
    opts = build(ytdlr, start_index=2, end_index=5)
    assert opts["playlist_items"] == "2-5"


def test_playlist_items_open_end(ytdlr):
    opts = build(ytdlr, start_index=3, end_index=None)
    assert opts["playlist_items"] == "3-"


def test_playlist_items_open_start(ytdlr):
    opts = build(ytdlr, start_index=None, end_index=4)
    assert opts["playlist_items"] == "1-4"


def test_range_with_single_raises(ytdlr):
    with pytest.raises(ValueError, match="Range cannot be used"):
        build(ytdlr, single=True, start_index=1, end_index=3)


def test_audio_only_postprocessor(ytdlr):
    opts = build(ytdlr, audio_only=True, audio_format="m4a", audio_bitrate=256)
    pp = opts["postprocessors"][0]
    assert pp["key"] == "FFmpegExtractAudio"
    assert pp["preferredcodec"] == "m4a"
    assert pp["preferredquality"] == "256"


def test_missing_url_contains_playlist_attr_defaults_false(ytdlr):
    # getattr(..., 'url_contains_playlist', False) should not raise when absent.
    args = make_args()
    del args.url_contains_playlist
    opts = ytdlr.build_options(args, "P", "PP")
    assert opts["outtmpl"] == ytdlr.DEFAULT_SINGLE_OUTPUT
