"""Tests for timestamp / section parsing and format-selector helpers."""

import pytest


@pytest.mark.parametrize(
    "text,expected",
    [
        ("30", 30.0),
        ("90", 90.0),
        ("1:30", 90.0),
        ("01:30", 90.0),
        ("1:00:00", 3600.0),
        ("1:01:01", 3661.0),
        ("00:00:30", 30.0),
        ("1:30.5", 90.5),
    ],
)
def test_parse_timestamp(ytdlr, text, expected):
    assert ytdlr.parse_timestamp(text) == expected


def test_parse_timestamp_strips_whitespace(ytdlr):
    assert ytdlr.parse_timestamp("  45  ") == 45.0


def test_parse_timestamp_invalid_raises(ytdlr):
    with pytest.raises(ValueError):
        ytdlr.parse_timestamp("abc")


def test_parse_section_range_basic(ytdlr):
    assert ytdlr.parse_section_range("30-90") == (30.0, 90.0)


def test_parse_section_range_hhmmss(ytdlr):
    assert ytdlr.parse_section_range("00:00:30-00:01:30") == (30.0, 90.0)


def test_parse_section_range_open_start(ytdlr):
    # Empty start defaults to 0.
    assert ytdlr.parse_section_range("-60") == (0, 60.0)


def test_parse_section_range_open_end(ytdlr):
    # Empty end defaults to None.
    assert ytdlr.parse_section_range("30-") == (30.0, None)


def test_parse_section_range_only_first_dash_splits(ytdlr):
    start, end = ytdlr.parse_section_range("00:00:30-00:01:30")
    assert (start, end) == (30.0, 90.0)


def test_parse_section_range_missing_dash_raises(ytdlr):
    with pytest.raises(ValueError, match="START-END"):
        ytdlr.parse_section_range("3060")


@pytest.mark.parametrize(
    "quality,audio,expected",
    [
        (
            "1080p",
            "best",
            "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
        ),
        (
            "720p",
            "medium",
            "bestvideo[height<=720]+ba[abr<=128]/best[height<=720]",
        ),
        (
            "480p",
            "low",
            "bestvideo[height<=480]+ba[abr<=70]/worst[height<=480]",
        ),
        (
            "144p",
            "best",
            "bestvideo[height<=144]+bestaudio/best[height<=144]",
        ),
    ],
)
def test_build_smart_format(ytdlr, quality, audio, expected):
    assert ytdlr.build_smart_format(quality, audio) == expected


def test_build_smart_format_unknown_quality_defaults_720(ytdlr):
    assert ytdlr.build_smart_format("999p", "best") == (
        "bestvideo[height<=720]+bestaudio/best[height<=720]"
    )


@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://youtube.com/watch?v=abc&list=PL123", True),
        ("https://youtube.com/playlist?list=PL123", True),
        ("https://youtube.com/watch?v=abc", False),
        ("https://youtu.be/abc", False),
    ],
)
def test_url_contains_playlist(ytdlr, url, expected):
    assert ytdlr.url_contains_playlist(url) is expected
