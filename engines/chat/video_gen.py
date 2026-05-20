import os
import subprocess
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

try:
    from config import OUTPUT_DIR, normalize_path
except ImportError:
    OUTPUT_DIR = Path("output")
    def normalize_path(p):
        return str(Path(p))

from engines.shared.ffmpeg import get_ffmpeg
from engines.shared.audio import get_audio_duration


def create_final_video():
    """Create final video from frames and audio"""
    
    gameplay = normalize_path(OUTPUT_DIR / "gameplay.mp4")
    frames_folder = normalize_path(OUTPUT_DIR / "frames")
    audio_folder = normalize_path(OUTPUT_DIR / "audio_temp")
    final_audio = normalize_path(OUTPUT_DIR / "final_audio.mp3")
    output = normalize_path(OUTPUT_DIR / "final.mp4")

    # ===== NUMERIC SORT =====
    def num_sort(files):
        """Sort files by numeric suffix"""
        return sorted(files, key=lambda x: int(x.split("_")[-1].split(".")[0]))

    def num_sort_audio(files):
        """Sort audio files by numeric prefix"""
        return sorted(files, key=lambda x: int(x.split(".")[0]))

    # Check if directories exist
    if not os.path.exists(frames_folder):
        raise Exception(f"Frames folder not found: {frames_folder}")
    if not os.path.exists(audio_folder):
        raise Exception(f"Audio folder not found: {audio_folder}")

    frames = num_sort([f for f in os.listdir(frames_folder) if f.endswith(".png")])
    audios = num_sort_audio([f for f in os.listdir(audio_folder) if f.endswith(".mp3")])

    if not frames:
        raise Exception(f"No frames found in: {frames_folder}")

    if not audios:
        raise Exception(f"No audio segments found in: {audio_folder}")

    # Sync frame and audio count
    count = min(len(frames), len(audios))
    print(f"🎬 Creating video with {count} frames/audio segments...")

    # Check if gameplay exists
    if not os.path.exists(gameplay):
        raise Exception(f"Gameplay file not found: {gameplay}")

    cmd = [get_ffmpeg(), "-y", "-i", gameplay]

    filters = []
    overlay_chain = []
    timeline = 0.0

    # ===== BUILD TIMELINE =====
    for i in range(count):
        frame_path = normalize_path(Path(frames_folder) / frames[i])
        audio_path = normalize_path(Path(audio_folder) / audios[i])

        if not os.path.exists(frame_path):
            print(f"⚠️  Frame not found: {frame_path}")
            continue

        duration = get_audio_duration(audio_path)

        cmd += [
            "-loop", "1",
            "-t", str(duration),
            "-i", frame_path
        ]

        filters.append(
            f"[{i+1}:v]format=rgba,setpts=PTS-STARTPTS+{timeline}/TB[v{i}]"
        )

        overlay_chain.append(
            f"[v{i}]overlay=(W-w)/2:(H-h)/2:enable='between(t,{timeline},{timeline + duration})'"
        )

        timeline += duration

    # ===== CHAIN OVERLAYS =====
    base = "[0:v]"
    chain = []

    for i, overlay in enumerate(overlay_chain):
        chain.append(f"{base}{overlay}[tmp{i}]")
        base = f"[tmp{i}]"

    filter_complex = ";".join(filters + chain)

    # ===== FINAL RENDER =====
    cmd += [
        "-i", final_audio,
        "-filter_complex", filter_complex,
        "-map", base,
        "-map", f"{count+1}:a",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        "-c:a", "aac",
        "-shortest",
        output
    ]

    try:
        print("🎬 Rendering video...")
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
        if result.returncode != 0:
            print(f"❌ Video generation error: {result.stderr}")
            raise Exception(f"FFmpeg error: {result.stderr}")
        print(f"✅ Final video ready: {output}")
    except subprocess.TimeoutExpired:
        raise Exception("Video rendering timed out (>10 minutes)")
    except Exception as e:
        print(f"❌ Error: {e}")
        raise
