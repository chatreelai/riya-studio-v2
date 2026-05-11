import os
import subprocess
from modules.audio_utils import get_audio_duration


def create_final_video():

    gameplay = "output/gameplay.mp4"
    frames_folder = "output/frames"
    audio_file = "output/final_audio.mp3"
    output = "output/final.mp4"

    frames = sorted([f for f in os.listdir(frames_folder) if f.endswith(".png")])

    if not frames:
        raise Exception("❌ No frames found")

    cmd = ["ffmpeg", "-y", "-i", gameplay]

    filters = []
    overlay_chain = []
    timeline = 0

    # =========================
    # LOAD FRAMES WITH TIMING
    # =========================
    for i, frame in enumerate(frames):

        frame_path = f"{frames_folder}/{frame}"
        audio_path = f"output/audio/{i+1}.mp3"

        if not os.path.exists(audio_path):
            continue

        duration = get_audio_duration(audio_path)

        cmd += [
            "-loop", "1",
            "-t", str(duration),
            "-i", frame_path
        ]

        # prepare frame timing
        filters.append(
            f"[{i+1}:v]format=rgba,setpts=PTS-STARTPTS+{timeline}/TB[v{i}]"
        )

        # show ONLY during its time (fix overlap)
        overlay_chain.append(
            f"[v{i}]overlay=(W-w)/2:(H-h)/2:enable='between(t,{timeline},{timeline + duration})'"
        )

        timeline += duration

    # =========================
    # BUILD FILTER CHAIN
    # =========================
    base = "[0:v]"
    chain = []

    for i, overlay in enumerate(overlay_chain):
        chain.append(f"{base}{overlay}[tmp{i}]")
        base = f"[tmp{i}]"

    filter_complex = ";".join(filters + chain)

    # =========================
    # FINAL RENDER (WITH AUDIO)
    # =========================
    cmd += [
        "-i", audio_file,
        "-filter_complex", filter_complex,

        "-map", base,
        "-map", f"{len(frames)+1}:a",

        "-c:v", "libx264",
        "-profile:v", "high",
        "-level", "4.0",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",

        "-c:a", "aac",
        "-b:a", "128k",

        "-shortest",
        output
    ]

    subprocess.run(cmd)

    print("🎬 Final video ready:", output)
