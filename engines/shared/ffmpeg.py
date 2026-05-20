"""
Canonical FFmpeg/ffprobe helper.
All engine modules should import get_ffmpeg() from here.
"""

import re
import shutil


def get_ffmpeg():
    """Locate the ffmpeg binary. Checks PATH first, then imageio_ffmpeg fallback."""
    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path:
        return ffmpeg_path
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return "ffmpeg"


def get_ffprobe():
    """Locate the ffprobe binary."""
    return shutil.which("ffprobe")


def parse_ffmpeg_duration(stderr):
    """Extract duration in seconds from ffmpeg stderr output."""
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", stderr)
    if not match:
        return None

    hours, minutes, seconds = match.groups()
    return (int(hours) * 3600) + (int(minutes) * 60) + float(seconds)
