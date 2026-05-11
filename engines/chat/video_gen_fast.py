"""
Fast video generation using direct FFmpeg pipeline
"""
import os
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


FFMPEG_FALLBACK = r"C:\Program Files\DownloadHelper CoApp\ffmpeg.exe"

def get_ffmpeg():
    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path:
        return ffmpeg_path
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        pass
    return FFMPEG_FALLBACK


def get_audio_duration(file_path):
    """Get duration of audio file using ffprobe"""
    try:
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
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=10
        )
        return float(result.stdout.strip())
    except:
        return 2.0


def create_final_video_fast():
    """Create final video using direct FFmpeg pipeline - MUCH FASTER"""
    
    frames_folder = normalize_path(OUTPUT_DIR / "frames")
    audio_file = normalize_path(OUTPUT_DIR / "audio" / "merged_audio.wav")
    output = normalize_path(OUTPUT_DIR / "final.mp4")

    print("🎬 Creating final video...")
    
    # Check files exist
    if not os.path.exists(frames_folder):
        raise Exception(f"❌ Frames folder not found: {frames_folder}")
    
    if not os.path.exists(audio_file):
        print(f"⚠️  Merged audio not found, checking audio_temp...")
        audio_folder = normalize_path(OUTPUT_DIR / "audio_temp")
        if not os.path.exists(audio_folder):
            raise Exception(f"❌ Audio folder not found: {audio_folder}")

    # List frames
    frames = sorted([f for f in os.listdir(frames_folder) if f.endswith(".png")],
                   key=lambda x: int(x.split("_")[-1].split(".")[0]))

    if not frames:
        raise Exception(f"❌ No frames found in: {frames_folder}")

    print(f"📝 Found {len(frames)} frames")

    # Use first frame for duration calculation
    if os.path.exists(audio_file):
        duration = get_audio_duration(audio_file)
        fps = max(1, len(frames) / duration)  # Calculate FPS from frame count and audio duration
    else:
        fps = 2  # Default fallback
    
    print(f"⏱  FPS: {fps:.2f}")

    # ===== DIRECT VIDEO CREATION WITH FFMPEG =====
    frame_pattern = normalize_path(Path(frames_folder) / "frame_%03d.png")
    
    ffmpeg_path = get_ffmpeg()

    if os.path.exists(audio_file):
        # With audio
        cmd = [
            ffmpeg_path,
            "-y",  # Overwrite output
            "-hide_banner",
            "-loglevel", "warning",
            "-framerate", str(fps),
            "-i", frame_pattern,
            "-i", audio_file,
            "-c:v", "libx264",  # H.264 codec
            "-preset", "ultrafast",  # Fastest encoding
            "-crf", "23",  # Quality (lower = better, 23 is default)
            "-c:a", "aac",
            "-b:a", "128k",
            "-shortest",
            output
        ]
    else:
        # Without audio (fallback)
        cmd = [
            ffmpeg_path,
            "-y",
            "-hide_banner",
            "-loglevel", "warning",
            "-framerate", str(fps),
            "-i", frame_pattern,
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "23",
            output
        ]
    
    print("🎬 Running FFmpeg (this may take a minute)...")
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='surrogateescape', timeout=180)
        
        if result.returncode != 0:
            print(f"❌ FFmpeg error:\n{result.stderr}")
            raise Exception(f"FFmpeg failed: {result.stderr[:200]}")
        
        if not os.path.exists(output):
            raise Exception("❌ Output file was not created")
        
        size_mb = os.path.getsize(output) / (1024*1024)
        print(f"✅ Video created successfully: {size_mb:.1f} MB")
        print(f"📍 Location: {output}")
        
    except subprocess.TimeoutExpired:
        raise Exception("❌ Video creation timed out (took >3 minutes)")
    except Exception as e:
        raise Exception(f"❌ Video creation error: {str(e)}")


def create_final_video():
    """Wrapper function - uses fast version"""
    return create_final_video_fast()
