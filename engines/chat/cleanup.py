import os
import shutil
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


def cleanup_output():
    """Clean temporary output files (keep final.mp4)"""
    
    # Only clean temporary folders
    folders = [
        normalize_path(OUTPUT_DIR / "audio"),
        normalize_path(OUTPUT_DIR / "audio_temp"),
        normalize_path(OUTPUT_DIR / "frames")
    ]

    # Clean folders but recreate them
    for folder in folders:
        if os.path.exists(folder):
            try:
                shutil.rmtree(folder)
                os.makedirs(folder, exist_ok=True)
            except Exception as e:
                print(f"[WARN] Could not clean {folder}: {e}")

    print("[OK] Temporary files cleaned")
