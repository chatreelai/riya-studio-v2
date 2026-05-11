import boto3
import os

polly = boto3.client("polly", region_name="ap-south-1")


def generate_tts(script):

    os.makedirs("output/audio", exist_ok=True)

    lines = script.split("\n")
    audio_files = []

    index = 1

    me_name = None
    other_name = None

    for line in lines:
        if line.startswith("ME:"):
            me_name = line.replace("ME:", "").strip()
        elif line.startswith("OTHER:"):
            other_name = line.replace("OTHER:", "").strip()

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

        if not text:
            continue

        text = text.replace("😂", "").replace("😭", "")

        response = polly.synthesize_speech(
            Text=text,
            OutputFormat="mp3",
            VoiceId="Joanna"
        )

        file_path = f"output/audio/{index}.mp3"

        with open(file_path, "wb") as f:
            f.write(response["AudioStream"].read())

        audio_files.append(file_path)
        index += 1

    return audio_files
