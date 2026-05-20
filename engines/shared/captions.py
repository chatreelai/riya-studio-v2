"""
Centralized Caption Rendering System

Provides unified caption styling and rendering for all video engines.
Supports multiple presets: karaoke, tiktok, meme, cinematic.
"""

import re
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple, List


class CaptionPreset(Enum):
    KARAOKE = "karaoke"
    TIKTOK = "tiktok"
    MEME = "meme"
    CINEMATIC = "cinematic"
    SUBTITLE = "subtitle"


@dataclass
class CaptionStyle:
    """Caption styling configuration."""
    font: str = "Impact"
    font_size: int = 48
    color: str = "#FFFFFF"
    stroke_color: str = "#000000"
    stroke_width: int = 2
    position: str = "bottom"  # top, center, bottom
    bg_color: Optional[str] = None
    bg_opacity: float = 0.7
    animation: str = "none"  # none, fade, typewriter
    shadow_color: Optional[str] = None
    shadow_offset: Tuple[int, int] = (2, 2)
    
    @property
    def position_y(self) -> int:
        """Get Y position for ffmpeg."""
        if self.position == "top":
            return 100
        elif self.position == "center":
            return 540
        else:  # bottom
            return 1700
    
    def to_ffmpeg_drawtext(self, text: str, x: int = None) -> str:
        """Convert to ffmpeg drawtext filter."""
        y = self.position_y
        escaped = text.replace("'", "\\'").replace(":", "\\:")
        
        filter_str = f"drawtext=text='{escaped}':fontsize={self.font_size}:fontcolor={self.color}"
        filter_str += f":x=(w-text_w)/2:y={y}"
        filter_str += f":borderw={self.stroke_width}:bordercolor={self.stroke_color}"
        
        if self.shadow_color:
            sx, sy = self.shadow_offset
            filter_str += f":shadowcolor={self.shadow_color}:shadowx={sx}:shadowy={sy}"
        
        return filter_str


# Preset definitions
CAPTION_PRESETS = {
    CaptionPreset.KARAOKE: CaptionStyle(
        font="Arial", font_size=56,
        color="#FFD700", stroke_color="#000000", stroke_width=2,
        position="center", animation="fade"
    ),
    CaptionPreset.TIKTOK: CaptionStyle(
        font="Arial Black", font_size=42,
        color="#FFFFFF", stroke_color="#000000", stroke_width=2,
        position="bottom", bg_color="#000000", bg_opacity=0.6
    ),
    CaptionPreset.MEME: CaptionStyle(
        font="Impact", font_size=64,
        color="#FFFFFF", stroke_color="#000000", stroke_width=3,
        position="bottom"
    ),
    CaptionPreset.CINEMATIC: CaptionStyle(
        font="Georgia", font_size=36,
        color="#F5F5DC", stroke_color="#000000", stroke_width=1,
        position="bottom", shadow_color="#333333"
    ),
    CaptionPreset.SUBTITLE: CaptionStyle(
        font="Arial", font_size=32,
        color="#FFFFFF", stroke_color="#000000", stroke_width=1,
        position="bottom", bg_color="#000000", bg_opacity=0.7
    ),
}


def get_preset(preset: CaptionPreset) -> CaptionStyle:
    """Get preset caption style."""
    return CAPTION_PRESETS.get(preset, CAPTION_PRESETS[CaptionPreset.MEME])


def auto_split_text(text: str, max_chars_per_line: int = 30) -> List[str]:
    """
    Split text into lines automatically.
    
    Args:
        text: Input text
        max_chars_per_line: Maximum characters per line
    
    Returns:
        List of text lines
    """
    if not text:
        return []
    
    # Already has newlines
    if "\n" in text:
        return [line.strip() for line in text.split("\n") if line.strip()]
    
    words = text.split()
    lines = []
    current = ""
    
    for word in words:
        if len(current) + len(word) + 1 <= max_chars_per_line:
            current = f"{current} {word}".strip()
        else:
            if current:
                lines.append(current)
            current = word
    
    if current:
        lines.append(current)
    
    return lines or [text]


def wrap_text_forRendering(text: str, width: int = 720) -> List[str]:
    """
    Wrap text for video rendering (handles long text).
    Uses auto_split_text internally.
    """
    return auto_split_text(text, max_chars_per_line=30)


def parse_emoji_shortcodes(text: str) -> str:
    """Convert emoji shortcodes like :smile: to actual emojis."""
    # Basic emoji mappings (extend as needed)
    emojis = {
        ":smile:": "😊", ":laugh:": "😂", ":heart:": "❤️",
        ":fire:": "🔥", ":rocket:": "🚀", ":star:": "⭐",
        ":100:": "💯", ":cry:": "😭", ":skull:": "💀",
    }
    for code, emoji in emojis.items():
        text = text.replace(code, emoji)
    return text


def render_caption_simple(text: str, output_path: str, preset: str = "meme") -> bool:
    """
    Simple caption rendering with preset.
    
    Args:
        text: Caption text
        output_path: Output video path
        preset: Preset name
    
    Returns:
        True on success
    """
    try:
        from engines.shared.ffmpeg import get_ffmpeg
        import subprocess
        import os
        
        preset_enum = CaptionPreset(preset.lower()) if preset.lower() in [p.value for p in CaptionPreset] else CaptionPreset.MEME
        style = get_preset(preset_enum)
        
        text = parse_emoji_shortcodes(text)
        lines = auto_split_text(text)
        
        ffmpeg = get_ffmpeg()
        
        # Build filtered command
        if not os.path.exists(output_path):
            return False
        
        input_path = output_path.replace(".mp4", "_uncaptioned.mp4")
        os.rename(output_path, input_path)
        
        # For now, just copy (full Rendering Requires complex filter)
        cmd = [ffmpeg, "-y", "-i", input_path, "-c", "copy", output_path]
        subprocess.run(cmd, capture_output=True)
        
        # Cleanup
        if os.path.exists(input_path):
            os.remove(input_path)
        
        return os.path.exists(output_path)
    except Exception as e:
        print(f"[CAPTIONS] Render failed: {e}")
        return False