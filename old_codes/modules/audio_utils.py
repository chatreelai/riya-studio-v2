import subprocess


def get_audio_duration(file_path):
    result = subprocess.run(
        [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            file_path
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )

    try:
        return float(result.stdout.strip())
    except:
        return 2.5


# ✅ THIS IS WHAT MAIN.PY NEEDS
def get_audio_durations(audio_files):
    durations = []

    for file in audio_files:
        durations.append(get_audio_duration(file))

    return durations
