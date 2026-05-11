import os
from modules.audio_merge import merge_audio
from modules.tts_gen import generate_tts
from modules.audio_utils import get_audio_duration
from modules.image_gen import generate_chat_images
from modules.gameplay_gen import generate_gameplay_clip
from modules.video_gen import create_final_video
from modules.telegram_sender import send_video


# =========================
# LOAD SCRIPT
# =========================
def load_script(folder):
    files = sorted(os.listdir(folder))
    if not files:
        return ""

    path = os.path.join(folder, files[0])

    with open(path, "r", encoding="utf-8") as f:
        return f.read().strip()


print("🔥 Script started")

# =========================
# CONTENT TYPE
# =========================
print("\nChoose content type:")
print("1 = Chat Story")
print("2 = Scary (not ready)")
print("3 = History (not ready)")

ctype = input("Enter choice: ").strip()

if ctype != "1":
    print("⚠️ Only Chat supported for now")
    exit()


# =========================
# THEME (for future use)
# =========================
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
    exit()

theme = themes[choice]


# =========================
# LOAD SCRIPT
# =========================
script = load_script("scripts/chat")

if not script:
    print("❌ No script found")
    exit()

print("\n--- Script ---\n")
print(script)


# =========================
# PROCESS PIPELINE
# =========================
print("\n🔊 Generating TTS...")
audio_files = generate_tts(script)


print("\n⏱ Calculating duration...")
durations = [get_audio_duration(f) for f in audio_files]
total_duration = sum(durations)
print(f"⏱ Total: {int(total_duration)} sec")


print("\n🖼 Generating chat frames...")
generate_chat_images(script, theme)


print("\n🎮 Generating gameplay...")
generate_gameplay_clip(duration=int(total_duration))


print("\n🔊 Merging audio...")
merge_audio(audio_files)


print("\n🎬 Creating final video...")
create_final_video()


print("\n📤 Sending video...")
send_video("output/final.mp4")


print("\n✅ DONE")
