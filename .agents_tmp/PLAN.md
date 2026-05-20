# 1. OBJECTIVE

Transform the riya-studio-v2 project into a scalable AI-native modular video generation platform with fully self-contained engine-based architecture where each video type (chat, clipper, history, scary, etc.) has its own isolated pipeline, assets, prompts, rendering logic, and AI generation system.

**Key Goals:**
- Modularize api.py into proper backend structure (routes, services, queue, workers)
- Create self-contained engines for each video type
- Build centralized shared systems (captions, image_api, ffmpeg, queue, etc.)
- NO cross-engine imports - all shared logic goes through `engines/shared/`

---

# 2. CONTEXT SUMMARY

## Current State Analysis

### Existing Engines
| Engine | Files | Purpose | Status |
|--------|-------|---------|--------|
| `chat/` | 11 modules | WhatsApp/iMessage chat videos | ✅ Working |
| `clipper/` | clipper.py + helper | YouTube heatmap clipper | ✅ Working |
| `shared/` | ffmpeg, audio, text | Shared utilities | ⚠️ Needs expansion |

### Current Architecture Problems (to fix)
1. **Monolithic api.py** (~2500+ lines) - mixes backend + engine logic
2. **No backend modularization** - routes, services, queue all in one file
3. **Incomplete shared systems** - only ffmpeg, text, audio exist
4. **No centralized captions** - duplicated across chat engines
5. **No centralized image_api** - image gen logic in chat only
6. **No engine isolation** - chat imports many internal files directly

### Protected Assets (DO NOT CHANGE)
- ✅ All config.py settings
- ✅ All working engine pipelines (chat, clipper)
- ✅ Frontend web_ui.html
- ✅ All static assets and styles

---

# 3. APPROACH OVERVIEW

## Migration Strategy: PHASE-BY-PHASE with Verification

| Phase | Focus | Risk | Expected Duration |
|-------|-------|-----|------------------|
| 1 | Backend Modularization | MEDIUM | 2-3 hours |
| 2 | Shared Systems Expansion | LOW | 2-3 hours |
| 3 | Clipper Engine Polish | LOW | 1-2 hours |
| 4 | New Engines Skeleton | LOW | 1 hour |
| 5 | Documentation | LOW | 30 min |

## Target Directory Structure

```
riya-studio-v2/
├── backend/
│   ├── __init__.py
│   ├── app.py              # Flask app factory (from api.py)
│   ├── config.py          # Backend config
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── api_v1.py    # /api/* endpoints
│   │   └── web.py       # web UI routes
│   ├── services/
│   │   ├── __init__.py
│   │   ├── queue_manager.py
│   │   ├── job_scheduler.py
│   │   └── worker.py
│   └── database/
│       └── jobs.py       # Job persistence
│
├── engines/
│   ├── __init__.py       # Engine registry
│   ├── shared/         # CENTRALIZED (expanded)
│   │   ├── ffmpeg.py                   (exists)
│   │   ├── audio.py                   (exists)
│   │   ├── text.py                    (exists)
│   │   ├── captions.py    NEW         # Centralized captions
│   │   ├── subtitles.py  NEW          # Subtitle rendering
│   │   ├── image_api.py NEW         # AI image generation
│   │   ├── prompts.py   NEW          # Prompt management
│   │   ├── queue.py    NEW          # Queue utilities
│   │   ├── storage.py   NEW          # Storage abstraction
│   │   └── utils.py    NEW          # Common utilities
│   │
│   ├── chat/           (preserved, refactored internally)
│   │   ├── main.py                  (exists)
│   │   ├── tts.py
│   │   ├── video_gen.py
│   │   └── ...
│   │
│   ├── clipper/         (polished)
│   │   ├── main.py                  (renamed from clipper.py)
│   │   ├── heatmap.py
│   │   ├── downloader.py
│   │   ├── ffmpeg_clipper.py
│   │   └── ...
│   │
│   ├── history/        NEW          # Documentary/historical
│   │   └── ...
│   │
│   ├── scary/         NEW          # Horror content
│   │   └── ...
│   │
│   └── motivational/  NEW
│       └── ...
│
├── frontend/          # Reserved for future (keep web_ui.html for now)
├── docs/
│   └── architecture.md
└── models/           # Future AI models storage
```

---

# 4. IMPLEMENTATION STEPS

## PHASE 1: Backend Modularization

### Step 1.1: Create backend directory structure
- **Goal:** Establish proper backend organization
- **Method:**
  ```
  mkdir -p backend/routes backend/services backend/database
  touch backend/__init__.py backend/routes/__init__.py backend/services/__init__.py backend/database/__init__.py
  ```
- **Risk:** LOW

### Step 1.2: Split api.py into modules
- **Goal:** Extract backend concerns from api.py
- **Method:** Move to new structure
  | Content | Destination |
  |---------|-------------|
  | Flask app init | backend/app.py (factory) |
  | Job queue logic | backend/services/queue_manager.py |
  | Job routes | backend/routes/api_v1.py |
  | Web UI route | backend/routes/web.py |
- **Reference:** api.py (lines 1-477)
- **Risk:** MEDIUM - need to preserve ALL current routes

### Step 1.3: Create backend config
- **Goal:** Centralize backend configuration
- **Method:** Create backend/config.py with:
  - Flask app settings
  - Session config
  - CORS settings
  - Port/host settings
- **Reference:** api.py (lines 44-61)
- **Risk:** LOW

### Step 1.4: Test backend initialization
- **Goal:** Ensure backend starts correctly
- **Method:** Run Flask app and verify endpoints respond
- **Validation:**
  ```
  curl http://localhost:5000/api/status -> {"status": "ok"}
  curl http://localhost:5000/api/jobs -> {"jobs": ...}
  ```
- **Risk:** MEDIUM - potential route conflicts

---

## PHASE 2: Shared Systems Expansion

### Step 2.1: Create centralized captions system
- **Goal:** One caption system for all engines
- **Method:** Create engines/shared/captions.py with:
  - CaptionStyle dataclass (font, color, position, animation, etc.)
  - Presets: karaoke, tiktok, meme, cinematic
  - render_caption() function
  - auto_split_text() for line breaking
  - Emoji support
- **Risk:** LOW

### Step 2.2: Create centralized image_api system
- **Goal:** Unified AI image generation
- **Method:** Create engines/shared/image_api.py with:
  - Provider abstraction (Google Imagen, DALL-E, Stability, etc.)
  - ImageGenerator class with generate(), batch_generate()
  - Caching layer (check hash first)
  - Retry with exponential backoff
  - Aspect ratio presets (9:16, 16:9, 1:1, 4:3)
  - Prompt enhancement
- **Risk:** LOW

### Step 2.3: Create prompts management
- **Goal:** Centralized prompt handling
- **Method:** Create engines/shared/prompts.py with:
  - PromptTemplate class
  - Template loading from files
  - Variable substitution
  - Scene-based prompting for video
- **Risk:** LOW

### Step 2.4: Create shared queue utilities
- **Goal:** Standardize queue handling
- **Method:** Create engines/shared/queue.py with:
  - QueueJob dataclass
  - JobStatus enum (existing: queued, running, ready, failed...)
  - progress tracking helpers
- **Risk:** LOW

### Step 2.5: Test shared imports
- **Goal:** Verify no circular imports
- **Method:**
  ```python
  from engines.shared.captions import render_caption
  from engines.shared.image_api import ImageGenerator
  from engines.shared.prompts import PromptTemplate
  ```
- **Validation:** All imports silent (no errors)
- **Risk:** LOW

---

## PHASE 3: Clipper Engine Polish

### Step 3.1: Module split clipper.py
- **Goal:** Break monolithic clipper.py into focused modules
- **Method:** Split into:
  | Module | Content |
  |--------|---------|
  | main.py | run_clipper(), enqueue_clipper() |
  | heatmap.py | fetch_heatmap(), get_video_info() |
  | downloader.py | yt-dlp download wrapper |
  | ffmpeg_clipper.py | FFmpeg cropping logic |
- **Reference:** engines/clipper/clipper.py
- **Risk:** LOW

### Step 3.2: Integrate shared captions into clipper
- **Goal:** Use centralized captions (Phase 2)
- **Method:** Import from engines.shared.captions
- **Reference:** new engines/shared/captions.py
- **Risk:** LOW

### Step 3.3: Verify clipper functionality
- **Goal:** Ensure clipper still works end-to-end
- **Validation:**
  - Test scan endpoint: POST /api/clipper/scan
  - Test clip endpoint: POST /api/clipper/clip
- **Reference:** api.py lines 386-441
- **Risk:** LOW

---

## PHASE 4: New Engine Skeletons

### Step 4.1: Create history engine (documentary)
- **Goal:** New engine for historical content
- **Structure:**
  ```
  engines/history/
  ├── __init__.py
  ├── main.py      # def run_history(config)
  ├── prompts.py  # Documentary prompts
  ├── tts.py
  ├── captions.py
  ├── image_gen.py
  ├── video_gen.py
  ├── assets/
  └── templates/
  ```

### Step 4.2: Create scary engine (horror)
- **Goal:** New engine for horror content
- **Structure:**
  ```
  engines/scary/
  ├── __init__.py
  ├── main.py
  ├── prompts.py
  ├── tts.py
  ├── captions.py
  ├── sfx.py      # Horror sound effects
  ├── hooks.py
  ├── image_gen.py
  ├── video_gen.py
  ├── assets/
  └── templates/
  ```

### Step 4.3: Create motivational engine
- **Goal:** New engine for motivational content
- **Structure:** Similar pattern

### Step 4.4: Create shorts engine (TikTok-style)
- **Goal:** New engine for short-form content

---

## PHASE 5: Documentation

### Step 5.1: Create architecture doc
- **Goal:** Document new architecture
- **Method:** Write docs/architecture.md covering:
  - Directory structure
  - Engine interface contract
  - Shared systems usage
  - Backend route registration

### Step 5.2: Document engine creation
- **Goal:** Guide for adding new engines
- **Method:** Add ENGINES.md guide

---

# 5. TESTING AND VALIDATION

## Mandatory Verification After Each Phase

### Phase 1 Verification
- [ ] Backend starts: `python backend/app.py`
- [ ] Health check: `curl http://localhost:5000/api/status`
- [ ] Jobs list: `curl http://localhost:5000/api/jobs`
- [ ] All existing routes respond correctly

### Phase 2 Verification
- [ ] Test shared imports:
  ```python
  from engines.shared.captions import CaptionStyle, render_caption
  from engines.shared.image_api import ImageGenerator
  from engines.shared.prompts import PromptTemplate
  from engines.shared.queue import QueueJob
  ```
- [ ] Captions render produce output
- [ ] Image API initializes

### Phase 3 Verification
- [ ] Clipper scan works: `curl -X POST http://localhost:5000/api/clipper/scan -H "Content-Type: application/json" -d '{"url":"https://youtube.com/watch?v=..."}'`
- [ ] Clips generate and export

### Phase 4 Verification
- [ ] New engines import without error
- [ ] Each has generate_video() entry point

### Phase 5 Verification
- [ ] Documentation is readable
- [ ] Engine creation guide makes sense

## Success Criteria

1. **ALL existing functionality preserved**
   - Chat videos generate correctly
   - Clipper extracts clips correctly
   - All API endpoints respond
   
2. **Architecture is modular**
   - Each engine self-contained
   - No cross-engine imports
   - Shared systems centralized

3. **No breaking changes**
   - api.py routes compatible
   - Frontend works unchanged
   - Config values preserved
