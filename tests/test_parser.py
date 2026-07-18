"""Tests for the argument parser and its custom error behaviour."""

import pytest


def test_parse_minimal_url(ytdlr):
    args = ytdlr.build_parser().parse_args(["https://youtu.be/x"])
    assert args.url == "https://youtu.be/x"
    assert args.single is False
    assert args.audio_only is False
    assert args.audio_format == "mp3"
    assert args.audio_bitrate == 192


def test_parse_flags(ytdlr):
    args = ytdlr.build_parser().parse_args(
        ["URL", "-i", "-a", "-c", "opus", "-b", "320", "-k", "-l", "-y", "-V"]
    )
    assert args.single is True
    assert args.audio_only is True
    assert args.audio_format == "opus"
    assert args.audio_bitrate == 320
    assert args.precise_cuts is True
    assert args.list_formats is True
    assert args.yes is True
    assert args.verbose is True


def test_parse_format_and_output(ytdlr):
    args = ytdlr.build_parser().parse_args(["URL", "-f", "137+140", "-o", "out.mp4"])
    assert args.format == "137+140"
    assert args.output == "out.mp4"


def test_parse_download_sections(ytdlr):
    args = ytdlr.build_parser().parse_args(["URL", "-t", "30-90"])
    assert args.download_sections == "30-90"


def test_url_is_optional(ytdlr):
    args = ytdlr.build_parser().parse_args([])
    assert args.url is None


def test_audio_bitrate_type_is_int(ytdlr):
    args = ytdlr.build_parser().parse_args(["URL", "-b", "128"])
    assert isinstance(args.audio_bitrate, int)


def test_invalid_bitrate_calls_error(ytdlr, capsys):
    with pytest.raises(SystemExit) as exc:
        ytdlr.build_parser().parse_args(["URL", "-b", "notanumber"])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    # Custom error() prints the full help (which contains the examples block).
    assert "examples:" in err
    assert "error:" in err


def test_full_help_error_prints_help(ytdlr, capsys):
    parser = ytdlr.build_parser()
    with pytest.raises(SystemExit) as exc:
        parser.error("boom")
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "all options:" in err
    assert "boom" in err


def test_parse_args_wrapper(ytdlr, monkeypatch):
    monkeypatch.setattr(ytdlr.sys, "argv", ["prog", "URL", "-y"])
    args = ytdlr.parse_args()
    assert args.url == "URL"
    assert args.yes is True
