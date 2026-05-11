import re
import shutil
import subprocess


def get_ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return shutil.which("ffmpeg") or "ffmpeg"


def parse_ffmpeg_duration(stderr):
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", stderr)
    if not match:
        return None

    hours, minutes, seconds = match.groups()
    return (int(hours) * 3600) + (int(minutes) * 60) + float(seconds)


def get_audio_duration(file_path):
    try:
        ffprobe = shutil.which("ffprobe")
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

        return max(duration, 0.5)
    except Exception:
        return 1.0


def get_total_duration(audio_files):
    total = 0

    for file in audio_files:
        total += get_audio_duration(file)

    return int(total)
