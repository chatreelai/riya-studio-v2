"""
Gemini AI Assistant for Riya Studio
Smart metadata generation for YouTube publishing
Uses gemini-1.5-flash (free tier friendly)
"""

import os
import json
import time
from datetime import datetime, timedelta
import google.generativeai as genai

# Configuration
GEMINI_MODEL = "gemini-1.5-flash"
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
        # Verify API key works
        model = genai.GenerativeModel(GEMINI_MODEL)
        response = model.generate_content("test")
        print("[Gemini] Initialized successfully with gemini-1.5-flash")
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

def build_metadata_prompt(script, channel_niche, top_videos, trending_topics):
    """Build optimized prompt for Gemini."""
    prompt = f"""You are a YouTube content strategist specializing in short-form viral content.

CHANNEL NICHE: {channel_niche}

SCRIPT:
{script}

TOP PERFORMING VIDEOS:
{json.dumps([{"title": v.get("title", ""), "views": v.get("views", 0)} for v in top_videos[:3]], indent=2)}

CURRENT TRENDING TOPICS IN THIS NICHE:
{json.dumps([{"label": t.get("label", ""), "score": t.get("score", 0)} for t in trending_topics[:3]], indent=2)}

Your task: Generate YouTube metadata optimized for THIS specific channel and niche.

STRICT OUTPUT FORMAT (valid JSON only, no markdown, no explanations):
{{
  "title": "Viral-optimized title (max 60 chars)",
  "description": "Detailed description with hooks, timestamps if multi-part, channel info, calls-to-action",
  "hashtags": ["#tag1", "#tag2", "#tag3", "#tag4", "#tag5"],
  "tags": ["keyword1", "keyword2", "keyword3", "keyword4", "keyword5"],
  "category": "Entertainment",
  "thumbnail_text": "Text idea for thumbnail (max 3 words)",
  "audience": "Target audience insight",
  "shorts_optimization": "If this is a Short: key framing/pacing suggestion",
  "hook_score": 85,
  "ctr_prediction": 8.2,
  "retention_suggestion": "Key moments or patterns to maintain viewer engagement"
}}

Requirements:
- Title should be clickable, curiosity-driven, niche-relevant
- Description should include relevant keywords naturally
- Tags should match channel focus and trending topics
- Shorts optimization: mention if video is best as Shorts (under 60s)
- Hook score: 0-100 based on first 3 seconds engagement potential
- CTR prediction: estimated click-through rate percentage
- All output must be valid JSON only"""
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
        
        # Check cache
        cached = get_cached_metadata(cache_key)
        if cached:
            return cached
        
        # Get API key
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            print("[Gemini] API key not available")
            return None
        
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(GEMINI_MODEL)
        
        # Build prompt
        channel_niche = channel_data.get("niche", "shorts") or "shorts"
        prompt = build_metadata_prompt(
            script[:2000],  # Limit script length
            channel_niche,
            recent_videos or [],
            trending_topics or []
        )
        
        # Generate metadata
        print(f"[Gemini] Generating metadata (cache: {cache_key})...")
        response = model.generate_content(
            prompt,
            generation_config={
                "temperature": 0.7,
                "max_output_tokens": 1024,
            }
        )
        
        if not response or not response.text:
            print("[Gemini] Empty response from API")
            return None
        
        # Parse JSON response
        response_text = response.text.strip()
        # Remove markdown code blocks if present
        if response_text.startswith("```"):
            response_text = response_text.split("```")[1]
            if response_text.startswith("json"):
                response_text = response_text[4:]
        
        metadata = json.loads(response_text)
        
        # Validate required fields
        required = ["title", "description", "hashtags", "tags", "category"]
        if not all(k in metadata for k in required):
            print("[Gemini] Response missing required fields")
            return None
        
        # Cache and return
        cache_metadata(cache_key, metadata)
        print(f"[Gemini] Metadata generated successfully")
        return metadata
        
    except json.JSONDecodeError as e:
        print(f"[Gemini] JSON parse error: {e}")
        return None
    except Exception as e:
        print(f"[Gemini] Generation failed: {e}")
        return None

def get_gemini_status():
    """Check if Gemini is available."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    return bool(api_key)
