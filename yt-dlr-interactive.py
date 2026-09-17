#!/usr/bin/env python3
"""Interactive YouTube playlist/video downloader with smart quality selection.

Features:
- Interactive prompts for video and audio quality
- Smart format fallback (finds best available matching your choice)
- Playlist range selection (always asks for playlists)
- Clean custom progress bar (no yt-dlp log spam, errors shown, exits on error)
- Single video mode
- Audio-only mode
- Partial video download by segment
"""

import argparse
import os
import sys
import re
import math
import traceback
from yt_dlp import YoutubeDL
from yt_dlp.utils import download_range_func


class FullHelpArgumentParser(argparse.ArgumentParser):
    """Same as ArgumentParser, but on any parse error print the full
    help (all options + examples) instead of just the short usage line."""

    def error(self, message):
        self.print_help(sys.stderr)
        sys.stderr.write(f"\n{self.prog}: error: {message}\n")
        sys.exit(2)


DEFAULT_OUTPUT = "%(playlist_index)s - %(title)s.%(ext)s"
DEFAULT_SINGLE_OUTPUT = "%(title)s.%(ext)s"

# Quality presets
QUALITY_PRESETS = {
    "1080p": { "label": "1080p (Full HD)" },
    "720p":  { "label": "720p (HD)" },
    "480p":  { "label": "480p (SD)" },
    "360p":  { "label": "360p" },
    "240p":  { "label": "240p" },
    "144p":  { "label": "144p" },
}

AUDIO_PRESETS = {
    "best":   { "label": "Best audio (Opus ~160kbps or AAC 128kbps)" },
    "medium": { "label": "Medium audio (Opus ~70kbps or AAC 128kbps)" },
    "low":    { "label": "Low audio (Opus ~50kbps or AAC 48kbps)" },
}


def parse_timestamp(t):
    raw = t.strip()
    parts = raw.split(":")
    if len(parts) > 3:
        raise ValueError(
            f"'{raw}' has too many ':'-separated fields; use SS, MM:SS or HH:MM:SS"
        )
    try:
        parts = [float(p) for p in parts]
    except ValueError:
        raise ValueError(f"'{raw}' is not a valid timestamp; use SS, MM:SS or HH:MM:SS")
    if any(p < 0 for p in parts):
        raise ValueError(f"'{raw}' contains a negative value; timestamps must be >= 0")
    while len(parts) < 3:
        parts.insert(0, 0)
    h, m, s = parts
    return h * 3600 + m * 60 + s


def parse_section_range(spec):
    if "-" not in spec:
        raise ValueError("-t/--download-sections must look like START-END, e.g. 30-60")
    start_str, end_str = spec.split("-", 1)
    start = parse_timestamp(start_str) if start_str.strip() else 0
    end = parse_timestamp(end_str) if end_str.strip() else None
    if end is not None and end <= start:
        raise ValueError(
            f"section end ({end_str.strip()}) must be greater than start ({start_str.strip() or '0'})"
        )
    return start, end


def format_bytes(num_bytes):
    if num_bytes is None:
        return "N/A"
    for unit in ["B", "KiB", "MiB", "GiB", "TiB"]:
        if abs(num_bytes) < 1024.0:
            return f"{num_bytes:.2f}{unit}"
        num_bytes /= 1024.0
    return f"{num_bytes:.2f}PiB"


def format_speed(speed):
    if speed is None:
        return "N/A"
    return f"{format_bytes(speed)}/s"


def format_eta(seconds):
    if seconds is None or math.isinf(seconds):
        return "N/A"
    mins, secs = divmod(int(seconds), 60)
    hours, mins = divmod(mins, 60)
    if hours > 0:
        return f"{hours}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"


def build_smart_format(video_quality, audio_quality):
    height_map = {
        "1080p": "1080", "720p": "720", "480p": "480",
        "360p": "360", "240p": "240", "144p": "144"
    }
    height = height_map.get(video_quality, "720")
    if audio_quality == "best":
        return f"bestvideo[height<={height}]+bestaudio/best[height<={height}]"
    elif audio_quality == "medium":
        return f"bestvideo[height<={height}]+ba[abr<=128]/best[height<={height}]"
    else:
        return f"bestvideo[height<={height}]+ba[abr<=70]/worst[height<={height}]"


def interactive_quality_select():
    print("\n" + "=" * 50)
    print("  VIDEO QUALITY SELECTION")
    print("=" * 50)
    qualities = list(QUALITY_PRESETS.keys())
    for i, q in enumerate(qualities, 1):
        print(f"  {i}. {QUALITY_PRESETS[q]['label']}")
    while True:
        try:
            choice = input("\nSelect video quality [1-6] (default: 2 for 720p): ").strip()
            if not choice:
                choice = "2"
            idx = int(choice) - 1
            if 0 <= idx < len(qualities):
                video_quality = qualities[idx]
                break
            print("Invalid choice. Please enter 1-6.")
        except ValueError:
            print("Please enter a number.")
    print(f"\n✓ Selected: {QUALITY_PRESETS[video_quality]['label']}")

    print("\n" + "=" * 50)
    print("  AUDIO QUALITY SELECTION")
    print("=" * 50)
    audio_qualities = list(AUDIO_PRESETS.keys())
    for i, aq in enumerate(audio_qualities, 1):
        print(f"  {i}. {AUDIO_PRESETS[aq]['label']}")
    while True:
        try:
            choice = input("\nSelect audio quality [1-3] (default: 1 for Best): ").strip()
            if not choice:
                choice = "1"
            idx = int(choice) - 1
            if 0 <= idx < len(audio_qualities):
                audio_quality = audio_qualities[idx]
                break
            print("Invalid choice. Please enter 1-3.")
        except ValueError:
            print("Please enter a number.")
    print(f"\n✓ Selected: {AUDIO_PRESETS[audio_quality]['label']}")

    fmt = build_smart_format(video_quality, audio_quality)
    print(f"\n📋 Format selector: {fmt}")
    return fmt


def list_formats(url):
    try:
        with YoutubeDL({"quiet": True, "no_warnings": True, "skip_download": True}) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as exc:
        print(f"❌ Could not fetch formats for {url}: {exc}", file=sys.stderr)
        sys.exit(1)
    if not info:
        print(f"❌ No information could be extracted for {url}", file=sys.stderr)
        sys.exit(1)
    if "entries" in info:
        entries = [e for e in info["entries"] if e]
        if not entries:
            print("No videos found.")
            return
        info = entries[0]
        print(f"(Playlist — formats for first video: {info.get('title')})\n")
    formats = info.get("formats", [])
    rows = []
    for f in formats:
        vcodec = f.get("vcodec") or "none"
        acodec = f.get("acodec") or "none"
        if vcodec == "none" and acodec == "none":
            continue
        if vcodec != "none" and acodec != "none":
            kind = "video+audio"
        elif vcodec != "none":
            kind = "video only"
        else:
            kind = "audio only"
        if f.get("height"):
            fps = f" {int(f['fps'])}fps" if f.get("fps") else ""
            quality = f"{f['height']}p{fps}"
        elif f.get("abr"):
            quality = f"{int(f['abr'])}kbps"
        else:
            quality = f.get("format_note") or "-"
        rows.append((
            f.get("format_id", "-"), f.get("ext", "-"), kind, quality, vcodec, acodec,
        ))
    header = ("ID", "EXT", "TYPE", "QUALITY", "VCODEC", "ACODEC")
    widths = [max(len(str(row[i])) for row in ([header] + rows)) for i in range(len(header))]
    def fmt_row(row):
        return "  ".join(str(v).ljust(widths[i]) for i, v in enumerate(row))
    print(fmt_row(header))
    print("  ".join("-" * w for w in widths))
    for row in rows:
        print(fmt_row(row))
    print("\nPick a format id with -f ID, or combine like -f \"137+140\".")


def interactive_playlist_range():
    print("\n" + "=" * 50)
    print("  PLAYLIST RANGE SELECTION")
    print("=" * 50)
    start = input("Start index (1-based, press Enter for 1): ").strip()
    end = input("End index (inclusive, press Enter for last): ").strip()

    def parse_index(value, label, default_desc):
        if not value:
            return None
        if not value.isdigit() or int(value) < 1:
            print(f"Warning: invalid {label} index '{value}', using {default_desc} instead.")
            return None
        return int(value)

    start_idx = parse_index(start, "start", "1")
    end_idx = parse_index(end, "end", "the last item")
    if start_idx is not None and end_idx is not None and start_idx > end_idx:
        print("Warning: start > end, swapping them.")
        start_idx, end_idx = end_idx, start_idx
    return start_idx, end_idx


class ProgressHook:
    """Custom progress display that replaces yt-dlp's verbose output."""

    def __init__(self):
        self.current_title = ""
        self.last_line_len = 0

    def _clear_line(self):
        sys.stdout.write("\r" + " " * self.last_line_len + "\r")
        sys.stdout.flush()

    def _print(self, text):
        self._clear_line()
        sys.stdout.write(text)
        sys.stdout.flush()
        self.last_line_len = len(text)

    def __call__(self, d):
        status = d.get("status")

        if status == "downloading":
            title = d.get("info_dict", {}).get("title", "Unknown")
            if title != self.current_title:
                self.current_title = title
                print(f"\n📥 Downloading: {title}")

            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            downloaded = d.get("downloaded_bytes", 0)
            speed = d.get("speed")
            eta = d.get("eta")
            fragment_index = d.get("fragment_index")
            fragment_count = d.get("fragment_count")

            if total and total > 0:
                pct = downloaded / total * 100
                bar_width = 30
                filled = int(bar_width * downloaded / total)
                bar = "█" * filled + "░" * (bar_width - filled)

                total_str = format_bytes(total)
                dl_str = format_bytes(downloaded)
                speed_str = format_speed(speed)
                eta_str = format_eta(eta)

                if fragment_index and fragment_count:
                    extra = f" | fragment {fragment_index}/{fragment_count}"
                else:
                    extra = ""

                line = f"  [{bar}] {pct:5.1f}%  {dl_str}/{total_str}  {speed_str}  ETA {eta_str}{extra}"
            else:
                dl_str = format_bytes(downloaded)
                speed_str = format_speed(speed)
                line = f"  {dl_str} downloaded  {speed_str}"

            self._print(line)

        elif status == "finished":
            self._clear_line()
            total = d.get("total_bytes") or d.get("total_bytes_estimate", 0)
            print(f"  ✅ Done ({format_bytes(total)})")

        elif status == "error":
            self._clear_line()
            print(f"  ❌ Error: {d.get('error', 'Unknown error')}", file=sys.stderr)


class PostprocessorHook:
    """Show postprocessor progress (merging, converting, etc.)."""

    def __init__(self):
        self.last_msg = ""

    def __call__(self, d):
        status = d.get("status")
        postprocessor = d.get("postprocessor")
        info = d.get("info_dict", {})
        title = info.get("title", "Unknown")

        if status == "started":
            if postprocessor == "Merger":
                print(f"  🔧 Merging formats for: {title}")
            elif postprocessor == "FFmpegExtractAudio":
                print(f"  🔧 Extracting audio for: {title}")
            elif postprocessor == "MoveFiles":
                pass  # too spammy
            else:
                print(f"  🔧 {postprocessor}: {title}")

        elif status == "finished":
            if postprocessor == "Merger":
                print(f"  ✅ Merge complete: {title}")
            elif postprocessor == "FFmpegExtractAudio":
                print(f"  ✅ Audio extracted: {title}")


def build_options(args, progress_hook, postprocessor_hook):
    fmt = args.format
    outtmpl = args.output or (DEFAULT_SINGLE_OUTPUT if args.single or not getattr(args, 'url_contains_playlist', False) else DEFAULT_OUTPUT)

    ydl_opts = {
        "format": fmt,
        "outtmpl": outtmpl,
        "noplaylist": args.single,
        "quiet": True,           # suppress yt-dlp's own output
        "no_warnings": True,
        "ignoreerrors": False,   # EXIT on any error
        "abort_on_unavailable_fragment": True,
        "fragment_retries": 0,
        "progress_hooks": [progress_hook],
        "postprocessor_hooks": [postprocessor_hook],
        "fixup": "detect_or_warn",   # auto-fix a/v sync, timestamps, etc.
        "merge_output_format": "mp4", # consistent container for merged streams
    }

    # Base ffmpeg output args (always hide banner)
    ffmpeg_o = ["-hide_banner", "-loglevel", "warning"]

    # For section downloads without precise cuts, add flags to keep timestamps aligned
    # during stream copy. This helps prevent audio-from-start + video-from-keyframe desync.
    if args.download_sections and not args.precise_cuts:
        ffmpeg_o.extend(["-fflags", "+genpts", "-avoid_negative_ts", "make_zero"])

    if not args.verbose:
        ydl_opts["postprocessor_args"] = {"ffmpeg_o": ffmpeg_o}
    else:
        # Even in verbose mode, apply the sync-fix flags (just without hiding banner)
        ydl_opts["postprocessor_args"] = {"ffmpeg_o": ["-fflags", "+genpts", "-avoid_negative_ts", "make_zero"]}

    if args.start_index is not None or args.end_index is not None:
        if args.single:
            raise ValueError("Range cannot be used with --single mode.")
        start = args.start_index if args.start_index is not None else 1
        end = args.end_index if args.end_index is not None else ""
        ydl_opts["playlist_items"] = f"{start}-{end}"

    if args.download_sections:
        start, end = parse_section_range(args.download_sections)
        ydl_opts["download_ranges"] = download_range_func(None, [(start, end)])
        if args.precise_cuts:
            ydl_opts["force_keyframes_at_cuts"] = True

    if args.audio_only:
        ydl_opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": args.audio_format,
                "preferredquality": str(args.audio_bitrate),
            }
        ]

    return ydl_opts


def build_parser():
    parser = FullHelpArgumentParser(
        description="Interactive YouTube playlist/video downloader with smart quality selection.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
all options:
  url                     YouTube video or playlist URL (required, positional)
  -i, --single            treat the URL as one video, ignore any playlist in it
  -a, --audio-only        keep audio only, drop video
  -c, --audio-format FMT  audio codec when -a is set: mp3/m4a/opus/wav/flac (default: mp3)
  -b, --audio-bitrate N   audio bitrate in kbps when -a is set (default: 192)
  -f, --format SEL        exact format id or selector, overrides interactive quality
  -t, --download-sections R  clip range START-END (seconds or HH:MM:SS), single video only
  -k, --precise-cuts      frame-exact -t cuts; forces full download + re-encode (slow)
  -o, --output TEMPLATE   output filename template (yt-dlp field syntax)
  -l, --list-formats      print available formats for the URL and exit, no download
  -y, --yes               skip interactive prompts, use defaults (720p + best audio)
  -V, --verbose           show all yt-dlp logs + ffmpeg output (off by default)
  -h, --help              show this help and exit

interactive mode (default):
  If you don't specify -f/--format, the script will interactively ask you to
  choose video quality (1080p/720p/480p/360p/240p/144p) and audio quality
  (best/medium/low). It then builds a smart format selector that automatically
  falls back to the best available format matching your choice.

  For playlist URLs, it will also ask for start/end indices unless you use -y.

examples:
  Interactive mode (asks for quality + range):
    %(prog)s "PLAYLIST_URL"

  Skip prompts, use defaults (720p + best audio, full playlist):
    %(prog)s "PLAYLIST_URL" -y

  List formats for a video (no download):
    %(prog)s -l "URL"

  Download with explicit format (no prompts):
    %(prog)s "URL" -f "bestvideo[height<=720]+bestaudio"

  Download only audio as mp3:
    %(prog)s "URL" -a -c mp3

  Download only one video from a playlist URL:
    %(prog)s "URL" -i

  Download seconds 30 to 90 of a single video, fast (default):
    %(prog)s "URL" -i -t 30-90
""",
    )
    parser.add_argument("url", nargs="?", help="YouTube video or playlist URL")
    parser.add_argument(
        "-i", "--single",
        action="store_true",
        help="Treat the URL as one video only, even if it contains a playlist "
             "reference (?list=...). Required if you also use -t/--download-sections.",
    )
    parser.add_argument(
        "-a", "--audio-only",
        action="store_true",
        help="Download and keep only the audio track, discarding video. "
             "The audio is converted using -c/--audio-format and -b/--audio-bitrate.",
    )
    parser.add_argument(
        "-c", "--audio-format",
        default="mp3",
        help="Output audio codec/container to convert to when -a/--audio-only is set. "
             "Common values: mp3, m4a, opus, wav, flac. (default: mp3)",
    )
    parser.add_argument(
        "-b", "--audio-bitrate",
        default=192, type=int,
        help="Target audio bitrate in kbps when -a/--audio-only is set, e.g. 128, 192, 320. "
             "(default: 192)",
    )
    parser.add_argument(
        "-f", "--format",
        help="Exact yt-dlp format selector, skips interactive quality prompts. "
             "Use a single format id from -l/--list-formats output (e.g. -f 22), "
             "or merge a video-only and audio-only id with a plus sign (e.g. -f \"137+140\"). "
             "Also accepts yt-dlp expressions like 'bestvideo[height<=720]+bestaudio'.",
    )
    parser.add_argument(
        "-t", "--download-sections",
        help="Download only part of a single video instead of the whole thing. "
             "Give a START-END range in seconds or HH:MM:SS, e.g. 30-90 or "
             "00:00:30-00:01:30. Requires -i/--single. By default this is a fast "
             "stream copy (no re-encode, no full download) snapped to the "
             "nearest keyframe near START/END; add -k/--precise-cuts for a "
             "frame-exact cut instead.",
    )
    parser.add_argument(
        "-k", "--precise-cuts",
        action="store_true",
        help="Only relevant with -t/--download-sections. Makes the cut land on "
             "the exact frame requested instead of the nearest keyframe. This "
             "forces yt-dlp to download the ENTIRE source video and fully "
             "re-encode it, which is much slower and uses far more data/CPU "
             "than the default fast copy. Leave this off unless you specifically "
             "need frame-accurate trimming.",
    )
    parser.add_argument(
        "-o", "--output",
        help="Output filename template, using yt-dlp field syntax "
             "(e.g. '%%(title)s.%%(ext)s'). Defaults to a numbered "
             "'INDEX - TITLE.ext' for playlists, or 'TITLE.ext' for a single video.",
    )
    parser.add_argument(
        "-l", "--list-formats",
        action="store_true",
        help="Print every available format (id, container, video/audio/both, "
             "resolution or bitrate, and codecs) for the URL, then exit "
             "without downloading anything. Use this first to find a format "
             "id for -f/--format.",
    )
    parser.add_argument(
        "-y", "--yes",
        action="store_true",
        help="Skip all interactive prompts and use default settings: "
             "720p video + best audio, full playlist. Useful for automation/scripts.",
    )
    parser.add_argument(
        "-V", "--verbose",
        action="store_true",
        help="Show all yt-dlp logs, ffmpeg banner and per-frame progress output. "
             "Off by default for a clean custom progress bar.",
    )
    return parser


def parse_args():
    return build_parser().parse_args()


def url_contains_playlist(url):
    return "list=" in url or "playlist?" in url


def main():
    args = parse_args()

    if not args.url:
        args.url = input("Enter YouTube video or playlist URL: ").strip()
        if not args.url:
            print("Error: No URL provided.", file=sys.stderr)
            sys.exit(1)

    if args.list_formats:
        list_formats(args.url)
        return

    is_playlist = url_contains_playlist(args.url)
    args.url_contains_playlist = is_playlist

    # Always define these so build_options() can safely read them
    args.start_index = None
    args.end_index = None

    # Interactive quality selection
    if not args.format and not args.yes and not args.audio_only:
        args.format = interactive_quality_select()
    elif args.yes and not args.format:
        args.format = build_smart_format("720p", "best")
        print(f"Using default format: {args.format}")
    elif args.audio_only and not args.format:
        args.format = "bestaudio/best"

    # Interactive playlist range
    if is_playlist and not args.single and not args.yes:
        print("\n📁 Playlist detected!")
        use_range = input("Do you want to download a specific range? [y/N]: ").strip().lower()
        if use_range in ('y', 'yes'):
            args.start_index, args.end_index = interactive_playlist_range()
        else:
            print("Downloading entire playlist.")
            args.start_index = None
            args.end_index = None

    # Interactive segment selection for single videos
    if not is_playlist and not args.yes and not args.download_sections:
        print("\n" + "=" * 50)
        print("  VIDEO SEGMENT SELECTION")
        print("=" * 50)
        segment = input("Download only a part of this video? [y/N]: ").strip().lower()
        if segment in ('y', 'yes'):
            while True:
                spec = input("Enter time range as START-END (seconds or HH:MM:SS), e.g. 30-90 or 00:00:30-00:01:30: ").strip()
                try:
                    parse_section_range(spec)
                    args.download_sections = spec
                    break
                except ValueError as e:
                    print(f"Invalid format: {e}")
            print("\n  NOTE: Fast cuts (default) may show a few seconds of audio-only")
            print("  before video appears, because video must start on a keyframe.")
            print("  Choose 'y' below for frame-exact cuts (slower but perfect sync).")
            precise = input("Force precise (frame-exact) cuts? (slower, downloads full video) [y/N]: ").strip().lower()
            if precise in ('y', 'yes'):
                args.precise_cuts = True

    try:
        if args.download_sections and not (args.single or not is_playlist):
            raise ValueError("-t/--download-sections needs -i/--single (it only applies to one video, not a whole playlist)")

        progress_hook = ProgressHook()
        postprocessor_hook = PostprocessorHook()
        ydl_opts = build_options(args, progress_hook, postprocessor_hook)
    except ValueError as exc:
        parser = build_parser()
        parser.print_help(sys.stderr)
        sys.stderr.write(f"\n{parser.prog}: error: {exc}\n")
        sys.exit(2)

    print("\n" + "=" * 50)
    print("Starting download...")
    print("=" * 50 + "\n")

    try:
        with YoutubeDL(ydl_opts) as ydl:
            ret = ydl.download([args.url])
        if ret:
            print(f"\n❌ Download finished with errors (exit code {ret}).", file=sys.stderr)
            sys.exit(ret)
        print("\n✅ All downloads completed successfully!")
    except KeyboardInterrupt:
        print("\n⏹️  Download interrupted by user.", file=sys.stderr)
        sys.exit(130)
    except Exception as e:
        print(f"\n❌ Download failed: {e}", file=sys.stderr)
        if args.verbose:
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n⏹️  Interrupted by user.", file=sys.stderr)
        sys.exit(130)
    except EOFError:
        print("\n❌ No input received (stdin closed). Aborting.", file=sys.stderr)
        sys.exit(1)
