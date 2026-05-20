# SAFE DEBUG RULES

## TOKEN LIMIT RULES

NEVER:

* scan repository
* inspect architecture
* analyze entire project
* read full files over 300 lines
* reread same file repeatedly
* retry failed edits automatically
* rewrite entire files

ALWAYS:

* use targeted line reads
* read ONLY requested functions/blocks
* patch minimal lines only
* stop after diagnosis
* wait for approval before patching

---

# READ RULES

GOOD:
Read ONLY:
api.py lines 580-640

BAD:
Inspect api.py architecture

---

# DEBUG WORKFLOW

STEP 1:
Diagnosis ONLY

STEP 2:
Wait for approval

STEP 3:
Patch ONLY approved lines

---

# PATCH RULES

* return exact changed blocks only
* no explanations unless requested
* no duplicate systems
* preserve existing logic
* preserve UI/styling

---

# SEARCH RULES

ONLY search relevant systems.

Examples:

* ffmpeg issue → search ffmpeg subprocess block
* Gemini issue → search gemini functions
* upload issue → search upload route

DO NOT grep entire repository.

---

# SAFETY RULES

DO NOT TOUCH unless explicitly requested:

* queue system
* OAuth
* analytics
* upload logic
* worker threads
* rendering engine

---

# GOAL

Act like a senior debugging engineer:

* diagnose first
* patch minimally
* preserve systems
* minimize token usage
