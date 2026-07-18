"""Tests for the byte / speed / ETA formatting helpers."""

import math

import pytest


def test_format_bytes_none(ytdlr):
    assert ytdlr.format_bytes(None) == "N/A"


def test_format_bytes_zero(ytdlr):
    assert ytdlr.format_bytes(0) == "0.00B"


@pytest.mark.parametrize(
    "value,expected",
    [
        (512, "512.00B"),
        (1024, "1.00KiB"),
        (1536, "1.50KiB"),
        (1024 ** 2, "1.00MiB"),
        (1024 ** 3, "1.00GiB"),
        (1024 ** 4, "1.00TiB"),
        (1024 ** 5, "1.00PiB"),
        (1024 ** 6, "1024.00PiB"),
    ],
)
def test_format_bytes_units(ytdlr, value, expected):
    assert ytdlr.format_bytes(value) == expected


def test_format_bytes_negative(ytdlr):
    # abs() is used for the threshold check, so the sign is preserved.
    assert ytdlr.format_bytes(-512) == "-512.00B"


def test_format_speed_none(ytdlr):
    assert ytdlr.format_speed(None) == "N/A"


def test_format_speed_appends_per_second(ytdlr):
    assert ytdlr.format_speed(1024) == "1.00KiB/s"


def test_format_eta_none(ytdlr):
    assert ytdlr.format_eta(None) == "N/A"


def test_format_eta_infinity(ytdlr):
    assert ytdlr.format_eta(math.inf) == "N/A"


@pytest.mark.parametrize(
    "seconds,expected",
    [
        (0, "0:00"),
        (5, "0:05"),
        (65, "1:05"),
        (600, "10:00"),
        (3600, "1:00:00"),
        (3661, "1:01:01"),
        (7325, "2:02:05"),
    ],
)
def test_format_eta_values(ytdlr, seconds, expected):
    assert ytdlr.format_eta(seconds) == expected


def test_format_eta_truncates_fractions(ytdlr):
    # int() truncation happens before divmod.
    assert ytdlr.format_eta(59.9) == "0:59"
