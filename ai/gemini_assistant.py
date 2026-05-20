"""Gemini AI Assistant for Riya Studio
Smart metadata generation for YouTube publishing
Uses gemini-2.0-flash (free tier friendly)"""
GEMINI_MODEL = "gemini-2.0-flash"
import os
import json
import time
from datetime import datetime, timedelta
from dotenv import load_dotenv
import google.generativeai as genai
import requests

load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip() or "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"
GROQ_MODEL = "llama-3.1-8b-instant"

# Configuration
CACHE_TTL = 3600  # 1 hour cache
MAX_REQUESTS_PER_MINUTE = 10
REQUEST_COOLDOWN = 6  # seconds between requests

# Rate limiting
_request_timestamps = []
_metadata_cache = {}

def init_gemini():
    """Initialize Gemini client. Fails gracefully if key missing."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("[Gemini] API key not found in .env. AI metadata will be unavailable.")
        return False
    try:
        genai.configure(api_key=api_key)
        # Validate model is accessible (no test request)
        model = genai.GenerativeModel(GEMINI_MODEL)
        print(f"[Gemini] Initialized successfully with {GEMINI_MODEL}")
        return True
    except Exception as e:
        print(f"[Gemini] Initialization failed: {e}")
        return False

def check_rate_limit():
    """Enforce free tier rate limiting."""
    global _request_timestamps
    now = time.time()
    # Remove timestamps older than 1 minute
    _request_timestamps = [ts for ts in _request_timestamps if now - ts < 60]
    
    if len(_request_timestamps) >= MAX_REQUESTS_PER_MINUTE:
        wait_time = 60 - (now - _request_timestamps[0])
        raise Exception(f"Rate limit exceeded. Wait {wait_time:.0f}s before next request.")
    
    _request_timestamps.append(now)

def get_cached_metadata(cache_key):
    """Retrieve cached metadata if fresh."""
    if cache_key in _metadata_cache:
        cached = _metadata_cache[cache_key]
        if datetime.now() - cached["timestamp"] < timedelta(seconds=CACHE_TTL):
            print(f"[Gemini] Cache hit for {cache_key}")
            return cached["data"]
        else:
            del _metadata_cache[cache_key]
    return None

def cache_metadata(cache_key, data):
    """Store metadata in cache."""
    _metadata_cache[cache_key] = {
        "data": data,
        "timestamp": datetime.now()
    }

def parse_metadata_response(response_text):
    response_text = response_text.strip()
    if response_text.startswith("```"):
        response_text = response_text.split("```")[1]
        if response_text.startswith("json"):
            response_text = response_text[4:]
    metadata = json.loads(response_text)
    required = ["title", "description", "hashtags", "tags", "thumbnail_text", "hook_strategy", "viral_score"]
    if not all(k in metadata for k in required):
        print("[Gemini] Response missing required fields")
        return None
    return metadata

def detect_content_strategy(model, script):
    prompt = f"""Classify this YouTube Shorts script. JSON only.
Niches: fake_chat_story, scary, history, gaming, motivation, reddit_story, relationship, sigma, meme, facts, ai_tech, finance, anime, documentary, podcast, drama, mystery, crime, emotional, roast
Return: {{"niche":"","tone":"","emotion":"","audience":"","platform_style":""}}
SCRIPT: {script[:900]}"""
    response = model.generate_content(prompt, generation_config={"temperature": 0.2, "max_output_tokens": 160})
    text = getattr(response, "text", "") if response else ""
    cleaned = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        detected = json.loads(cleaned)
    except Exception:
        detected = {
            "niche": "fake_chat_story",
            "tone": "dramatic",
            "emotion": "suspense",
            "audience": "gen_z",
            "platform_style": "tiktok"
        }
    if detected.get("niche") not in NICHE_RULES:
        detected["niche"] = "fake_chat_story"
    return detected

NICHE_RULES = {
    "scary": {"best_upload_time_est": "11 PM EST", "best_upload_day": "Friday", "thumbnail_style": "dark_red_horror", "pacing_style": "slow dread then fast payoff", "hook_type": "fear curiosity"},
    "fake_chat_story": {"best_upload_time_est": "6 PM EST", "best_upload_day": "Saturday", "thumbnail_style": "iphone_chat_drama", "pacing_style": "fast chat reveals", "hook_type": "relationship cliffhanger"},
    "gaming": {"best_upload_time_est": "4 PM EST", "best_upload_day": "Sunday", "thumbnail_style": "bright_action_frame", "pacing_style": "instant action and quick cuts", "hook_type": "skill or fail moment"},
    "motivation": {"best_upload_time_est": "7 AM EST", "best_upload_day": "Monday", "thumbnail_style": "bold_clean_quote", "pacing_style": "punchy build-up", "hook_type": "identity challenge"},
    "history": {"best_upload_time_est": "8 PM EST", "best_upload_day": "Sunday", "thumbnail_style": "historic_mystery", "pacing_style": "fact reveal every 3 seconds", "hook_type": "hidden truth"},
    "reddit_story": {"best_upload_time_est": "9 PM EST", "best_upload_day": "Saturday", "thumbnail_style": "reddit_confession", "pacing_style": "confession to twist", "hook_type": "AITA-style conflict"},
    "relationship": {"best_upload_time_est": "7 PM EST", "best_upload_day": "Friday", "thumbnail_style": "text_message_drama", "pacing_style": "rapid emotional turns", "hook_type": "betrayal reveal"},
    "sigma": {"best_upload_time_est": "8 PM EST", "best_upload_day": "Thursday", "thumbnail_style": "dark_bold_status", "pacing_style": "hard cuts and quote beats", "hook_type": "power shift"},
    "meme": {"best_upload_time_est": "5 PM EST", "best_upload_day": "Saturday", "thumbnail_style": "bright_reaction_meme", "pacing_style": "setup then instant punchline", "hook_type": "relatable absurdity"},
    "facts": {"best_upload_time_est": "6 PM EST", "best_upload_day": "Wednesday", "thumbnail_style": "bold_fact_card", "pacing_style": "new fact every 2 seconds", "hook_type": "wait what fact"},
    "ai_tech": {"best_upload_time_est": "10 AM EST", "best_upload_day": "Tuesday", "thumbnail_style": "clean_tech_shock", "pacing_style": "demo-first pacing", "hook_type": "future shock"},
    "finance": {"best_upload_time_est": "8 AM EST", "best_upload_day": "Tuesday", "thumbnail_style": "money_warning", "pacing_style": "problem then simple payoff", "hook_type": "money mistake"},
    "anime": {"best_upload_time_est": "8 PM EST", "best_upload_day": "Saturday", "thumbnail_style": "anime_reaction", "pacing_style": "high-energy fan edit", "hook_type": "character debate"},
    "documentary": {"best_upload_time_est": "9 PM EST", "best_upload_day": "Sunday", "thumbnail_style": "cinematic_mystery", "pacing_style": "mini-doc reveals", "hook_type": "untold story"},
    "podcast": {"best_upload_time_est": "12 PM EST", "best_upload_day": "Wednesday", "thumbnail_style": "captioned_guest_moment", "pacing_style": "clip starts at strongest quote", "hook_type": "hot take"},
    "drama": {"best_upload_time_est": "8 PM EST", "best_upload_day": "Friday", "thumbnail_style": "bold_drama_text", "pacing_style": "escalate every line", "hook_type": "messy reveal"},
    "mystery": {"best_upload_time_est": "10 PM EST", "best_upload_day": "Friday", "thumbnail_style": "dark_mystery_clue", "pacing_style": "clue then twist", "hook_type": "unanswered question"},
    "crime": {"best_upload_time_est": "10 PM EST", "best_upload_day": "Sunday", "thumbnail_style": "true_crime_red_flag", "pacing_style": "timeline with reveals", "hook_type": "case clue"},
    "emotional": {"best_upload_time_est": "7 PM EST", "best_upload_day": "Sunday", "thumbnail_style": "soft_emotional_closeup", "pacing_style": "quiet hook then payoff", "hook_type": "heartbreak"},
    "roast": {"best_upload_time_est": "6 PM EST", "best_upload_day": "Saturday", "thumbnail_style": "bold_reaction_roast", "pacing_style": "rapid jokes", "hook_type": "savage punchline"},
}

def apply_strategy_rules(metadata, detected):
    niche = detected.get("niche", "fake_chat_story")
    rules = NICHE_RULES.get(niche, NICHE_RULES["fake_chat_story"])
    metadata.update({
        "detected_niche": niche,
        "tone": detected.get("tone", ""),
        "emotion": detected.get("emotion", ""),
        "target_audience": detected.get("audience", "gen_z"),
        "thumbnail_style": rules["thumbnail_style"],
        "best_upload_time_est": rules["best_upload_time_est"],
        "best_upload_day": rules["best_upload_day"],
        "pacing_suggestions": rules["pacing_style"],
        "hook_type": rules["hook_type"],
    })
    metadata["viral_score"] = int(metadata.get("viral_score") or metadata.get("hook_score") or 80)
    return metadata

def is_quota_error(exc):
    msg = str(exc).lower()
    return "quota" in msg or "resourceexhausted" in msg or "429" in msg or "rate limit" in msg

def generate_metadata_with_groq(prompt):
    if not GROQ_API_KEY:
        print("[Groq] API key not available")
        return None
    print(f"[Groq] Generating metadata with {GROQ_MODEL}...")
    response = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": GROQ_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.7,
            "max_tokens": 1024,
            "response_format": {"type": "json_object"},
        },
        timeout=45,
    )
    response.raise_for_status()
    data = response.json()
    response_text = data["choices"][0]["message"]["content"]
    return parse_metadata_response(response_text)

def build_metadata_prompt(script, detected):
    """Build optimized prompt for Gemini."""
    prompt = f"""Create US YouTube Shorts metadata. JSON only.
Detected: niche={detected.get("niche")}, tone={detected.get("tone")}, emotion={detected.get("emotion")}, audience={detected.get("audience")}, style={detected.get("platform_style")}
Rules: title under 60 chars, Gen-Z pacing, mobile-first, SEO tags, trending hashtags, swipe-stopping hook, no spam clickbait.
Return: {{"title":"","description":"","hashtags":[],"tags":[],"thumbnail_text":"","hook_strategy":"","viral_score":0}}
SCRIPT: {script[:1400]}"""
    return prompt

def generate_video_metadata(script, channel_data, trending_topics, recent_videos):
    """
    Generate metadata for a YouTube video using Gemini.
    
    Args:
        script (str): Video script/description
        channel_data (dict): Channel info {niche, name, ...}
        trending_topics (list): Current trending topics from channel profile
        recent_videos (list): Recent top-performing videos
    
    Returns:
        dict: Metadata or None if generation fails
    """
    try:
        # Rate limiting
        check_rate_limit()
        
        # Build cache key
        script_hash = hash(script) % 1000000
        cache_key = f"metadata_{script_hash}"
        niche_cache_key = f"niche_{script_hash}"
        
        # Check cache
        cached = get_cached_metadata(cache_key)
        if cached:
            return cached
        
        # Get API key
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            print("[Gemini] API key not available")
            return None
        print(f"[Gemini] API key detected: {bool(api_key)}")
        
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(GEMINI_MODEL)
        
        # Detect niche, then build lightweight metadata prompt
        detected = get_cached_metadata(niche_cache_key)
        if not detected:
            try:
                detected = detect_content_strategy(model, script)
                cache_metadata(niche_cache_key, detected)
            except Exception as e:
                print(f"[Gemini] Niche detection failed: {repr(e)}")
                detected = {"niche": "fake_chat_story", "tone": "dramatic", "emotion": "suspense", "audience": "gen_z", "platform_style": "tiktok"}
                cache_metadata(niche_cache_key, detected)
        prompt = build_metadata_prompt(script, detected)
        
        # Generate metadata
        print(f"[Gemini] Generating metadata (cache: {cache_key})...")
        try:
            response = model.generate_content(
                prompt,
                generation_config={
                    "temperature": 0.7,
                    "max_output_tokens": 1024,
                }
            )
        except Exception as e:
            if is_quota_error(e):
                print(f"[Gemini] Quota hit, falling back to Groq: {repr(e)}")
                metadata = generate_metadata_with_groq(prompt)
                if metadata:
                    metadata = apply_strategy_rules(metadata, detected)
                    cache_metadata(cache_key, metadata)
                    print("[Groq] Metadata generated successfully")
                return metadata
            raise
        
        response_text = getattr(response, "text", None) if response else None
        if not response_text:
            print("[Gemini] Empty response from API")
            return None
        
        # Parse JSON response
        metadata = parse_metadata_response(response_text)
        if not metadata:
            return None
        metadata = apply_strategy_rules(metadata, detected)
        
        # Cache and return
        cache_metadata(cache_key, metadata)
        print(f"[Gemini] Metadata generated successfully")
        return metadata
        
    except json.JSONDecodeError as e:
        print(f"[Gemini] JSON parse error: {repr(e)}")
        return None
    except Exception as e:
        print(f"[Gemini] Generation failed: {repr(e)}")
        return None

def get_gemini_status():
    """Check if Gemini is available."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    return bool(api_key)
    return bool(api_key)



