"""
RIYA Studio - Configuration (Oracle Compatible)
Clean, production-ready settings for video generation
"""

import os
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Try to load .env file if it exists (optional)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    env_path = Path(__file__).parent / ".env"
    if env_path.exists():
        with open(env_path, "r", encoding="utf-8") as env_file:
            for raw_line in env_file:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))

# ===== PATHS =====
PROJECT_ROOT = Path(__file__).parent.absolute()
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", PROJECT_ROOT / "output"))
SCRIPTS_DIR = Path(os.getenv("SCRIPTS_DIR", PROJECT_ROOT / "engines" / "chat" / "scripts"))
PROJECTS_DIR = PROJECT_ROOT / "projects"
ASSETS_DIR = PROJECT_ROOT / "assets"
LOGS_DIR = PROJECT_ROOT / "logs"

for d in [OUTPUT_DIR, SCRIPTS_DIR, PROJECTS_DIR, ASSETS_DIR, LOGS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ===== SYSTEM =====
IS_WINDOWS = sys.platform == "win32"

# ===== API KEYS =====
GOOGLE_TTS_API_KEY = os.getenv("GOOGLE_TTS_API_KEY", "")
AWS_ACCESS_KEY = os.getenv("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")
AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

# ===== TTS (Auto-selects best engine) =====
# Priority: aws_polly (if keys) > google_api (if key) > pyttsx3 (local) > gtts (online fallback)
if AWS_ACCESS_KEY and AWS_SECRET_KEY:
    TTS_ENGINE = "aws_polly"
    TTS_LABEL = "AWS Polly TTS (Premium)"
elif GOOGLE_TTS_API_KEY:
    TTS_ENGINE = "google_api"
    TTS_LABEL = "Google Cloud TTS (API)"
else:
    TTS_ENGINE = "pyttsx3"
    TTS_LABEL = "Local TTS (pyttsx3)"

TTS_LANGUAGE = "en"
TTS_CACHE_DIR = OUTPUT_DIR / "tts_cache"
TTS_CACHE_DIR.mkdir(exist_ok=True)

# ===== CHARACTER VOICE MAPPING (Amazon Polly Neural Voices) =====
# Available Neural Voices:
#   Female: Joanna, Salli, Amy, Kimberly, Ivy (most human-like)
#   Male:   Matthew, Justin, Mark, Daniel, Liam (most human-like)
# Default voice for each character (customizable per script)
TTS_CHARACTER_VOICES = {
    # "Character Name": "VoiceId"  # Use ANY character name from your scripts
    # Example:
    # "Me": "Matthew",        # Male voice - professional
    # "Friend": "Joanna",     # Female voice - warm
    # "Emma": "Salli",        # Female voice - friendly
    # "John": "Mark",         # Male voice - casual
}

# Default voice if character not in mapping (Polly Neural, very human-like)
TTS_DEFAULT_VOICE = os.getenv("TTS_DEFAULT_VOICE", "Joanna")

# ===== VIDEO SETTINGS (ULTRA-FAST) =====
VIDEO_FPS = 30
VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
VIDEO_CODEC = "libx264"
VIDEO_PRESET = "ultrafast"  # Fastest possible
VIDEO_CRF = 32  # Lower quality = faster (0-51, default 23)
VIDEO_BITRATE = "2000k"

# ===== AUDIO =====
AUDIO_BITRATE = "128k"
AUDIO_CODEC = "aac"

# ===== THEMES =====
THEMES = {
    "whatsapp_dark": {
        "name": "WhatsApp Dark",
        "me_bubble_color": (0, 122, 255, 255),
        "other_bubble_color": (44, 44, 46, 255),
    },
    "whatsapp_light": {
        "name": "WhatsApp Light",
        "me_bubble_color": (220, 248, 198, 255),
        "other_bubble_color": (230, 230, 230, 255),
    },
    "imessage_dark": {
        "name": "iMessage Dark",
        "me_bubble_color": (0, 122, 255, 255),
        "other_bubble_color": (100, 100, 100, 255),
    },
    "imessage_light": {
        "name": "iMessage Light",
        "me_bubble_color": (220, 248, 255, 255),
        "other_bubble_color": (230, 230, 230, 255),
    }
}

# ===== UTILITIES =====
def normalize_path(p):
    return str(Path(p))

def get_system_font():
    if IS_WINDOWS:
        for p in ["C:\\Windows\\Fonts\\arial.ttf", "C:\\Windows\\Fonts\\segoeui.ttf"]:
            if os.path.exists(p):
                return p
    else:
        for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]:
            if os.path.exists(p):
                return p
    return None

DEFAULT_FONT = get_system_font()

# ===== TELEGRAM =====
TELEGRAM_ENABLED = os.getenv("TELEGRAM_ENABLED", "False").lower() == "true"
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# ===== LOGGING =====
LOG_LEVEL = "INFO"
