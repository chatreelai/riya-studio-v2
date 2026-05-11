import requests
import os

# =========================
# CONFIG (PUT YOURS HERE)
# =========================
BOT_TOKEN = "8418576361:AAENETZX7gB1YUvYmHcZQ5F-9-AZUPjkM2U"
CHAT_ID = "6480963800"


# =========================
# SEND IMAGES
# =========================
def send_images(theme):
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
            res = requests.post(
                url,
                data={"chat_id": CHAT_ID},
                files={"photo": photo}
            )

        print(f"Sent: {img}")


# =========================
# SEND VIDEO
# =========================
def send_video(file_path):

    if not os.path.exists(file_path):
        print("❌ File not found")
        return

    print("📤 Sending file...")

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendDocument"

    with open(file_path, "rb") as f:
        res = requests.post(
            url,
            data={"chat_id": CHAT_ID},
            files={"document": f},
            timeout=120,
            verify=False   # 🔥 bypass SSL issue
        )

    print(res.text)
    print("✅ Sent")
