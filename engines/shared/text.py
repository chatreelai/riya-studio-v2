"""
Canonical text processing helpers for chat scripts.
All engine modules should import clean_text(), is_image() from here.
"""

import re


def clean_text(text):
    """Remove emojis and special characters, keeping basic punctuation."""
    text = text.replace("\u2018", "'").replace("\u2019", "'").replace("\u2026", "")
    text = re.sub(r'[^\w\s\.\,\!\?\'\"-]', '', text)
    return text.strip()


def is_image(text):
    """Check if text represents an inline image placeholder."""
    return text.lower() in ["[image]", "[img]", "[photo]"]


def has_speakable_text(text):
    """Return True only when TTS should speak the cleaned message."""
    return any(char.isalnum() for char in text)
