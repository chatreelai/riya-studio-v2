# ✨ Gemini AI Integration - Deployment & Testing Guide

## Overview

The Gemini AI metadata generation system is now fully integrated into Riya Studio. Users can now click the "✨ AI Fill" button in the YouTube Upload modal to generate smart, niche-aware metadata using Google's Gemini 1.5 Flash model.

## Components Modified

### Backend Changes

1. **`api.py`** (Lines ~1505-1615)
   - Added Gemini initialization with graceful fallback
   - New POST `/api/ai/generate_metadata` endpoint
   - New GET `/api/ai/status` endpoint
   - Proper error handling and rate limit responses

2. **`ai/gemini_assistant.py`** (NEW FILE)
   - Rate limiting (10 requests/minute free tier)
   - Metadata caching (1-hour TTL)
   - Multi-context prompt engineering
   - Free tier protection with graceful degradation

3. **`ai/__init__.py`** (NEW FILE)
   - Python package marker

4. **`config.py`** 
   - Added `GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")`

### Frontend Changes

1. **`web_ui.html`**
   - Updated "✨ AI Fill" button styling and ID
   - New `fillAIMetadata()` async handler (lines ~2196-2270)
   - New `fillMetadataFields()` helper function
   - Added `.btn:disabled` CSS style for loading state
   - Proper error handling and fallback to local generation

## How It Works

```
┌─ User Interaction ─────────────────────────────────────┐
│ 1. User clicks "✨ AI Fill" in YouTube Upload modal    │
│ 2. Button shows loading state                          │
│ 3. JavaScript sends POST /api/ai/generate_metadata    │
└────────────────────────────────────────────────────────┘
                        ↓
┌─ Backend Processing ──────────────────────────────────┐
│ 1. Get channel data from YouTube OAuth session        │
│ 2. Fetch recent videos for context                    │
│ 3. Call Gemini API with multi-context prompt         │
│ 4. Parse JSON response                                │
│ 5. Return metadata with scores                        │
└────────────────────────────────────────────────────────┘
                        ↓
┌─ Frontend Display ────────────────────────────────────┐
│ 1. Parse AI metadata JSON                             │
│ 2. Auto-fill form fields:                            │
│    • Title                                             │
│    • Description                                       │
│    • Tags & Hashtags                                   │
│    • Category                                          │
│ 3. Show success toast with hook_score                │
│ 4. Re-enable button                                    │
│ 5. User can edit fields manually                      │
└────────────────────────────────────────────────────────┘
```

## Prerequisites

✅ **Already Configured:**
- GEMINI_API_KEY in `.env` file
- `google-generativeai` Python library installed
- YouTube OAuth2 credentials in Flask session

**Verify Setup:**
```bash
# Check .env contains GEMINI_API_KEY
grep GEMINI_API_KEY .env

# Verify library installed
pip list | grep generativeai  # Should show: google-generativeai
```

## Testing Procedure

### 1. Basic Functionality Test

```bash
# Start the Flask server
python api.py

# Navigate to http://localhost:5000
# Go to YouTube Upload modal
# Create a new video job or select existing
# Click "✨ AI Fill" button
```

**Expected Results:**
- Button changes to "AI Generating..." 
- Button is disabled during request
- Toast notification appears with "✨ Metadata generated"
- Form fields auto-populate with metadata
- All fields remain editable

### 2. Metadata Quality Test

When testing, verify these fields are populated:

```javascript
// Check in browser console after AI Fill
console.log({
  title: document.getElementById('yt-title').value,
  description: document.getElementById('yt-description').value,
  tags: document.getElementById('yt-tags').value,
  category: document.getElementById('yt-category').value
})
```

### 3. Fallback Test (No Gemini Available)

```bash
# Temporarily remove or disable GEMINI_API_KEY
# Unset GEMINI_API_KEY from .env

# Click "✨ AI Fill" in upload modal
# Should see: "AI unavailable - Using fallback generation"
# Form still fills with local metadata
# App continues normally
```

### 4. Rate Limiting Test

```bash
# Click "✨ AI Fill" 11 times rapidly in 60 seconds
# 11th click should return: "Rate limit exceeded"
# Falls back to local generation
# Shows warning toast
```

### 5. Caching Test

```bash
# Click "✨ AI Fill" with same script
# First request: Shows "✨ Metadata generated" toast
# Second request: Should be instant (cached)
# Check browser DevTools Network tab - should see cache responses
```

### 6. API Status Check

```bash
# In browser console:
fetch('/api/ai/status')
  .then(r => r.json())
  .then(d => console.log(d))

# Expected output:
// { gemini_available: true, model: "gemini-1.5-flash" }
```

## Response Format

### Success Response (200)

```json
{
  "success": true,
  "metadata": {
    "title": "String",
    "description": "String",
    "hashtags": ["#tag1", "#tag2"],
    "tags": ["keyword1", "keyword2"],
    "category": "Entertainment",
    "thumbnail_text": "Hook text",
    "audience": "Target audience",
    "shorts_optimization": "For Shorts videos",
    "hook_score": 85,
    "ctr_prediction": 8.2,
    "retention_suggestion": "Engagement tips"
  },
  "job_id": "job_uuid"
}
```

### Error Response Examples

```json
// 503 - Gemini Unavailable
{
  "error": "gemini_unavailable",
  "message": "AI metadata generation is not available",
  "metadata": null
}

// 400 - Missing Script
{
  "error": "missing_script",
  "message": "script is required"
}

// 401 - No YouTube Connection
{
  "error": "no_channel",
  "message": "YouTube account not connected",
  "metadata": null
}
```

## User Experience Flow

### Optimal Path (All Systems Working)

1. User opens YouTube Upload modal
2. Enters or selects a video job with script
3. Clicks "✨ AI Fill" button
4. Sees loading animation (button text changes)
5. Toast: "✨ Metadata generated - Hook score: 87"
6. Form auto-fills with smart metadata
7. User reviews and edits fields as needed
8. Continues with upload

### Graceful Degradation (Gemini Unavailable)

1. User clicks "✨ AI Fill" button
2. Sees loading animation
3. Toast: "AI unavailable. Using fallback generation"
4. Form fills with locally-generated basic metadata
5. User can still continue with upload
6. No errors, no broken functionality

## Performance Characteristics

| Metric | Value | Notes |
|--------|-------|-------|
| First Request | ~1-2 seconds | Gemini API call |
| Cached Request | ~100ms | Local cache lookup |
| Rate Limit | 10 requests/minute | Free tier limit |
| Cache TTL | 1 hour | Per script hash |
| Max Script Length | 2000 chars | Sent to Gemini |
| Model | gemini-1.5-flash | Fast, low token usage |

## Troubleshooting

### Issue: "AI unavailable" on every click

**Solution:**
```bash
# 1. Verify .env has GEMINI_API_KEY
grep GEMINI_API_KEY .env

# 2. Check server logs for initialization error
python api.py  # Look for "[Gemini] Failed to initialize"

# 3. Verify API key is valid
# Go to https://aistudio.google.com
# Ensure API key is active
```

### Issue: "Rate limit exceeded" too early

**Solution:**
- This is expected behavior (10 requests/minute)
- Cache is working - use same script to get instant results
- Wait 60 seconds for cooldown

### Issue: Form fields not filling after "success" toast

**Solution:**
```javascript
// Check browser console for errors
console.log('Check Network tab for 200 response')
console.log('Check if response.metadata exists')
console.log('Check form element IDs match')
```

### Issue: Button stays disabled / doesn't re-enable

**Solution:**
```javascript
// In console, force re-enable:
document.getElementById('ai-fill-btn').disabled = false
document.getElementById('ai-fill-btn').textContent = '✨ AI Fill'
```

## Monitoring & Logging

### Server-Side Logs

```bash
# Watch for Gemini initialization
[Gemini] Initialized successfully with gemini-1.5-flash
[Gemini] Generating metadata (cache: metadata_12345)
[Gemini] Cache hit for metadata_12345
[Gemini] Rate limit exceeded. Wait 42s before next request.
```

### Client-Side Logs

```javascript
// Open browser DevTools → Console
// Look for messages like:
console.log('AI metadata error:', error)
console.log('Fallback generation...')
```

## Security Notes

✅ **Safe by Design:**
- API key never exposed to frontend (server-side only)
- Script content never logged
- Rate limiting prevents API abuse
- Graceful failure prevents error exposure

⚠️ **Best Practices:**
- Keep `.env` secure (never commit to git)
- Rotate GEMINI_API_KEY periodically
- Monitor token usage in Google AI Studio
- Set up billing alerts for quota warnings

## Next Steps (Optional Enhancements)

- [ ] Add estimated token usage display
- [ ] Show multiple metadata variant options
- [ ] Add A/B testing for hooks vs CTR optimization
- [ ] Integrate with analytics to track performance
- [ ] Add per-channel niche profile learning
- [ ] Cache trending topics by category

## Support & Debugging

### Check Current System Status

```javascript
// In browser console:
async function checkStatus() {
  const res = await fetch('/api/ai/status')
  const data = await res.json()
  console.log('AI Status:', data)
  console.log('Model:', data.model)
  console.log('Available:', data.gemini_available)
}
checkStatus()
```

### Manual Test API Call

```javascript
// Test metadata generation directly
async function testAI() {
  const res = await fetch('/api/ai/generate_metadata', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      script: "Test script for mysterious scary shorts",
      job_id: "test-123"
    })
  })
  const data = await res.json()
  console.log('Response:', data)
}
testAI()
```

## Deployment Checklist

- [ ] Verify `.env` has GEMINI_API_KEY set
- [ ] Run `pip install google-generativeai` (if not already installed)
- [ ] Test basic "✨ AI Fill" functionality
- [ ] Verify fallback works if Gemini disabled
- [ ] Test rate limiting (click 11+ times)
- [ ] Verify form fields auto-populate correctly
- [ ] Check error messages display properly
- [ ] Test with slow network (loading state visible)
- [ ] Verify button re-enables after request
- [ ] Monitor first 24 hours for errors

## Success Criteria

✅ Users can click "✨ AI Fill" and get AI-generated metadata
✅ Metadata is contextually relevant to their channel niche
✅ All form fields populate and remain editable
✅ App gracefully handles Gemini unavailability
✅ Rate limiting prevents API abuse
✅ Toast notifications provide clear feedback
✅ No JavaScript console errors
✅ Fallback metadata generation works
✅ Performance is acceptable (<2 seconds for first request)

---

**For questions or issues, check the browser console (F12) and server logs (terminal where Flask is running).**
