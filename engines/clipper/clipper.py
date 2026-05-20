"""
Riya Studio — YouTube Heatmap Clipper Engine
Adapted from: https://github.com/naufaljct48/youtube-heatmap-clipper

Extracts viral moments from YouTube videos using heatmap (Most Replayed) data,
downloads segments via yt-dlp, crops to vertical format via FFmpeg.
"""

import os
import re
import json
import sys
import subprocess
import shutil
import requests
from pathlib import Path
from urllib.parse import urlparse, parse_qs

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from engines.shared.ffmpeg import get_ffmpeg

try:
    from config import OUTPUT_DIR, normalize_path
except ImportError:
    OUTPUT_DIR = Path("output")
    def normalize_path(p):
        return str(Path(p))


# ── Defaults ──
CLIPS_DIR = OUTPUT_DIR / "clips"
MAX_DURATION = 60
MIN_SCORE = 0.40
MAX_CLIPS = 10
PADDING = 10
OUT_WIDTH = 720
OUT_HEIGHT = 1280


def extract_video_id(url):
    """Extract YouTube video ID from URL (watch, shorts, youtu.be)."""
    parsed = urlparse(url)
    if parsed.hostname in ("youtu.be", "www.youtu.be"):
        return parsed.path[1:]
    if parsed.hostname in ("youtube.com", "www.youtube.com"):
        if parsed.path == "/watch":
            return parse_qs(parsed.query).get("v", [None])[0]
        if parsed.path.startswith("/shorts/"):
            return parsed.path.split("/")[2]
    return None


def get_video_info(video_id):
    """Fetch video metadata (title, duration, thumbnail) via yt-dlp."""
    ffmpeg_path = get_ffmpeg()
    ffmpeg_dir = os.path.dirname(ffmpeg_path)
    
    # Build minimal environment with ffmpeg in PATH
    env = {
        "PATH": ffmpeg_dir + os.pathsep + "/usr/local/bin" + os.pathsep + "/usr/bin",
        "HOME": os.environ.get("HOME", ""),
        "USER": os.environ.get("USER", ""),
        "LANG": os.environ.get("LANG", "en_US.UTF-8"),
    }
    
    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--dump-json", "--no-download",
        f"https://youtu.be/{video_id}"
    ]
    print(f"[CLIPPER] get_video_info command: {' '.join(cmd)}")
    
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=30,
            env=env
        )
        print(f"[CLIPPER] get_video_info returncode: {result.returncode}")
        if result.returncode != 0:
            print(f"[CLIPPER] get_video_info stderr: {result.stderr}")
            return None
        data = json.loads(result.stdout)
        return {
            "id": video_id,
            "title": data.get("title", "Unknown"),
            "duration": data.get("duration", 0),
            "thumbnail": data.get("thumbnail", ""),
            "channel": data.get("uploader", "Unknown"),
            "view_count": data.get("view_count", 0),
        }
    except Exception as e:
        print(f"[CLIPPER] get_video_info error: {e}")
        return None


def fetch_heatmap(video_id):
    """Scrape YouTube Most Replayed heatmap segments. No API key needed."""
    url = f"https://www.youtube.com/watch?v={video_id}"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

    try:
        html = requests.get(url, headers=headers, timeout=20).text
    except Exception as e:
        print(f"[CLIPPER] Failed to fetch page: {e}")
        return []

    match = re.search(
        r'"markers":\s*(\[.*?\])\s*,\s*"?markersMetadata"?',
        html, re.DOTALL
    )
    if not match:
        return []

    try:
        markers = json.loads(match.group(1).replace('\\"', '"'))
    except Exception:
        return []

    results = []
    for marker in markers:
        if "heatMarkerRenderer" in marker:
            marker = marker["heatMarkerRenderer"]
        try:
            score = float(marker.get("intensityScoreNormalized", 0))
            if score >= MIN_SCORE:
                start = float(marker["startMillis"]) / 1000
                duration = min(float(marker["durationMillis"]) / 1000, MAX_DURATION)
                results.append({
                    "start": round(start, 1),
                    "duration": round(duration, 1),
                    "end": round(start + duration, 1),
                    "score": round(score, 3),
                })
        except Exception:
            continue

    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:MAX_CLIPS * 2]  # Return more than needed for user selection


def _build_crop_vf(out_w, out_h, crop_mode="default"):
    """Build FFmpeg video filter for cropping."""
    ar_expr = f"{out_w}/{out_h}"

    if crop_mode == "default":
        scale = f"scale='if(gte(iw/ih,{ar_expr}),-2,{out_w})':'if(gte(iw/ih,{ar_expr}),{out_h},-2)'"
        crop = f"crop={out_w}:{out_h}:(iw-{out_w})/2:(ih-{out_h})/2"
        return f"{scale},{crop}"

    elif crop_mode in ("split_left", "split_right"):
        bottom_h = min(320, max(1, out_h - 1))
        top_h = max(1, out_h - bottom_h)
        scaled = f"scale='if(gte(iw/ih,{ar_expr}),-2,{out_w})':'if(gte(iw/ih,{ar_expr}),{out_h},-2)'"

        if crop_mode == "split_left":
            bottom_crop = f"crop={out_w}:{bottom_h}:0:ih-{bottom_h}"
        else:
            bottom_crop = f"crop={out_w}:{bottom_h}:iw-{out_w}:ih-{bottom_h}"

        return (
            f"{scaled}[scaled];"
            f"[scaled]split=2[s1][s2];"
            f"[s1]crop={out_w}:{top_h}:(iw-{out_w})/2:(ih-{out_h})/2[top];"
            f"[s2]{bottom_crop}[bottom];"
            f"[top][bottom]vstack[out]"
        )

    return None


def process_single_clip(video_id, segment, index, total_duration,
                        crop_mode="default", subtitle_lang=None,
                        progress_callback=None, cancel_check=None):
    """
    Download, crop, and export a single vertical clip.
    
    Args:
        video_id: YouTube video ID
        segment: dict with start, duration, score
        index: clip index (1-based)
        total_duration: total video duration in seconds
        crop_mode: "default", "split_left", or "split_right"
        subtitle_lang: language code for subtitles, or None to disable
        progress_callback: fn(stage, detail) for progress updates
        cancel_check: fn() -> bool, returns True if job was cancelled
    
    Returns:
        output file path on success, None on failure
    """
    clips_dir = str(CLIPS_DIR)
    os.makedirs(clips_dir, exist_ok=True)

    start = max(0, segment["start"] - PADDING)
    end = min(segment["start"] + segment["duration"] + PADDING, total_duration)

    if end - start < 3:
        print(f"[CLIPPER] Segment too short ({end-start:.1f}s), skipping")
        return None

    temp_file = normalize_path(CLIPS_DIR / f"temp_{index}.mkv")
    cropped_file = normalize_path(CLIPS_DIR / f"temp_cropped_{index}.mp4")
    output_file = normalize_path(CLIPS_DIR / f"clip_{index}.mp4")
    subtitle_file = normalize_path(CLIPS_DIR / f"temp_{index}.srt")

    if progress_callback:
        progress_callback("download", f"Downloading segment {index} ({int(start)}s-{int(end)}s)")

    # ── Download segment via yt-dlp ──
    # Note: Use pre-merged format to avoid needing ffmpeg during download
    # Format 18 is a pre-merged MP4 that works reliably
    cmd_download = [
        sys.executable, "-m", "yt_dlp",
        "--force-ipv4", "--quiet", "--no-warnings",
        "-f", "18",  # Pre-merged MP4
        "-o", temp_file.replace(".mkv", ".%(ext)s"),
        f"https://youtu.be/{video_id}"
    ]

    # Build environment with ffmpeg in PATH
    ffmpeg_path = get_ffmpeg()
    ffmpeg_dir = os.path.dirname(ffmpeg_path)
    env = {
        "PATH": ffmpeg_dir + os.pathsep + "/usr/local/bin" + os.pathsep + "/usr/bin",
        "HOME": os.environ.get("HOME", ""),
        "USER": os.environ.get("USER", ""),
        "LANG": os.environ.get("LANG", "en_US.UTF-8"),
    }

    print(f"[CLIPPER] Download command: {' '.join(cmd_download)}")
    
    try:
        # Cancel check before download
        if cancel_check and cancel_check():
            return None

        try:
            result_download = subprocess.run(
                cmd_download, check=True, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=120,
                env=env
            )
            print(f"[CLIPPER] Download returncode: {result_download.returncode}")
            if result_download.stderr:
                print(f"[CLIPPER] Download stderr: {result_download.stderr[:300]}")
        except subprocess.CalledProcessError as e:
            print(f"[CLIPPER] Download failed with returncode {e.returncode}")
            print(f"[CLIPPER] Download stderr: {e.stderr[:500] if e.stderr else '(none)'}")
            # Try simpler fallback - let yt-dlp pick best
            cmd_fallback = [
                sys.executable, "-m", "yt_dlp",
                "--force-ipv4", "--quiet", "--no-warnings",
                "-f", "best",
                "-o", temp_file.replace(".mkv", ".%(ext)s"),
                f"https://youtu.be/{video_id}"
            ]
            print(f"[CLIPPER] Fallback command: {' '.join(cmd_fallback)}")
            result_fallback = subprocess.run(
                cmd_fallback, check=True, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=120,
                env=env
            )
            print(f"[CLIPPER] Fallback returncode: {result_fallback.returncode}")

        # Check for downloaded file - yt-dlp replaces %(ext)s with actual extension
        temp_base = temp_file.replace(".mkv", "")
        downloaded = None
        for ext in ['mp4', 'mkv', 'webm', 'm4a', 'aac']:
            potential = f"{temp_base}.{ext}"
            if os.path.exists(potential):
                downloaded = potential
                # Rename to expected temp file (.mkv for compatibility)
                new_temp = temp_file
                if ext != 'mkv':
                    new_temp = temp_file.replace(".mkv", f".{ext}")
                    os.rename(potential, new_temp)
                    downloaded = new_temp
                else:
                    downloaded = potential
                break
        
        if not downloaded:
            print(f"[CLIPPER] Download failed for segment {index} - no file found")
            print(f"[CLIPPER] Dir contents: {os.listdir(os.path.dirname(temp_file))}")
            return None
        
        # Update temp_file to match actual downloaded
        temp_file = downloaded
        print(f"[CLIPPER] Downloaded temp file: {temp_file}")

        # Cancel check before crop
        if cancel_check and cancel_check():
            _cleanup_files(temp_file, cropped_file, subtitle_file)
            return None

        # ── Crop to vertical ──
        if progress_callback:
            progress_callback("crop", f"Cropping clip {index} to 9:16")

        ffmpeg = get_ffmpeg()
        print(f"[CLIPPER] Using ffmpeg: {ffmpeg}")
        is_split = crop_mode in ("split_left", "split_right")
        vf = _build_crop_vf(OUT_WIDTH, OUT_HEIGHT, crop_mode)
        print(f"[CLIPPER] Video filter: {vf}")

        if is_split:
            cmd_crop = [
                ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                "-i", temp_file,
                "-filter_complex", vf,
                "-map", "[out]", "-map", "0:a?",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "26",
                "-c:a", "aac", "-b:a", "128k",
                cropped_file
            ]
        else:
            cmd_crop = [
                ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                "-i", temp_file,
                "-vf", vf,
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "26",
                "-c:a", "aac", "-b:a", "128k",
                cropped_file
            ]

        print(f"[CLIPPER] Crop command: {' '.join(cmd_crop)}")
        result_crop = subprocess.run(
            cmd_crop, check=True, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=180
        )
        print(f"[CLIPPER] Crop stderr: {result_crop.stderr}")
        
        if not os.path.exists(cropped_file):
            print(f"[CLIPPER] Crop failed - output file not created: {cropped_file}")
            _cleanup_files(temp_file, cropped_file, subtitle_file)
            return None
        
        print(f"[CLIPPER] Cropped file exists: {cropped_file}")

        # Remove temp download
        _safe_remove(temp_file)

        # ── Optional subtitles ──
        if subtitle_lang and _has_faster_whisper():
            if progress_callback:
                progress_callback("subtitle", f"Generating subtitles for clip {index}")

            if _generate_subtitle(cropped_file, subtitle_file, subtitle_lang):
                if progress_callback:
                    progress_callback("burn_subtitle", f"Burning subtitles into clip {index}")

                sub_path = os.path.abspath(subtitle_file).replace("\\", "/").replace(":", "\\:")
                cmd_sub = [
                    ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                    "-i", cropped_file,
                    "-vf", f"subtitles='{sub_path}':force_style='FontSize=12,Bold=1,PrimaryColour=&HFFFFFF,OutlineColour=&H000000,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=40'",
                    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "26",
                    "-c:a", "copy",
                    output_file
                ]
                subprocess.run(cmd_sub, check=True, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=180)
                _safe_remove(cropped_file)
                _safe_remove(subtitle_file)
            else:
                # Subtitle failed — use cropped as output
                os.rename(cropped_file, output_file)
        else:
            # No subtitles
            os.rename(cropped_file, output_file)

        if progress_callback:
            progress_callback("done_clip", f"Clip {index} ready")

        print(f"[CLIPPER] Clip {index} saved: {output_file}")
        return output_file

    except subprocess.CalledProcessError as e:
        stderr_output = e.stderr if e.stderr else str(e)
        print(f"[CLIPPER] Clip {index} subprocess failed: {stderr_output}")
        _cleanup_files(temp_file, cropped_file, subtitle_file)
        return None
    except Exception as e:
        import traceback
        print(f"[CLIPPER] Clip {index} error: {e}")
        print(f"[CLIPPER] Traceback: {traceback.format_exc()}")
        _cleanup_files(temp_file, cropped_file, subtitle_file)
        return None


def _has_faster_whisper():
    """Check if faster-whisper is available."""
    try:
        import faster_whisper
        return True
    except ImportError:
        return False


def _generate_subtitle(video_file, subtitle_file, language="en"):
    """Generate SRT subtitle file using Faster-Whisper."""
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel("tiny", device="cpu", compute_type="int8")
        segments, info = model.transcribe(video_file, language=language)

        with open(subtitle_file, "w", encoding="utf-8") as f:
            for i, segment in enumerate(segments, start=1):
                start_ts = _format_srt_timestamp(segment.start)
                end_ts = _format_srt_timestamp(segment.end)
                f.write(f"{i}\n{start_ts} --> {end_ts}\n{segment.text.strip()}\n\n")
        return True
    except Exception as e:
        print(f"[CLIPPER] Subtitle generation failed: {e}")
        return False


def _format_srt_timestamp(seconds):
    """Convert seconds to SRT timestamp format."""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _safe_remove(path):
    """Remove file if it exists, silently."""
    try:
        if os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


def _cleanup_files(*paths):
    """Remove multiple files silently."""
    for p in paths:
        _safe_remove(p)


def run_clipper(url, segments=None, crop_mode="default", subtitle_lang=None,
                max_clips=5, progress_callback=None, cancel_check=None):
    """
    Full clipping pipeline entry point.
    
    Args:
        url: YouTube video URL
        segments: list of segment dicts to clip (if None, auto-scan heatmap)
        crop_mode: "default", "split_left", "split_right"
        subtitle_lang: "en", "hi", or None
        max_clips: max clips to generate
        progress_callback: fn(stage, detail)
        cancel_check: fn() -> bool
    
    Returns:
        dict with clips list and metadata
    """
    video_id = extract_video_id(url)
    if not video_id:
        raise ValueError(f"Invalid YouTube URL: {url}")

    if progress_callback:
        progress_callback("scanning", "Fetching video metadata...")

    # Get video info
    info = get_video_info(video_id)
    if not info:
        raise ValueError(f"Could not fetch video info for {video_id}")

    total_duration = info.get("duration", 3600)

    # Get heatmap if no segments provided
    if not segments:
        if progress_callback:
            progress_callback("heatmap", "Scanning heatmap for viral moments...")
        segments = fetch_heatmap(video_id)
        if not segments:
            raise ValueError("No high-engagement segments found in this video")

    # Clean previous clips
    if CLIPS_DIR.exists():
        for f in CLIPS_DIR.glob("clip_*.mp4"):
            _safe_remove(str(f))

    # Process clips
    clips = []
    for i, segment in enumerate(segments[:max_clips], 1):
        if cancel_check and cancel_check():
            break

        if progress_callback:
            progress_callback("clipping", f"Processing clip {i}/{min(len(segments), max_clips)}")

        output = process_single_clip(
            video_id, segment, i, total_duration,
            crop_mode=crop_mode,
            subtitle_lang=subtitle_lang,
            progress_callback=progress_callback,
            cancel_check=cancel_check,
        )

        if output and os.path.exists(output):
            size_mb = os.path.getsize(output) / (1024 * 1024)
            clips.append({
                "index": i,
                "file": output,
                "url": f"/output/clips/clip_{i}.mp4",
                "segment": segment,
                "size_mb": round(size_mb, 1),
            })

    return {
        "video": info,
        "clips": clips,
        "total_segments": len(segments),
        "clips_generated": len(clips),
    }
