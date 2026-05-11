import os

from .tts import generate_tts
from .audio_merge import merge_audio
from .video_gen import create_final_video
from .image_gen import generate_chat_images
from .gameplay_gen import generate_gameplay_clip
from .telegram_sender import send_video
from .cleanup import cleanup_output
from .audio_utils import get_audio_duration, get_total_duration


# =========================
# LOAD SCRIPT
# =========================
def load_script(script_file=None):
    env_script = os.getenv("CHAT_SCRIPT_FILE", "").strip()
    if env_script:
        if os.path.exists(env_script):
            with open(env_script, "r", encoding="utf-8") as f:
                return f.read().strip()
        else:
            print(f"[WARN] CHAT_SCRIPT_FILE not found: {env_script}")

    if script_file:
        if os.path.exists(script_file):
            with open(script_file, "r", encoding="utf-8") as f:
                return f.read().strip()
        else:
            print(f"[WARN] script_file not found: {script_file}")

    folder = "engines/chat/scripts"
    files = sorted(os.listdir(folder))

    if not files:
        return ""

    ui_script_path = os.path.join(folder, "ui_script.txt")
    if os.path.exists(ui_script_path):
        with open(ui_script_path, "r", encoding="utf-8") as f:
            content = f.read().strip()
            if content:
                return content

    for filename in files:
        path = os.path.join(folder, filename)
        if not os.path.isfile(path):
            continue
        with open(path, "r", encoding="utf-8") as f:
            content = f.read().strip()
            if content:
                return content

    return ""


# =========================
# MAIN ENGINE
# =========================
def run_chat(theme=None, speed=1, script_file=None):

    print("🔥 Running Chat Engine")

    script = load_script(script_file)

    if not script:
        print("❌ No script found")
        return

    print("\n--- Script ---\n")
    print(script)

    # =========================
    # THEME
    # =========================
    if not theme:
        print("\nChoose theme:")
        print("1 = WhatsApp Dark")
        print("2 = WhatsApp Light")
        print("3 = iMessage Dark")
        print("4 = iMessage Light")

        choice = input("Enter choice: ").strip()

        themes = {
            "1": "whatsapp_dark",
            "2": "whatsapp_light",
            "3": "imessage_dark",
            "4": "imessage_light"
        }

        if choice not in themes:
            print("❌ Invalid theme")
            return

        theme = themes[choice]
    else:
        print(f"Theme: {theme}")

    # =========================
    # PIPELINE
    # =========================
    print("\n🔊 Generating TTS...")
    audio_files = generate_tts(script)

    print("\n⏱ Calculating duration...")
    total_duration = get_total_duration(audio_files)
    print(f"⏱ Total: {total_duration} sec")

    print("\n🖼 Generating chat frames...")
    generate_chat_images(script, theme)

    print("\n🎮 Generating gameplay...")
    generate_gameplay_clip(duration=total_duration + 1.0)

    print("\n🔊 Merging audio...")
    merge_audio(audio_files, script)

    print("\n🎬 Creating final video...")
    create_final_video()

    telegram_setting = os.getenv("TELEGRAM_ENABLED", "auto").lower()
    telegram_ready = bool(os.getenv("TELEGRAM_BOT_TOKEN", "").strip() and os.getenv("TELEGRAM_CHAT_ID", "").strip())
    if telegram_setting != "false" and telegram_ready:
        print("\n📤 Sending video...")
        if not send_video("output/final.mp4"):
            raise Exception("Video generated, but Telegram upload failed")
    else:
        print("\n[INFO] Telegram upload skipped")

    print("\n🧹 Cleaning output...")
    if os.getenv("CLEAN_TEMP_OUTPUT", "false").lower() == "true":
        cleanup_output()

    print("\n✅ DONE")


# =========================
# CLI ENTRY POINT
# =========================
if __name__ == "__main__":
    import sys
    import argparse
    
    parser = argparse.ArgumentParser(description='Riya Studio - Chat Video Generator')
    parser.add_argument('--theme', type=str, help='Theme: whatsapp_dark, whatsapp_light, imessage_dark, imessage_light')
    parser.add_argument('--speed', type=float, default=1, help='Video speed (0.5-2)')
    parser.add_argument('--script-file', type=str, default=None, help='Path to script file to use for generation')
    
    args = parser.parse_args()
    run_chat(theme=args.theme, speed=args.speed, script_file=args.script_file)
