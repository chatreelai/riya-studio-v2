import subprocess

def merge_audio(audio_files):

    with open("audio_list.txt", "w") as f:
        for file in audio_files:
            f.write(f"file '{file}'\n")

    subprocess.run([
        "ffmpeg",
        "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", "audio_list.txt",
        "-c", "copy",
        "output/final_audio.mp3"
    ])

    return "output/final_audio.mp3"
