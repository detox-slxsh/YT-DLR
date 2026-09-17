"""Tests for the interactive prompt helpers."""

import pytest


def make_input(responses):
    """Return a fake input() that yields queued responses in order."""
    it = iter(responses)

    def fake_input(prompt=""):
        return next(it)

    return fake_input


def test_quality_select_defaults(ytdlr, monkeypatch):
    # Empty answers -> defaults: 720p video (choice 2) + best audio (choice 1).
    monkeypatch.setattr("builtins.input", make_input(["", ""]))
    fmt = ytdlr.interactive_quality_select()
    assert fmt == ytdlr.build_smart_format("720p", "best")


def test_quality_select_explicit_choices(ytdlr, monkeypatch):
    # Video choice 1 -> 1080p, audio choice 3 -> low.
    monkeypatch.setattr("builtins.input", make_input(["1", "3"]))
    fmt = ytdlr.interactive_quality_select()
    assert fmt == ytdlr.build_smart_format("1080p", "low")


def test_quality_select_reprompts_on_out_of_range(ytdlr, monkeypatch, capsys):
    # First video answer is out of range, then valid; audio invalid then valid.
    monkeypatch.setattr("builtins.input", make_input(["9", "3", "5", "2"]))
    fmt = ytdlr.interactive_quality_select()
    assert fmt == ytdlr.build_smart_format("480p", "medium")
    out = capsys.readouterr().out
    assert "Invalid choice. Please enter 1-6." in out
    assert "Invalid choice. Please enter 1-3." in out


def test_quality_select_reprompts_on_non_number(ytdlr, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", make_input(["abc", "2", "xyz", "1"]))
    fmt = ytdlr.interactive_quality_select()
    assert fmt == ytdlr.build_smart_format("720p", "best")
    assert "Please enter a number." in capsys.readouterr().out


def test_playlist_range_both_indices(ytdlr, monkeypatch):
    monkeypatch.setattr("builtins.input", make_input(["2", "5"]))
    assert ytdlr.interactive_playlist_range() == (2, 5)


def test_playlist_range_defaults_to_none(ytdlr, monkeypatch):
    monkeypatch.setattr("builtins.input", make_input(["", ""]))
    assert ytdlr.interactive_playlist_range() == (None, None)


def test_playlist_range_swaps_when_start_gt_end(ytdlr, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", make_input(["8", "3"]))
    assert ytdlr.interactive_playlist_range() == (3, 8)
    assert "swapping" in capsys.readouterr().out.lower()


def test_playlist_range_non_numeric_treated_as_none(ytdlr, monkeypatch):
    monkeypatch.setattr("builtins.input", make_input(["abc", "5"]))
    assert ytdlr.interactive_playlist_range() == (None, 5)
