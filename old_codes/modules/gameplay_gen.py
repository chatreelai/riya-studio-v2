import os
import random
import subprocess


def generate_gameplay_clip(duration=10):

    gameplay_folder = "gameplay"
    output_file = "output/gameplay.mp4"

    videos = [f for f in os.listdir(gameplay_folder) if f.endswith(".mp4")]

    if not videos:
        print("❌ No gameplay videos found")
        return

    selected = random.choice(videos)
    input_path = f"{gameplay_folder}/{selected}"

    print(f"🎮 Using: {selected}")

    start_time = random.randint(0, 500)

    cmd = [
        "ffmpeg",
        "-y",
        "-ss", str(start_time),
        "-i", input_path,
        "-t", str(duration),

        "-an",

        # 🔥 PERFECT FIXES
        "-vf",
        "crop=608:1080:656:0,scale=720:1280,setpts=1.176*PTS",

        "-r", "30",

        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "16",

        output_file
    ]

    subprocess.run(cmd)

    print("🎮 Gameplay ready:", output_file)
