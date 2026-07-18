"""Tests for the ProgressHook and PostprocessorHook display classes."""


def test_progress_hook_downloading_with_total(ytdlr, capsys):
    hook = ytdlr.ProgressHook()
    hook({
        "status": "downloading",
        "info_dict": {"title": "My Video"},
        "total_bytes": 1000,
        "downloaded_bytes": 500,
        "speed": 1024,
        "eta": 10,
    })
    out = capsys.readouterr().out
    assert "Downloading: My Video" in out
    assert "50.0%" in out
    # A progress bar (filled + empty blocks) should be rendered.
    assert "█" in out and "░" in out


def test_progress_hook_title_printed_once(ytdlr, capsys):
    hook = ytdlr.ProgressHook()
    for _ in range(2):
        hook({
            "status": "downloading",
            "info_dict": {"title": "Same"},
            "total_bytes": 1000,
            "downloaded_bytes": 250,
        })
    out = capsys.readouterr().out
    assert out.count("Downloading: Same") == 1


def test_progress_hook_fragment_info(ytdlr, capsys):
    hook = ytdlr.ProgressHook()
    hook({
        "status": "downloading",
        "info_dict": {"title": "Frag"},
        "total_bytes": 1000,
        "downloaded_bytes": 100,
        "fragment_index": 3,
        "fragment_count": 10,
    })
    assert "fragment 3/10" in capsys.readouterr().out


def test_progress_hook_downloading_without_total(ytdlr, capsys):
    hook = ytdlr.ProgressHook()
    hook({
        "status": "downloading",
        "info_dict": {"title": "NoTotal"},
        "downloaded_bytes": 2048,
        "speed": 512,
    })
    out = capsys.readouterr().out
    assert "downloaded" in out
    assert "2.00KiB" in out


def test_progress_hook_finished(ytdlr, capsys):
    hook = ytdlr.ProgressHook()
    hook({"status": "finished", "total_bytes": 2048})
    out = capsys.readouterr().out
    assert "Done" in out
    assert "2.00KiB" in out


def test_progress_hook_error(ytdlr, capsys):
    hook = ytdlr.ProgressHook()
    hook({"status": "error", "error": "boom"})
    assert "Error: boom" in capsys.readouterr().out


def test_progress_hook_unknown_status_is_silent(ytdlr, capsys):
    hook = ytdlr.ProgressHook()
    hook({"status": "queued"})
    assert capsys.readouterr().out == ""


def test_progress_hook_unknown_title(ytdlr, capsys):
    hook = ytdlr.ProgressHook()
    hook({"status": "downloading", "total_bytes": 100, "downloaded_bytes": 10})
    assert "Downloading: Unknown" in capsys.readouterr().out


def test_postprocessor_hook_merger_lifecycle(ytdlr, capsys):
    hook = ytdlr.PostprocessorHook()
    hook({"status": "started", "postprocessor": "Merger", "info_dict": {"title": "V"}})
    hook({"status": "finished", "postprocessor": "Merger", "info_dict": {"title": "V"}})
    out = capsys.readouterr().out
    assert "Merging formats for: V" in out
    assert "Merge complete: V" in out


def test_postprocessor_hook_extract_audio_lifecycle(ytdlr, capsys):
    hook = ytdlr.PostprocessorHook()
    hook({"status": "started", "postprocessor": "FFmpegExtractAudio", "info_dict": {"title": "A"}})
    hook({"status": "finished", "postprocessor": "FFmpegExtractAudio", "info_dict": {"title": "A"}})
    out = capsys.readouterr().out
    assert "Extracting audio for: A" in out
    assert "Audio extracted: A" in out


def test_postprocessor_hook_move_files_is_silent(ytdlr, capsys):
    hook = ytdlr.PostprocessorHook()
    hook({"status": "started", "postprocessor": "MoveFiles", "info_dict": {"title": "X"}})
    assert capsys.readouterr().out == ""


def test_postprocessor_hook_other_started(ytdlr, capsys):
    hook = ytdlr.PostprocessorHook()
    hook({"status": "started", "postprocessor": "Custom", "info_dict": {"title": "X"}})
    assert "Custom: X" in capsys.readouterr().out


def test_postprocessor_hook_other_finished_is_silent(ytdlr, capsys):
    hook = ytdlr.PostprocessorHook()
    hook({"status": "finished", "postprocessor": "Custom", "info_dict": {"title": "X"}})
    assert capsys.readouterr().out == ""


def test_postprocessor_hook_unknown_status_is_silent(ytdlr, capsys):
    hook = ytdlr.PostprocessorHook()
    hook({"status": "processing", "postprocessor": "Merger", "info_dict": {"title": "X"}})
    assert capsys.readouterr().out == ""


def test_postprocessor_hook_default_title(ytdlr, capsys):
    hook = ytdlr.PostprocessorHook()
    hook({"status": "started", "postprocessor": "Merger"})
    assert "Merging formats for: Unknown" in capsys.readouterr().out
