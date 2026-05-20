"""
Canonical audio duration helpers.
All engine modules should import get_audio_duration() from here.
"""

import subprocess

from .ffmpeg import get_ffmpeg, get_ffprobe, parse_ffmpeg_duration


def get_audio_duration(file_path):
    """Get duration of an audio file in seconds. Returns at least 0.5s."""
    try:
        ffprobe = get_ffprobe()
        if ffprobe:
            result = subprocess.run(
                [
                    ffprobe,
                    "-v", "error",
                    "-show_entries", "format=duration",
                    "-of", "default=noprint_wrappers=1:nokey=1",
                    file_path,
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=20,
            )
            duration = float(result.stdout.strip())
        else:
            result = subprocess.run(
                [get_ffmpeg(), "-hide_banner", "-i", file_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=20,
            )
            duration = parse_ffmpeg_duration(result.stderr)
            if duration is None:
                return 1.0

        # Safety clamp to prevent ultra-fast frames
        return max(duration, 0.5)
    except Exception:
        return 1.0


def get_total_duration(audio_files):
    """Sum durations of all audio files. Returns integer seconds."""
    total = 0
    for file in audio_files:
        total += get_audio_duration(file)
    return int(total)
