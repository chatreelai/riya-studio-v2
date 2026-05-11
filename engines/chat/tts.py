"""
RIYA TTS Engine (Oracle Compatible)
Supports: Google Cloud TTS (API) > pyttsx3 (Local) > gTTS (Fallback)
"""

import os
import sys
import re
import hashlib
import shutil
import subprocess
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

# Import config with fallbacks
try:
    from config import (
        TTS_ENGINE, TTS_LABEL, TTS_LANGUAGE, OUTPUT_DIR,
        TTS_CACHE_DIR, GOOGLE_TTS_API_KEY, AWS_ACCESS_KEY, AWS_SECRET_KEY, AWS_REGION, normalize_path,
        TTS_CHARACTER_VOICES, TTS_DEFAULT_VOICE
    )
except ImportError as e:
    print(f"[WARN] Config import warning: {e}")
    TTS_ENGINE = "pyttsx3"
    TTS_LABEL = "Local TTS (pyttsx3)"
    TTS_LANGUAGE = "en"
    OUTPUT_DIR = Path("output")
    TTS_CACHE_DIR = OUTPUT_DIR / "tts_cache"
    GOOGLE_TTS_API_KEY = ""
    AWS_ACCESS_KEY = ""
    AWS_SECRET_KEY = ""
    AWS_REGION = "ap-south-1"
    TTS_CHARACTER_VOICES = {}
    TTS_DEFAULT_VOICE = "Joanna"
    def normalize_path(p):
        return str(Path(p))

# Ensure cache dir exists
os.makedirs(str(TTS_CACHE_DIR), exist_ok=True)

# Try imports in priority order
try:
    from google.cloud import texttospeech
    HAS_GOOGLE_API = True
except ImportError:
    HAS_GOOGLE_API = False

try:
    import pyttsx3
    HAS_PYTTSX3 = True
except ImportError:
    HAS_PYTTSX3 = False

try:
    from gtts import gTTS
    HAS_GTTS = True
except ImportError:
    HAS_GTTS = False

try:
    import boto3
    HAS_POLLY = True
except ImportError:
    HAS_POLLY = False


def get_ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return "ffmpeg"


def clean_text(text):
    """Remove emojis and special chars"""
    text = text.replace("’", "'").replace("‘", "'").replace("…", "")
    text = re.sub(r'[^\w\s\.\,\!\?\'"-]', '', text)
    return text.strip()


VISUAL_ONLY_PAUSE = 0.5
IMAGE_PAUSE = 1.0


def has_speakable_text(text):
    """Return True only when TTS should speak the cleaned message."""
    return any(char.isalnum() for char in text)


def is_image(text):
    """Check if text represents an image"""
    return text.lower() in ["[image]", "[img]", "[photo]"]


def generate_silence(output_path, duration=VISUAL_ONLY_PAUSE):
    """Create a short silent MP3 so visual-only frames stay in sync."""
    try:
        cmd = [
            get_ffmpeg(), "-y",
            "-f", "lavfi",
            "-i", "anullsrc=r=24000:cl=mono",
            "-t", str(duration),
            "-q:a", "9",
            output_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
        return result.returncode == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 0
    except Exception:
        return False


def generate_with_polly(text, output_path, voice_id=None):
    """Generate TTS using AWS Polly (premium quality)"""
    try:
        if not HAS_POLLY or not AWS_ACCESS_KEY or not AWS_SECRET_KEY:
            return False
        
        # Use provided voice or fall back to default
        if voice_id is None:
            voice_id = TTS_DEFAULT_VOICE
        
        polly = boto3.client(
            'polly',
            region_name=AWS_REGION,
            aws_access_key_id=AWS_ACCESS_KEY,
            aws_secret_access_key=AWS_SECRET_KEY
        )
        
        response = polly.synthesize_speech(
            Text=text,
            OutputFormat='mp3',
            Engine='neural',  # Use Neural voices for most natural sound
            VoiceId=voice_id
        )
        
        with open(output_path, 'wb') as f:
            f.write(response['AudioStream'].read())
        
        return os.path.exists(output_path) and os.path.getsize(output_path) > 0
    except Exception as e:
        print(f"  [POLLY ERROR] {e}")
        return False


def generate_with_google_api(text, output_path):
    """Generate TTS using Google Cloud API"""
    try:
        if not HAS_GOOGLE_API or not GOOGLE_TTS_API_KEY:
            return False
        
        os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = GOOGLE_TTS_API_KEY
        client = texttospeech.TextToSpeechClient()
        
        synthesis_input = texttospeech.SynthesisInput(text=text)
        voice = texttospeech.VoiceSelectionParams(
            language_code="en-US",
            name="en-US-Neural2-C"
        )
        audio_config = texttospeech.AudioConfig(
            audio_encoding=texttospeech.AudioEncoding.MP3
        )
        
        response = client.synthesize_speech(
            input=synthesis_input, voice=voice, audio_config=audio_config
        )
        
        with open(output_path, 'wb') as f:
            f.write(response.audio_content)
        
        return True
    except Exception as e:
        return False


def generate_with_pyttsx3(text, output_path):
    """Generate TTS using local pyttsx3 (INSTANT, OFFLINE)"""
    try:
        if not HAS_PYTTSX3:
            return False
        
        engine = pyttsx3.init()
        engine.save_to_file(text, output_path)
        engine.runAndWait()
        
        return os.path.exists(output_path) and os.path.getsize(output_path) > 0
    except Exception:
        return False


def generate_with_gtts(text, output_path):
    """Generate TTS using Google Translate (slow but free)"""
    try:
        if not HAS_GTTS:
            return False
        
        tts = gTTS(text=text, lang=TTS_LANGUAGE, slow=False)
        tts.save(output_path)
        
        return os.path.exists(output_path) and os.path.getsize(output_path) > 0
    except Exception:
        return False


def generate_tts(script):
    """Main TTS generator"""
    
    audio_temp_dir = normalize_path(OUTPUT_DIR / "audio_temp")
    os.makedirs(audio_temp_dir, exist_ok=True)
    
    print(f"\n[*] TTS Engine: {TTS_LABEL}")
    
    lines = script.split("\n")
    audio_files = []
    tts_cache = {}
    
    me_name = ""
    other_name = ""
    
    for line in lines:
        if line.startswith("ME:"):
            me_name = line.replace("ME:", "").strip()
        elif line.startswith("OTHER:"):
            other_name = line.replace("OTHER:", "").strip()
    
    index = 1
    
    for line in lines:
        if ":" not in line:
            continue

        sender, text = line.split(":", 1)
        sender = sender.strip()
        text = text.strip()

        if sender in ["ME", "OTHER"]:
            continue

        if sender not in [me_name, other_name]:
            continue

        output_path = normalize_path(Path(audio_temp_dir) / f"{index}.mp3")

        if not text or is_image(text):
            pause_duration = IMAGE_PAUSE if is_image(text) else VISUAL_ONLY_PAUSE
            if generate_silence(output_path, duration=pause_duration):
                audio_files.append(output_path)
                print(f"  âœ“ [{sender}] visual pause... (silence)")
                index += 1
            continue

        clean = clean_text(text)
        if not clean or not has_speakable_text(clean):
            if generate_silence(output_path, duration=VISUAL_ONLY_PAUSE):
                audio_files.append(output_path)
                print(f"  âœ“ [{sender}] pause... (silence)")
                index += 1
            continue

        if clean in tts_cache:
            shutil.copyfile(tts_cache[clean], output_path)
            audio_files.append(output_path)
            print(f"  ✓ [{sender}] {clean[:40]}... (cached)")
            index += 1
            continue

        # Get voice for this character (male/female distinction)
        character_voice = TTS_CHARACTER_VOICES.get(sender, TTS_DEFAULT_VOICE)

        success = False
        engine_used = None

        # Priority 1: AWS Polly (premium)
        if TTS_ENGINE == "aws_polly" and HAS_POLLY:
            if generate_with_polly(clean, output_path, voice_id=character_voice):
                success = True
                engine_used = f"AWS Polly ({character_voice})"

        # Priority 2: Google API
        if not success and TTS_ENGINE == "google_api" and HAS_GOOGLE_API:
            if generate_with_google_api(clean, output_path):
                success = True
                engine_used = "Google API"

        # Priority 3: pyttsx3
        if not success and HAS_PYTTSX3:
            if generate_with_pyttsx3(clean, output_path):
                success = True
                engine_used = "pyttsx3"

        # Priority 4: gTTS
        if not success and HAS_GTTS:
            if generate_with_gtts(clean, output_path):
                success = True
                engine_used = "gTTS"

        if success and os.path.exists(output_path):
            audio_files.append(output_path)
            tts_cache[clean] = output_path
            print(f"  ✓ [{sender}] {clean[:40]}... ({engine_used})")
            index += 1
        else:
            print(f"  ✗ [{sender}] {clean[:40]}... (FAILED)")
            if generate_silence(output_path, duration=VISUAL_ONLY_PAUSE):
                audio_files.append(output_path)
                print(f"  ✓ [{sender}] fallback pause... (silence)")
                index += 1

    if not audio_files:
        print("[WARN] No dialog lines were parsed. Falling back to full script TTS.")
        clean = clean_text(script)
        if clean:
            output_path = normalize_path(Path(audio_temp_dir) / "1.mp3")
            success = False
            engine_used = None
            
            # Use default voice for full script fallback
            character_voice = TTS_DEFAULT_VOICE

            if TTS_ENGINE == "aws_polly" and HAS_POLLY:
                if generate_with_polly(clean, output_path, voice_id=character_voice):
                    success = True
                    engine_used = f"AWS Polly ({character_voice})"

            if not success and TTS_ENGINE == "google_api" and HAS_GOOGLE_API:
                if generate_with_google_api(clean, output_path):
                    success = True
                    engine_used = "Google API"

            if not success and HAS_PYTTSX3:
                if generate_with_pyttsx3(clean, output_path):
                    success = True
                    engine_used = "pyttsx3"

            if not success and HAS_GTTS:
                if generate_with_gtts(clean, output_path):
                    success = True
                    engine_used = "gTTS"

            if success and os.path.exists(output_path):
                audio_files.append(output_path)
                print(f"  ✓ [FULL SCRIPT] {clean[:40]}... ({engine_used})")
            else:
                print("  ✗ [FULL SCRIPT] generation failed")

    print(f"[OK] Generated {len(audio_files)} audio files")
    return audio_files
