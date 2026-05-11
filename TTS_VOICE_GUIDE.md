# 🎤 Amazon Polly Neural Voices - Setup Guide

## The Problem You Had ❌
- All characters using same female voice (Joanna)
- Sounded very AI-like
- No distinction between male/female characters

## The Solution ✅
Now using **Amazon Polly NEURAL Engine** with character-specific voices!

---

## 🌟 Available Neural Voices (MOST HUMAN-LIKE)

### Female Voices 👩
- **Joanna** - American, professional, warm ⭐
- **Salli** - American, friendly, energetic
- **Amy** - British, calm, natural
- **Kimberly** - American, dynamic, confident  
- **Ivy** - American, young, upbeat

### Male Voices 👨
- **Matthew** - American, professional, deep ⭐ (RECOMMENDED)
- **Justin** - American, young, casual
- **Mark** - American, warm, conversational
- **Daniel** - British, sophisticated
- **Liam** - Irish, charming

---

## 🔧 How to Configure Your Characters

Edit `config.py` and add your character voices in `TTS_CHARACTER_VOICES`:

```python
TTS_CHARACTER_VOICES = {
    "Me": "Matthew",          # You (male)
    "Friend": "Joanna",       # Friend (female)
    "Emma": "Salli",          # Emma (female, friendly)
    "John": "Mark",           # John (male, warm)
    "Sarah": "Amy",           # Sarah (female, British)
}

# Default voice if character not in above mapping
TTS_DEFAULT_VOICE = "Joanna"  # or any voice you prefer
```

### Example: Horror Game Script
```python
TTS_CHARACTER_VOICES = {
    "Narrator": "Daniel",     # Dark, mysterious (British)
    "Ghost": "Salli",         # Eerie female
    "Hero": "Matthew",        # Strong male voice
}
```

---

## 📝 Your Script Format (Must Have)

Make sure your script has character names that match your config:

```
ME: Me
OTHER: Friend

Me: Hey, how are you?
Friend: I'm doing great!
Me: That's awesome!
Friend: Thanks for asking!
```

Or with custom names:
```
ME: John
OTHER: Emma

John: Hi Emma!
Emma: Hello John, how are you?
```

---

## ✨ Result: What Changes

### Before ❌
```
All lines: Joanna's female voice (robotic)
"Hey!" → Joanna (female)
"Yeah!" → Joanna (female)
```

### After ✅
```
Character-specific neural voices (natural sound)
"Hey!" → Matthew (male voice - deeper, professional)
"Yeah!" → Joanna (female voice - warm, natural)
```

---

## 🚀 Testing Your Setup

1. **Update** `config.py` with your character names and voice choices
2. **Run** your chat generation:
   ```bash
   python engines/chat/main.py
   ```
3. **Check** the console output - it will show:
   ```
   ✓ [John] "Hi Emma..."  (AWS Polly (Matthew))  ← Shows voice used
   ✓ [Emma] "Hello John..." (AWS Polly (Joanna))  ← Shows voice used
   ```

---

## 💡 Pro Tips

1. **Test Different Voices**: Try 2-3 combinations before settling on one
2. **Volume Matters**: Neural voices sound better at normal speed - don't use extreme speeds
3. **Caching**: The same text from same character will use cached audio (same voice)
4. **Backup**: Keep old audio files before trying new voices
5. **Regional**: All these voices work in `ap-south-1` (default region)

---

## ❓ FAQs

**Q: Which male voice sounds most natural?**  
A: **Matthew** - professional, deep, very natural (like a news anchor)

**Q: Which female voice sounds friendliest?**  
A: **Salli** or **Joanna** - both very warm

**Q: Do I need to change anything else?**  
A: No! The code now automatically detects your `TTS_CHARACTER_VOICES` mapping and applies the right voice to each character.

**Q: What if a character isn't in my mapping?**  
A: It uses `TTS_DEFAULT_VOICE` (Joanna by default)

**Q: Can I test a voice without regenerating the whole video?**  
A: Clear the `output/tts_cache/` folder and re-run to regenerate with new voices

---

## 🎯 Next Steps

1. Identify your character names from your scripts
2. Decide which voice matches each character
3. Update `config.py` (look for `TTS_CHARACTER_VOICES`)
4. Run your generation
5. Enjoy dramatically better voice quality! 🎉
