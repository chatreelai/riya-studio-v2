import subprocess
import os
import shutil
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

try:
    from config import OUTPUT_DIR, ASSETS_DIR, normalize_path
except ImportError:
    OUTPUT_DIR = Path("output")
    ASSETS_DIR = Path("assets")
    def normalize_path(p):
        return str(Path(p))


def get_ffmpeg():
    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path:
        return ffmpeg_path
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return "ffmpeg"


def is_image(text):
    return text.lower() in ["[image]", "[img]", "[photo]"]


def should_thud(text):
    words = ["idiot", "stupid", "fuck", "bitch", "exposed", "finished", "dead", "wtf", "nah"]
    return any(w in text.lower() for w in words)


def run(cmd):
    """Run ffmpeg command silently"""
    try:
        cmd = [get_ffmpeg() if part == "ffmpeg" else part for part in cmd]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    except subprocess.CalledProcessError as e:
        print(f"⚠️  Command failed: {' '.join(cmd)}")


def merge_audio(audio_files, script):
    """Merge audio files with sound effects"""
    
    audio_temp_dir = normalize_path(OUTPUT_DIR / "audio_temp")
    os.makedirs(audio_temp_dir, exist_ok=True)

    lines = script.split("\n")

    final = []
    tts_index = 0
    i = 0

    # SFX paths
    pop_sfx = normalize_path(ASSETS_DIR / "sfx" / "pop.mp3")
    boom_sfx = normalize_path(ASSETS_DIR / "sfx" / "boom.mp3")

    for line in lines:

        if ":" not in line:
            continue

        text = line.split(":", 1)[1].strip()

        if not text:
            continue

        out = normalize_path(Path(audio_temp_dir) / f"{i}.mp3")

        # IMAGE → POP
        if is_image(text):
            if os.path.exists(pop_sfx):
                run([
                    "ffmpeg", "-y",
                    "-i", pop_sfx,
                    "-filter_complex", "[0:a]volume=0.6[a]",
                    "-map", "[a]",
                    "-shortest",
                    out
                ])
            else:
                print(f"⚠️  SFX not found: {pop_sfx}")

        # NORMAL
        else:
            if tts_index >= len(audio_files):
                continue

            tts = audio_files[tts_index]

            if not os.path.exists(tts):
                print(f"⚠️  Audio file not found: {tts}")
                tts_index += 1
                continue

            if not should_thud(text):
                run([
                    "ffmpeg", "-y",
                    "-i", tts,
                    "-c:a", "copy",
                    out
                ])
            else:
                # Add boom effect
                if os.path.exists(boom_sfx):
                    run([
                        "ffmpeg", "-y",
                        "-i", tts,
                        "-i", boom_sfx,
                        "-filter_complex",
                        "[0:a]asetpts=PTS-STARTPTS[a0];"
                        "[1:a]atrim=start=0.25,volume=0.35,adelay=200|200,asetpts=PTS-STARTPTS[a1];"
                        "[a0][a1]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]",
                        "-map", "[aout]",
                        "-shortest",
                        out
                    ])
                else:
                    # Fallback without boom
                    run([
                        "ffmpeg", "-y",
                        "-i", tts,
                        "-c:a", "copy",
                        out
                    ])

            tts_index += 1

        if os.path.exists(out):
            final.append(out)
            i += 1

    # CONCAT
    concat_file = normalize_path(Path.cwd() / "audio_list.txt")
    with open(concat_file, "w", encoding="utf-8") as f:
        for x in final:
            # Use forward slashes for ffmpeg concat
            x_forward = x.replace("\\", "/")
            f.write(f"file '{x_forward}'\n")

    final_audio = normalize_path(OUTPUT_DIR / "final_audio.mp3")
    
    run([
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", concat_file,
        "-c", "copy",
        final_audio
    ])

    # Cleanup concat file
    if os.path.exists(concat_file):
        os.remove(concat_file)

    return final_audio
