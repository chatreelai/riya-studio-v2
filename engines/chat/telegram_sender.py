"""
Telegram Video Sender
Automatically sends generated videos to Telegram
"""
import requests
import os
import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Load environment variables from project root .env
try:
    from dotenv import load_dotenv
    load_dotenv(PROJECT_ROOT / ".env")
except ImportError:
    pass

# =========================
# CONFIG - LOAD FROM ENVIRONMENT VARIABLES
# =========================
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")


# =========================
# SEND IMAGES
# =========================
def send_images(theme):
    """Send images to Telegram"""
    folder = f"output/{theme}"

    if not os.path.exists(folder):
        print("❌ No images folder")
        return

    images = sorted([
        f for f in os.listdir(folder)
        if f.endswith(".png")
    ])

    if not images:
        print("❌ No images to send")
        return

    print(f"📤 Sending {len(images)} images...")

    for img in images:
        path = f"{folder}/{img}"

        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"

        with open(path, "rb") as photo:
            try:
                res = requests.post(
                    url,
                    data={"chat_id": CHAT_ID},
                    files={"photo": photo},
                    timeout=30
                )
                print(f"Sent: {img}")
            except Exception as e:
                print(f"❌ Failed to send {img}: {e}")


# =========================
# SEND VIDEO
# =========================
def send_video(file_path):
    """Send video to Telegram as document (faster & more reliable)"""
    
    # Resolve absolute path
    if not Path(file_path).is_absolute():
        file_path = str(Path(__file__).parent.parent.parent / file_path)
    
    file_path = str(Path(file_path))
    
    if not os.path.exists(file_path):
        print(f"❌ Video file not found: {file_path}")
        return False

    if not BOT_TOKEN or not CHAT_ID:
        print("❌ Telegram credentials missing!")
        print(f"   Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID environment variables")
        return False

    print(f"📤 Sending video to Telegram...")
    print(f"   File: {file_path}")
    print(f"   Size: {os.path.getsize(file_path) / (1024*1024):.1f} MB")

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendDocument"

    try:
        with open(file_path, "rb") as f:
            files = {"document": f}
            data = {"chat_id": CHAT_ID}
            
            response = requests.post(
                url,
                data=data,
                files=files,
                timeout=300,
                verify=False
            )
            
            # Check response status
            if response.status_code == 200:
                result = response.json()
                if result.get("ok"):
                    print("✅ Video sent to Telegram successfully!")
                    return True
                else:
                    error_msg = result.get("description", "Unknown error")
                    print(f"❌ Telegram API error: {error_msg}")
                    return False
            else:
                print(f"❌ HTTP Error {response.status_code}")
                print(f"   Response: {response.text[:200]}")
                return False
                
    except requests.exceptions.Timeout:
        print("❌ Upload timed out (video too large?)")
        return False
    except Exception as e:
        print(f"❌ Failed to send video: {e}")
        import traceback
        traceback.print_exc()
        return False
