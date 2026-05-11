# Graph Report - .  (2026-05-10)

## Corpus Check
- Corpus is ~20,281 words - fits in a single context window. You may not need a graph.

## Summary
- 111 nodes · 156 edges · 12 communities detected
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 17 edges (avg confidence: 0.8)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- [[_COMMUNITY_Community 0|Community 0]]
- [[_COMMUNITY_Community 1|Community 1]]
- [[_COMMUNITY_Community 2|Community 2]]
- [[_COMMUNITY_Community 3|Community 3]]
- [[_COMMUNITY_Community 4|Community 4]]
- [[_COMMUNITY_Community 5|Community 5]]
- [[_COMMUNITY_Community 6|Community 6]]
- [[_COMMUNITY_Community 7|Community 7]]
- [[_COMMUNITY_Community 8|Community 8]]
- [[_COMMUNITY_Community 9|Community 9]]
- [[_COMMUNITY_Community 10|Community 10]]
- [[_COMMUNITY_Community 11|Community 11]]

## God Nodes (most connected - your core abstractions)
1. `run()` - 11 edges
2. `run_chat()` - 10 edges
3. `generate_tts()` - 10 edges
4. `merge_audio()` - 8 edges
5. `create_final_video()` - 8 edges
6. `generate_chat_images()` - 7 edges
7. `create_final_video_fast()` - 7 edges
8. `get_audio_duration()` - 6 edges
9. `generate_gameplay_clip()` - 6 edges
10. `generate_silence()` - 5 edges

## Surprising Connections (you probably didn't know these)
- `generate_chat()` --calls--> `run()`  [INFERRED]
  api.py → engines\chat\audio_merge.py
- `get_audio_duration()` --calls--> `run()`  [INFERRED]
  old_codes\modules\audio_utils.py → engines\chat\audio_merge.py
- `generate_gameplay_clip()` --calls--> `run()`  [INFERRED]
  old_codes\modules\gameplay_gen.py → engines\chat\audio_merge.py
- `generate_silence()` --calls--> `run()`  [INFERRED]
  engines\chat\tts.py → engines\chat\audio_merge.py
- `get_audio_duration()` --calls--> `run()`  [INFERRED]
  engines\chat\video_gen.py → engines\chat\audio_merge.py

## Communities

### Community 0 - "Community 0"
Cohesion: 0.0
Nodes (17): check_tts_availability(), generate_chat(), generate_chat_fast(), health(), index(), list_projects(), normalize_path(), Fast preview generation (lower quality) (+9 more)

### Community 1 - "Community 1"
Cohesion: 0.0
Nodes (20): clean_text(), generate_silence(), generate_tts(), generate_with_google_api(), generate_with_gtts(), generate_with_polly(), generate_with_pyttsx3(), get_ffmpeg() (+12 more)

### Community 2 - "Community 2"
Cohesion: 0.0
Nodes (9): cleanup_output(), normalize_path(), Clean temporary output files (keep final.mp4), generate_gameplay_clip(), normalize_path(), Generate gameplay background clip, load_script(), run_chat() (+1 more)

### Community 3 - "Community 3"
Cohesion: 0.0
Nodes (9): create_final_video(), create_final_video_fast(), get_audio_duration(), get_ffmpeg(), normalize_path(), Fast video generation using direct FFmpeg pipeline, Wrapper function - uses fast version, Get duration of audio file using ffprobe (+1 more)

### Community 4 - "Community 4"
Cohesion: 0.0
Nodes (6): generate_chat_images(), get_font(), normalize_path(), parse(), Get font with fallback for cross-platform compatibility, wrap()

### Community 5 - "Community 5"
Cohesion: 0.0
Nodes (7): is_image(), merge_audio(), normalize_path(), Run ffmpeg command silently, Merge audio files with sound effects, run(), should_thud()

### Community 6 - "Community 6"
Cohesion: 0.0
Nodes (5): Telegram Video Sender Automatically sends generated videos to Telegram, Send images to Telegram, Send video to Telegram as document (faster & more reliable), send_images(), send_video()

### Community 7 - "Community 7"
Cohesion: 0.0
Nodes (5): create_final_video(), get_audio_duration(), normalize_path(), Get duration of audio file using ffprobe, Create final video from frames and audio

### Community 8 - "Community 8"
Cohesion: 0.0
Nodes (3): get_audio_duration(), get_audio_durations(), get_total_duration()

### Community 9 - "Community 9"
Cohesion: 0.0
Nodes (1): RIYA Studio - Configuration (Oracle Compatible) Clean, production-ready setting

### Community 10 - "Community 10"
Cohesion: 0.0
Nodes (0): 

### Community 11 - "Community 11"
Cohesion: 0.0
Nodes (0): 

## Knowledge Gaps
- **32 isolated node(s):** `Serve the main web UI`, `Health check endpoint`, `Check which TTS engines are available`, `Generate chat video from script`, `Fast preview generation (lower quality)` (+27 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **Thin community `Community 10`** (1 nodes): `__init__.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 11`** (1 nodes): `__init__.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.