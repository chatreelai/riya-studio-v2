import os
import random
import shutil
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


def get_ffmpeg():
    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path:
        return ffmpeg_path
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return "ffmpeg"


def generate_gameplay_clip(duration=10):
    """Generate gameplay background clip"""
    
    gameplay_folder = normalize_path(Path("gameplay"))
    output_file = normalize_path(OUTPUT_DIR / "gameplay.mp4")

    if not os.path.exists(gameplay_folder):
        print(f"[ERROR] Gameplay folder not found: {gameplay_folder}")
        return

    videos = [f for f in os.listdir(gameplay_folder) if f.endswith((".mp4", ".avi", ".mov"))]

    if not videos:
        print("[ERROR] No gameplay videos found in gameplay/")
        return

    selected = random.choice(videos)
    input_path = normalize_path(Path(gameplay_folder) / selected)

    print(f"[*] Using: {selected}")

    start_time = random.randint(0, 500)

    cmd = [
        get_ffmpeg(),
        "-y",
        "-ss", str(start_time),
        "-i", input_path,
        "-t", str(duration),
        "-an",
        "-vf", "crop=608:1080:656:0,scale=720:1280,setpts=1.176*PTS",
        "-r", "30",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "16",
        output_file
    ]

    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
        print(f"[OK] Gameplay ready: {output_file}")
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] Gameplay generation failed: {e.stderr or e}")
