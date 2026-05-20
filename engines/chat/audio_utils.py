"""
Audio duration helpers for chat engine.
Delegates to engines.shared.audio for canonical implementations.
"""

# Re-export from shared — all callers should work unchanged
from engines.shared.ffmpeg import get_ffmpeg, parse_ffmpeg_duration
from engines.shared.audio import get_audio_duration, get_total_duration
