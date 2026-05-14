from flask import session, redirect, request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from datetime import date, timedelta, datetime
from youtube_api import get_flow
from flask import Flask, request, jsonify, send_file, render_template_string, Response
from flask_cors import CORS
from dotenv import load_dotenv
load_dotenv()
import os
import sys
import subprocess
import time
import threading
import uuid
import shutil
from pathlib import Path
import json
import traceback
from googleapiclient.http import MediaFileUpload

try:
    from engines.chat.telegram_sender import send_video
except Exception:
    send_video = None

# Add config
try:
    from config import OUTPUT_DIR, SCRIPTS_DIR, PROJECTS_DIR, IS_WINDOWS, normalize_path
except ImportError:
    OUTPUT_DIR = Path("output")
    SCRIPTS_DIR = Path("engines/chat/scripts")
    PROJECTS_DIR = Path("projects")
    IS_WINDOWS = sys.platform == "win32"
    def normalize_path(p):
        return str(Path(p))

# Create directories
for directory in [OUTPUT_DIR, SCRIPTS_DIR, PROJECTS_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

# ── FIX: do NOT pass static_folder with static_url_path=''
# That causes Werkzeug's static catch-all to intercept POST requests
# and return 405 before your explicit routes are reached.
app = Flask(__name__)

app.secret_key = "riya_super_secret_key_123"
app.config["SECRET_KEY"] = "riya_super_secret_key_123"

app.config["SESSION_TYPE"] = "filesystem"
app.config["SESSION_PERMANENT"] = True
app.config["SESSION_USE_SIGNER"] = True
app.config["SESSION_FILE_DIR"] = "./flask_session"
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = False

from flask_session import Session
Session(app)
app.config["SESSION_REFRESH_EACH_REQUEST"] = True

CORS(app, supports_credentials=True)


JOBS = {}
JOBS_LOCK = threading.Lock()
JOB_QUEUE = []
WORKER_RUNNING = False

# ── A1: Status Enum, Progress Map & Validation ──
ALLOWED_JOB_STATUSES = {
    'queued', 'running', 'rendering', 'finalizing',
    'ready', 'uploading', 'uploaded', 'failed', 'cancelled',
    'interrupted', 'published'
}

JOB_PROGRESS = {
    'queued': 0, 'running': 10, 'tts': 25, 'rendering': 55,
    'finalizing': 80, 'ready': 100, 'uploading': 90, 'uploaded': 100,
    'failed': -1, 'cancelled': -1, 'interrupted': -1, 'published': 100
}

TERMINAL_STATUSES = {'ready', 'uploaded', 'done', 'failed', 'cancelled', 'interrupted', 'published'}

ACTIVE_JOB_STATUSES = {'running', 'rendering', 'finalizing', 'uploading'}

# ── A17: Persistence debounce timer ──
_persist_timer = None
_persist_lock = threading.Lock()

# ── Helper: Set Job Status ──
def set_job_status(job_id, status, error=None):
    """A1: Centralized status setter with validation, progress, heartbeat, persistence."""
    if status not in ALLOWED_JOB_STATUSES:
        print(f"[WARNING] Rejected invalid status '{status}' for job {job_id}")
        return

    with JOBS_LOCK:
        if job_id not in JOBS:
            return
        old_status = JOBS[job_id].get('status')
        JOBS[job_id]['status'] = status
        JOBS[job_id]['progress'] = JOB_PROGRESS.get(status, 0)
        JOBS[job_id]['last_status_change'] = datetime.utcnow().isoformat()
        if status in TERMINAL_STATUSES:
            JOBS[job_id]['last_worker_heartbeat'] = None
        elif status in ACTIVE_JOB_STATUSES:
            JOBS[job_id]['last_worker_heartbeat'] = datetime.utcnow().isoformat()
        else:
            JOBS[job_id]['last_worker_heartbeat'] = None
        if error:
            JOBS[job_id]['error'] = error

    # A4: Recalculate queue positions if entering/leaving queued
    if old_status == 'queued' or status == 'queued':
        recalculate_queue_positions()

    # A17: Persistence — immediate on terminal, debounced otherwise
    if status in TERMINAL_STATUSES:
        save_jobs_state()
    else:
        _schedule_persist()



# ── A2: Process Registry ──
ACTIVE_PROCESSES = {}
ACTIVE_PROCESSES_LOCK = threading.Lock()

def register_process(job_id, proc):
    """Register a subprocess for a job."""
    with ACTIVE_PROCESSES_LOCK:
        ACTIVE_PROCESSES[job_id] = proc

def unregister_process(job_id):
    """Unregister a subprocess for a job."""
    with ACTIVE_PROCESSES_LOCK:
        if job_id in ACTIVE_PROCESSES:
            del ACTIVE_PROCESSES[job_id]

def get_process(job_id):
    """Retrieve the subprocess for a job."""
    with ACTIVE_PROCESSES_LOCK:
        return ACTIVE_PROCESSES.get(job_id)


# ── A3: Queue Concurrency Limit ──
MAX_CONCURRENT_JOBS = 1

def count_active_jobs():
    """Count jobs currently in active states."""
    with JOBS_LOCK:
        return sum(1 for j in JOBS.values() if j.get('status') in {'running', 'rendering', 'finalizing'})

def worker_loop():
    """Main worker loop to process jobs with concurrency limit."""
    global WORKER_RUNNING
    while WORKER_RUNNING:
        active_count = count_active_jobs()
        if active_count >= MAX_CONCURRENT_JOBS:
            time.sleep(2)  # Wait before re-checking
            continue

        # Pop the next job from the queue
        with JOBS_LOCK:
            if not JOB_QUEUE:
                time.sleep(2)  # No jobs to process
                continue
            job_id = JOB_QUEUE.pop(0)

        # Process the job
        run_generation_job(job_id)


# ── A4: Queue Position Tracking ──
def recalculate_queue_positions():
    """Assign queue_position = 1, 2, 3… to queued jobs sorted by created_at."""
    with JOBS_LOCK:
        # Collect all queued jobs and sort by creation time
        queued_jobs = [
            (job_id, job) for job_id, job in JOBS.items()
            if job.get('status') == 'queued'
        ]
        queued_jobs.sort(key=lambda x: x[1].get('created_at', ''))

        # Assign positions to queued jobs
        for position, (job_id, job) in enumerate(queued_jobs, start=1):
            job['queue_position'] = position

        # Clear queue_position for non-queued jobs
        for job_id, job in JOBS.items():
            if job.get('status') != 'queued':
                job['queue_position'] = None

# ── A5: Worker Heartbeat ──
def update_heartbeat(job_id):
    """Update heartbeat timestamp for a running job."""
    with JOBS_LOCK:
        if job_id in JOBS:
            JOBS[job_id]['last_worker_heartbeat'] = datetime.utcnow().isoformat()

def heartbeat_loop(job_id, proc, stop_event):
    """Background thread: updates heartbeat every 5s while proc is alive."""
    while proc.poll() is None and not stop_event.is_set():
        update_heartbeat(job_id)
        stop_event.wait(5)

# ── A6: FFmpeg & ffprobe Existence Check ──
FFMPEG_AVAILABLE = False
_ffmpeg_path = shutil.which('ffmpeg')
_ffprobe_path = shutil.which('ffprobe')

# Fallback: check known extracted location
if not _ffmpeg_path or not _ffprobe_path:
    _fallback_bin = Path(r"E:\ffmpeg\ffmpeg-8.1.1-essentials_build\bin")
    if (_fallback_bin / "ffmpeg.exe").exists():
        _ffmpeg_path = str(_fallback_bin / "ffmpeg.exe")
        _ffprobe_path = str(_fallback_bin / "ffprobe.exe")

if _ffmpeg_path and _ffprobe_path:
    FFMPEG_AVAILABLE = True
    print(f"[INFO] ffmpeg found at {_ffmpeg_path}")
    print(f"[INFO] ffprobe found at {_ffprobe_path}")
else:
    print("[ERROR] ffmpeg/ffprobe not found in PATH — rendering disabled")

# ── A8: Windows Process-Tree Cleanup ──
def kill_process_tree(job_id):
    """Kill process tree using taskkill (Windows) or proc.kill() fallback."""
    with ACTIVE_PROCESSES_LOCK:
        proc = ACTIVE_PROCESSES.pop(job_id, None)
    if not proc:
        return
    try:
        if IS_WINDOWS:
            subprocess.run(
                ['taskkill', '/F', '/T', '/PID', str(proc.pid)],
                timeout=10, capture_output=True
            )
            print(f"[INFO] taskkill /F /T /PID {proc.pid} for job {job_id}")
        else:
            proc.kill()
            print(f"[INFO] proc.kill() for job {job_id} (pid={proc.pid})")
    except Exception as e:
        print(f"[WARNING] taskkill failed for {job_id}, fallback proc.kill(): {e}")
        try:
            proc.kill()
        except Exception:
            pass

# ── A9: Watchdog Timeouts ──
TTS_TIMEOUT = 300
FFMPEG_TIMEOUT = 600
UPLOAD_TIMEOUT = 300
TELEGRAM_TIMEOUT = 60

# ── A11: Cancellation Check ──
def is_cancelled(job_id):
    with JOBS_LOCK:
        return JOBS.get(job_id, {}).get('status') == 'cancelled'

# ── A13: Cleanup Helper ──
def cleanup_job_temp_files(job_id):
    """Remove temp dir, partial mp4s for a job."""
    try:
        partial = OUTPUT_DIR / "jobs" / f"{job_id}.mp4"
        if partial.exists():
            partial.unlink(missing_ok=True)
            print(f"[INFO] Cleaned up partial file: {partial}")
    except PermissionError:
        print(f"[WARNING] PermissionError cleaning {job_id}")
    except Exception as e:
        print(f"[WARNING] Cleanup error for {job_id}: {e}")

# ── A16: ffprobe Metadata Extraction ──
def get_video_metadata(path):
    """Return {duration_sec, width, height, fps} or None."""
    if not FFMPEG_AVAILABLE:
        return None
    try:
        result = subprocess.run(
            [_ffprobe_path, '-v', 'quiet', '-print_format', 'json',
             '-show_streams', '-show_format', str(path)],
            capture_output=True, text=True, timeout=15
        )
        data = json.loads(result.stdout)
        video_stream = next((s for s in data.get('streams', []) if s.get('codec_type') == 'video'), None)
        fmt = data.get('format', {})
        if not video_stream:
            return None
        fps_parts = video_stream.get('r_frame_rate', '30/1').split('/')
        fps = round(int(fps_parts[0]) / int(fps_parts[1]), 2) if len(fps_parts) == 2 and int(fps_parts[1]) else 30
        return {
            'duration_sec': round(float(fmt.get('duration', 0)), 2),
            'width': int(video_stream.get('width', 0)),
            'height': int(video_stream.get('height', 0)),
            'fps': fps
        }
    except Exception as e:
        print(f"[WARNING] ffprobe metadata failed: {e}")
        return None


def set_job(job_id, **updates):
    with JOBS_LOCK:
        if job_id in JOBS:
            JOBS[job_id].update(updates)


STALE_HEARTBEAT_THRESHOLD = timedelta(hours=1)

def public_job(job):
    public = dict(job)
    if public.get('status') in TERMINAL_STATUSES:
        public['last_worker_heartbeat'] = None
    else:
        last_hb = public.get('last_worker_heartbeat')
        if last_hb:
            try:
                hb_time = datetime.fromisoformat(last_hb)
                if datetime.utcnow() - hb_time > STALE_HEARTBEAT_THRESHOLD:
                    public['last_worker_heartbeat'] = None
            except Exception:
                public['last_worker_heartbeat'] = None
    return public

# ── A14: Telegram Validation on Startup ──
TELEGRAM_BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN', '')
TELEGRAM_CHAT_ID = os.environ.get('TELEGRAM_CHAT_ID', '')
TELEGRAM_ENABLED = bool(TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID)
_telegram_bot_name = ''

if TELEGRAM_ENABLED:
    try:
        import requests as _req
        _tg_resp = _req.get(f'https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getMe', timeout=5)
        _tg_data = _tg_resp.json()
        print(f"[INFO] Telegram getMe response: {json.dumps(_tg_data, indent=2)}")
        if _tg_data.get('ok'):
            _telegram_bot_name = _tg_data.get('result', {}).get('username', '')
            print(f"[INFO] Telegram: enabled (bot: @{_telegram_bot_name})")
        else:
            print(f"[WARNING] Telegram getMe failed: {_tg_data}")
            print("[INFO] Telegram credentials present, will still attempt send on job completion")
    except Exception as _tg_err:
        print(f"[WARNING] Telegram validation failed: {_tg_err}")
        print("[INFO] Telegram credentials present, will still attempt send on job completion")
else:
    print("[WARNING] TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID missing — Telegram disabled")

# ── A17: Job Persistence — Debounced Writes ──
JOBS_STATE_FILE = Path('jobs_state.json')

def save_jobs_state():
    """Write JOBS dict to disk (exclude non-serializable fields)."""
    global _persist_timer
    with _persist_lock:
        if _persist_timer:
            _persist_timer.cancel()
            _persist_timer = None
    try:
        with JOBS_LOCK:
            serializable = {}
            for jid, j in JOBS.items():
                entry = {k: v for k, v in j.items() if k not in ('_heartbeat_thread', '_stop_event')}
                if entry.get('status') in TERMINAL_STATUSES:
                    entry['last_worker_heartbeat'] = None
                serializable[jid] = entry
        with open(str(JOBS_STATE_FILE), 'w', encoding='utf-8') as f:
            json.dump(serializable, f, indent=2, default=str)
    except Exception as e:
        print(f"[ERROR] Failed to save jobs state: {e}")

def _schedule_persist():
    """Debounce: schedule a persist 5s from now, resetting any previous timer."""
    global _persist_timer
    with _persist_lock:
        if _persist_timer:
            _persist_timer.cancel()
        _persist_timer = threading.Timer(5.0, save_jobs_state)
        _persist_timer.daemon = True
        _persist_timer.start()


def start_worker_thread():
    """Start a single background worker thread if one is not already running."""
    global WORKER_RUNNING
    with JOBS_LOCK:
        if WORKER_RUNNING:
            return False
        WORKER_RUNNING = True

    thread = threading.Thread(target=generation_worker, daemon=True)
    thread.start()
    print("[QUEUE] Worker thread launched")
    return True

import atexit
atexit.register(save_jobs_state)

# ── A18: Startup Recovery — Mark Interrupted ──
def _recover_jobs_on_startup():
    """Load jobs_state.json and restore queued jobs. Stale active jobs are interrupted."""
    if not JOBS_STATE_FILE.exists():
        return 0
    try:
        with open(str(JOBS_STATE_FILE), 'r', encoding='utf-8') as f:
            saved = json.load(f)
        interrupted_count = 0
        restored_queue = []
        stale_statuses = {'running', 'rendering', 'finalizing', 'uploading'}
        for jid, j in saved.items():
            status = j.get('status')
            if status in stale_statuses:
                j['status'] = 'interrupted'
                j['progress'] = JOB_PROGRESS.get('interrupted', -1)
                j['queue_position'] = None
                j['last_worker_heartbeat'] = None
                interrupted_count += 1
            elif status == 'queued':
                restored_queue.append(jid)
                j['queue_position'] = None
                j['last_worker_heartbeat'] = None
            elif status in TERMINAL_STATUSES:
                j['last_worker_heartbeat'] = None
            JOBS[jid] = j

        if restored_queue:
            restored_queue.sort(key=lambda jid: JOBS[jid].get('created_at', ''))
            JOB_QUEUE.extend(restored_queue)
            print(f"[QUEUE] Restored {len(restored_queue)} queued job(s) from previous state")

        if interrupted_count:
            print(f"[INFO] Marked {interrupted_count} jobs as interrupted")
        return interrupted_count
    except Exception as e:
        print(f"[WARNING] Failed to load jobs_state.json: {e}")
        return 0

_recovered_count = _recover_jobs_on_startup()



def run_generation_job(job_id):
    """A19: Full worker with status transitions, heartbeat, cancellation, process registry."""
    job = JOBS.get(job_id)
    if not job:
        return

    # A6: Check ffmpeg availability
    if not FFMPEG_AVAILABLE:
        set_job_status(job_id, 'failed', error='ffmpeg not installed')
        return

    # ── Stage: running (progress=10) ──
    set_job_status(job_id, 'running')
    set_job(job_id, started=time.time())

    # A11: Pre-TTS cancellation check
    if is_cancelled(job_id):
        cleanup_job_temp_files(job_id)
        return

    for path in [
        OUTPUT_DIR / "frames",
        OUTPUT_DIR / "audio_temp",
        OUTPUT_DIR / "audio",
    ]:
        if path.exists():
            shutil.rmtree(path)

    for path in [
        OUTPUT_DIR / "gameplay.mp4",
        OUTPUT_DIR / "final_audio.mp3",
        OUTPUT_DIR / "final.mp4",
    ]:
        try:
            path.unlink(missing_ok=True)
        except Exception:
            pass

    script_file = SCRIPTS_DIR / f"job_{job_id}.txt"
    with open(str(script_file), "w", encoding="utf-8") as f:
        f.write(job["script"])

    if IS_WINDOWS:
        python_cmd = [sys.executable]
    else:
        python_cmd = ["python3"]

    stop_event = threading.Event()

    try:
        print(f"[QUEUE] Starting generation for {job_id}")
        # ── TTS + Render stage (using subprocess.Popen for heartbeat) ──
        update_heartbeat(job_id)

        proc = subprocess.Popen(
            python_cmd + [
                "-m", "engines.chat.main",
                "--theme", job["theme"],
                "--speed", str(job["speed"]),
                "--script-file", str(script_file),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=str(Path.cwd()),
            env={**os.environ, "TELEGRAM_ENABLED": "false"},
        )

        # A2: Register process
        with ACTIVE_PROCESSES_LOCK:
            ACTIVE_PROCESSES[job_id] = proc

        # A5: Start heartbeat thread
        hb_thread = threading.Thread(target=heartbeat_loop, args=(job_id, proc, stop_event), daemon=True)
        hb_thread.start()

        # ── Stage: rendering (progress=55) ──
        set_job_status(job_id, 'rendering')

        # A9: Wait with timeout
        try:
            stdout, stderr = proc.communicate(timeout=FFMPEG_TIMEOUT)
        except subprocess.TimeoutExpired:
            stop_event.set()
            kill_process_tree(job_id)
            set_job_status(job_id, 'failed', error=f'Generation timed out after {FFMPEG_TIMEOUT}s')
            cleanup_job_temp_files(job_id)
            return

        # Stop heartbeat
        stop_event.set()

        # A2: Remove from process registry
        with ACTIVE_PROCESSES_LOCK:
            ACTIVE_PROCESSES.pop(job_id, None)

        # A11: Post-render cancellation check
        if is_cancelled(job_id):
            cleanup_job_temp_files(job_id)
            return

        if proc.returncode != 0:
            print(f"[QUEUE] Job {job_id} failed with returncode {proc.returncode}")
            set_job_status(job_id, 'failed', error='Generation failed')
            set_job(job_id, details=stderr, stdout=stdout, finished=time.time())
            return

        # ── Stage: finalizing (progress=80) ──
        set_job_status(job_id, 'finalizing')

        video_file = OUTPUT_DIR / "final.mp4"
        if not video_file.exists():
            set_job_status(job_id, 'failed', error='Video file not created')
            set_job(job_id, details=f"Missing output: {video_file}", finished=time.time())
            return

        jobs_dir = OUTPUT_DIR / "jobs"
        jobs_dir.mkdir(parents=True, exist_ok=True)
        job_video = jobs_dir / f"{job_id}.mp4"
        shutil.copy2(video_file, job_video)

        # A16: Extract metadata
        metadata = get_video_metadata(job_video)
        if metadata:
            set_job(job_id, metadata=metadata)

        # A11: Pre-Telegram cancellation check
        if is_cancelled(job_id):
            cleanup_job_temp_files(job_id)
            return

        # ── A15: Telegram Send ──
        telegram_status = "skipped"
        telegram_error = ""
        if job_video.exists() and not is_cancelled(job_id):
            if TELEGRAM_ENABLED and send_video:
                # Progress 90
                set_job(job_id, progress=90)
                update_heartbeat(job_id)
                print(f"[QUEUE] Telegram send attempt for job {job_id}")
                try:
                    result = send_video(str(job_video))
                    telegram_status = "sent" if result else "failed"
                    print(f"[INFO] Telegram send result: {result}")
                    if not result:
                        telegram_error = "Telegram upload returned failure"
                except Exception as exc:
                    telegram_error = str(exc)
                    print(f"[WARNING] Telegram send failed: {exc}")
                    traceback.print_exc()
                    # One retry
                    try:
                        result = send_video(str(job_video))
                        telegram_status = "sent" if result else "failed"
                        if not result:
                            telegram_error = "Telegram upload returned failure on retry"
                    except Exception as exc2:
                        telegram_status = "failed"
                        telegram_error = str(exc2)
                        print(f"[WARNING] Telegram retry also failed: {exc2}")
                        traceback.print_exc()
            else:
                if not TELEGRAM_ENABLED:
                    print(f"[QUEUE] Telegram not sent for job {job_id}: credentials not configured")
                elif not send_video:
                    print(f"[QUEUE] Telegram not sent for job {job_id}: send_video handler unavailable")
                telegram_status = "skipped"
        else:
            if not job_video.exists():
                print(f"[QUEUE] Telegram not sent: video file missing for job {job_id}")

        # ── Stage: ready (progress=100) ──
        set_job_status(job_id, 'ready')
        set_job(
            job_id,
            video_url=f"/output/jobs/{job_id}.mp4",
            message="Video generated successfully",
            telegram_status=telegram_status,
            telegram_error=telegram_error,
            finished=time.time(),
        )

    except Exception as e:
        stop_event.set()
        with ACTIVE_PROCESSES_LOCK:
            ACTIVE_PROCESSES.pop(job_id, None)
        print(f"[QUEUE] Job failed: {e}")
        traceback.print_exc()
        set_job_status(job_id, 'failed', error=str(e))
        set_job(job_id, details=traceback.format_exc(), finished=time.time())
    finally:
        stop_event.set()
        try:
            script_file.unlink(missing_ok=True)
        except Exception:
            pass



def generation_worker():
    """A3: Worker loop with concurrency limit."""
    global WORKER_RUNNING
    print("[QUEUE] generation_worker started")
    while True:
        try:
            active_count = count_active_jobs()
            if active_count >= MAX_CONCURRENT_JOBS:
                time.sleep(2)
                continue

            with JOBS_LOCK:
                if not JOB_QUEUE:
                    time.sleep(2)
                    continue
                job_id = JOB_QUEUE.pop(0)

            print(f"[QUEUE] Processing job {job_id}")
            print("[QUEUE] Starting generation")
            run_generation_job(job_id)
            print(f"[QUEUE] Job complete: {job_id}")
        except Exception as e:
            print("[WORKER CRASH]", e)
            traceback.print_exc()
            time.sleep(2)


if JOB_QUEUE:
    recalculate_queue_positions()
    start_worker_thread()


def enqueue_generation(script, theme, speed):
    """A10: Enqueue with all new fields."""
    global WORKER_RUNNING
    job_id = uuid.uuid4().hex[:12]
    with JOBS_LOCK:
        JOBS[job_id] = {
            "id": job_id,
            "status": "queued",
            "script": script,
            "title": next((line.strip() for line in script.splitlines() if line.strip()), "Untitled video")[:80],
            "theme": theme,
            "speed": speed,
            "created": time.time(),
            "created_at": datetime.utcnow().isoformat(),
            "progress": 0,
            "retry_count": 0,
            "queue_position": None,
            "last_worker_heartbeat": None,
            "last_status_change": datetime.utcnow().isoformat(),
            "metadata": None,
            "error": None,
        }
        JOB_QUEUE.append(job_id)

    recalculate_queue_positions()
    _schedule_persist()

    if start_worker_thread():
        print(f"[QUEUE] Job queued and worker started: {job_id}")
    else:
        print(f"[QUEUE] Job queued: {job_id}")

    position = JOBS[job_id].get('queue_position', 1)
    return job_id, position



@app.route("/")
def index():
    """Serve the main web UI"""
    try:
        with open("web_ui.html", "rb") as f:
            content = f.read().decode("utf-8", errors="replace")
            content = content.replace("<head>", "<head>\n<!-- served-by: e:\\Harshal-Website\\api.py utf8-bytes -->", 1)
            return Response(content, mimetype="text/html; charset=utf-8")
    except Exception as e:
        return f"<h1>Error: {e}</h1>", 500


@app.route("/api/health", methods=["GET"])
def health():
    """Health check endpoint"""
    return jsonify({
        "status": "online",
        "version": "1.0",
        "platform": sys.platform,
        "tts_available": check_tts_availability()
    })


def check_tts_availability():
    """Check which TTS engines are available"""
    available = []
    try:
        import gtts
        available.append("gtts")
    except:
        pass
    try:
        import pyttsx3
        available.append("pyttsx3")
    except:
        pass
    return available if available else ["none"]


def normalize_chat_script(script):
    """Convert free-form UI text into the chat format expected by the engine."""
    lines = [line.strip() for line in script.splitlines() if line.strip()]
    if any(line.startswith("ME:") for line in lines) and any(line.startswith("OTHER:") for line in lines):
        return script

    messages = []
    for index, line in enumerate(lines):
        if ":" in line:
            messages.append(line)
        else:
            speaker = "Alex" if index % 2 == 0 else "Riya"
            messages.append(f"{speaker}: {line}")

    if not messages:
        return script

    return "ME: Alex\nOTHER: Riya\n\n" + "\n".join(messages)


@app.route("/api/generate/chat", methods=["POST"])
def generate_chat():
    """Queue chat video generation and return immediately."""
    # A6: 503 if ffmpeg unavailable
    if not FFMPEG_AVAILABLE:
        return jsonify({"error": "ffmpeg not installed — rendering disabled"}), 503
    try:
        data = request.json
        script = normalize_chat_script(data.get("script", "").strip())
        theme = data.get("theme", "whatsapp_dark")
        speed = data.get("speed", "1")

        if not script:
            return jsonify({"error": "Script cannot be empty"}), 400

        job_id, position = enqueue_generation(script, theme, speed)
        return jsonify({
            "status": "queued",
            "job_id": job_id,
            "position": position,
            "message": "Video queued"
        }), 202
    except Exception as e:
        return jsonify({
            "error": str(e),
            "traceback": traceback.format_exc()
        }), 500


@app.route("/api/jobs/<job_id>", methods=["GET"])
def get_job(job_id):
    """Return generation job status."""
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            return jsonify({"error": "Job not found"}), 404
        return jsonify(public_job(job))


@app.route("/api/jobs/<job_id>", methods=["DELETE"])
def delete_job(job_id):
    """A12: Cancel any job (including running). Kill process, cleanup, remove."""
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            return jsonify({"error": "Job not found"}), 404

    # Cancel first (so worker sees it)
    set_job_status(job_id, 'cancelled')

    # Kill active process if any
    kill_process_tree(job_id)

    # Cleanup temp files
    cleanup_job_temp_files(job_id)

    # Remove from queue
    with JOBS_LOCK:
        if job_id in JOB_QUEUE:
            JOB_QUEUE.remove(job_id)
        JOBS.pop(job_id, None)

    recalculate_queue_positions()
    save_jobs_state()

    return jsonify({"status": "removed", "job_id": job_id}), 200


@app.route("/api/jobs", methods=["GET"])
def list_jobs():
    """A20: Return current generation jobs with all new fields."""
    with JOBS_LOCK:
        jobs = []
        for job in JOBS.values():
            jobs.append(public_job(job))
        jobs.sort(key=lambda item: item.get("created", 0), reverse=True)
        return jsonify({"jobs": jobs})


@app.route("/api/debug/queue", methods=["GET"])
def debug_queue():
    """Return live queue diagnostics."""
    with JOBS_LOCK:
        queue_size = len(JOB_QUEUE)
        active_jobs = sum(1 for j in JOBS.values() if j.get('status') in {'running', 'rendering', 'finalizing'})
        worker_alive = WORKER_RUNNING
    return jsonify({
        "queue_size": queue_size,
        "active_jobs": active_jobs,
        "worker_alive": worker_alive
    })


@app.route("/api/jobs/<job_id>/retry", methods=["POST"])
def retry_job(job_id):
    """A10: Retry a failed/interrupted job (max 3 retries)."""
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            return jsonify({"error": "Job not found"}), 404
        if job.get('status') not in ('failed', 'interrupted'):
            return jsonify({"error": "Only failed/interrupted jobs can be retried"}), 400
        if job.get('retry_count', 0) >= 3:
            return jsonify({"error": "Max retries exceeded. Manual reset required."}), 400
        job['retry_count'] = job.get('retry_count', 0) + 1

    set_job_status(job_id, 'queued')
    with JOBS_LOCK:
        if job_id not in JOB_QUEUE:
            JOB_QUEUE.append(job_id)

    recalculate_queue_positions()

    start_worker_thread()
    return jsonify({"status": "queued", "retry_count": JOBS[job_id].get('retry_count', 0), "id": job_id})


@app.route("/api/jobs/<job_id>/reset", methods=["POST"])
def reset_job(job_id):
    """A10: Reset retry count to 0."""
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            return jsonify({"error": "Job not found"}), 404
        job['retry_count'] = 0
    save_jobs_state()
    return jsonify({"status": "reset", "retry_count": 0, "id": job_id})




@app.route("/api/generate/chat-fast", methods=["POST"])
def generate_chat_fast():
    """Fast preview generation (lower quality)"""
    try:
        data = request.json
        script = normalize_chat_script(data.get("script", "").strip())
        theme = data.get("theme", "whatsapp_dark")

        if not script:
            return jsonify({"error": "Script cannot be empty"}), 400

        return jsonify({
            "status": "preview_ready",
            "duration": len(script.split("\n")) * 2
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/generate/chat", methods=["POST"])
def generate_chat_alt():
    """Alternative endpoint for older UI calls."""
    if not FFMPEG_AVAILABLE:
        return jsonify({"error": "ffmpeg not installed — rendering disabled"}), 503
    try:
        data = request.json
        script = normalize_chat_script(data.get("script", "").strip())
        theme = data.get("theme", "whatsapp_dark")
        speed = data.get("speed", "1")

        if not script:
            return jsonify({"error": "Script cannot be empty"}), 400

        job_id, position = enqueue_generation(script, theme, speed)
        return jsonify({
            "status": "queued",
            "job_id": job_id,
            "position": position,
            "message": "Video queued"
        }), 202
    except Exception as e:
        import traceback
        return jsonify({
            "error": str(e),
            "traceback": traceback.format_exc()
        }), 500


@app.route("/output/<path:filename>")
def serve_output(filename):
    """Serve files from output directory"""
    try:
        file_path = OUTPUT_DIR / filename
        if not file_path.exists():
            return jsonify({"error": "File not found"}), 404
        # ── FIX: removed hardcoded mimetype='video/mp4' so Flask
        # auto-detects correct type for mp4, png, mp3, etc.
        return send_file(str(file_path))
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/projects/save", methods=["POST"])
def save_project():
    """Save project metadata"""
    try:
        data = request.json
        project_name = data.get("name", "untitled").replace(" ", "_")
        script = data.get("script", "")
        theme = data.get("theme", "whatsapp_dark")

        PROJECTS_DIR.mkdir(exist_ok=True)

        project_file = PROJECTS_DIR / f"{project_name}.json"
        with open(str(project_file), "w", encoding="utf-8") as f:
            json.dump({
                "name": project_name,
                "script": script,
                "theme": theme,
                "created": time.time()
            }, f, indent=2)

        return jsonify({"status": "saved", "file": str(project_file)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/projects/list", methods=["GET"])
def list_projects():
    """List all saved projects"""
    try:
        if not PROJECTS_DIR.exists():
            return jsonify({"projects": []})

        projects = []
        for file in PROJECTS_DIR.glob("*.json"):
            try:
                with open(str(file), encoding="utf-8") as f:
                    projects.append(json.load(f))
            except:
                pass

        return jsonify({
            "projects": sorted(projects, key=lambda x: x.get("created", 0), reverse=True)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/projects/load", methods=["POST"])
def load_project():
    """Load a saved project"""
    try:
        data = request.json
        project_name = data.get("name", "").replace(" ", "_")

        project_file = PROJECTS_DIR / f"{project_name}.json"
        if not project_file.exists():
            return jsonify({"error": "Project not found"}), 404

        with open(str(project_file), encoding="utf-8") as f:
            project_data = json.load(f)

        return jsonify({"status": "loaded", "project": project_data})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Endpoint not found"}), 404


# ── FIX: added 405 handler so you get clean JSON instead of HTML error page
@app.errorhandler(405)
def method_not_allowed(error):
    return jsonify({"error": "Method not allowed", "path": request.path, "method": request.method}), 405


@app.errorhandler(500)
def server_error(error):
    return jsonify({"error": "Internal server error"}), 500

# =========================
# YOUTUBE LOGIN
# =========================

@app.route("/login/youtube")
def login_youtube():

    try:

        os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"

        flow = get_flow()

        authorization_url, state = flow.authorization_url(
    access_type="offline",
    include_granted_scopes="true",
    prompt="consent",
    code_challenge_method="S256"
)

        app.config["YOUTUBE_CODE_VERIFIER"] = flow.code_verifier
        app.config["YOUTUBE_STATE"] = state
        
        session.modified = True

        return redirect(authorization_url)

    except Exception as e:

        print("YOUTUBE LOGIN ERROR")
        print(str(e))

        traceback.print_exc()

        return jsonify({
            "error": str(e)
        }), 500



# =========================
# OAUTH CALLBACK
# =========================

@app.route("/oauth2callback")
def oauth2callback():

    flow = get_flow()
    print("CONFIG VERIFIER:", app.config.get("YOUTUBE_CODE_VERIFIER"))
    
    flow.code_verifier = app.config["YOUTUBE_CODE_VERIFIER"]
    
    flow.fetch_token(
        authorization_response=request.url
    )

    credentials = flow.credentials

    session["credentials"] = {
    "token": credentials.token,
    "refresh_token": credentials.refresh_token,
    "token_uri": credentials.token_uri,
    "client_id": credentials.client_id,
    "client_secret": credentials.client_secret,
    "scopes": credentials.scopes
}

    session.modified = True
    print("SAVED CREDS:", bool(session.get("credentials")))

    return redirect("/")

# =========================
# YOUTUBE STATUS
# =========================

@app.route("/api/youtube/channel")
def youtube_channel():

    creds_data = session.get("credentials")

    if not creds_data:

        return jsonify({
            "success": False
        })

    credentials = Credentials(
        token=creds_data.get("token"),
        refresh_token=creds_data.get("refresh_token"),
        token_uri=creds_data.get("token_uri"),
        client_id=creds_data.get("client_id"),
        client_secret=creds_data.get("client_secret"),
        scopes=creds_data.get("scopes")
    )

    youtube = build(
        "youtube",
        "v3",
        credentials=credentials
    )

    response = youtube.channels().list(
        part="snippet,statistics",
        mine=True
    ).execute()

    items = response.get("items", [])

    if not items:

        return jsonify({
            "success": False
        })

    ch = items[0]

    return jsonify({
        "success": True,
        "channel": {
            "id": ch["id"],
            "name": ch["snippet"]["title"],
            "subs": ch["statistics"].get("subscriberCount", 0),
            "views": ch["statistics"].get("viewCount", 0),
            "videos": ch["statistics"].get("videoCount", 0),
            "thumb": ch["snippet"]["thumbnails"]["default"]["url"]
        }
    })

@app.route("/api/youtube/recent_videos")
def youtube_recent_videos():
    creds_data = session.get("credentials")
    if not creds_data:
        return jsonify({"error": "youtube_not_connected", "message": "Please connect your YouTube account first"}), 401

    try:
        credentials = Credentials(
            token=creds_data.get("token"),
            refresh_token=creds_data.get("refresh_token"),
            token_uri=creds_data.get("token_uri"),
            client_id=creds_data.get("client_id"),
            client_secret=creds_data.get("client_secret"),
            scopes=creds_data.get("scopes")
        )
        youtube = build("youtube", "v3", credentials=credentials)
        channel_resp = youtube.channels().list(part="contentDetails", mine=True).execute()
        items = channel_resp.get("items", [])
        if not items:
            return jsonify({"error": "channel_not_found", "message": "Connected channel not found"}), 404

        uploads_id = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
        playlist_resp = youtube.playlistItems().list(part="snippet", playlistId=uploads_id, maxResults=12).execute()
        video_ids = [item["snippet"]["resourceId"]["videoId"] for item in playlist_resp.get("items", []) if item.get("snippet", {}).get("resourceId")]
        if not video_ids:
            return jsonify({"videos": []})

        videos_resp = youtube.videos().list(part="snippet,statistics,status,contentDetails", id=','.join(video_ids)).execute()
        return jsonify({"videos": videos_resp.get("items", [])})
    except Exception as e:
        print(f"[ERROR] Failed to load recent YouTube videos: {e}")
        traceback.print_exc()
        return jsonify({"error": "youtube_recent_videos_error", "message": str(e)}), 500

# =========================
# ANALYTICS API
# =========================

@app.route("/api/youtube/analytics")
def youtube_analytics():
    try:
        # Get days parameter from query string (7, 28, 90, or None for lifetime)
        days_str = request.args.get('days', '7')
        try:
            days = int(days_str) if days_str else None
        except ValueError:
            days = 7
        
        creds_data = session.get("credentials")

        if not creds_data:
            return jsonify({"error": "youtube_not_connected", "message": "Please connect your YouTube account first"}), 401

        # Reconstruct credentials with all required fields
        try:
            credentials = Credentials(
                token=creds_data.get("token"),
                refresh_token=creds_data.get("refresh_token"),
                token_uri=creds_data.get("token_uri"),
                client_id=creds_data.get("client_id"),
                client_secret=creds_data.get("client_secret"),
                scopes=creds_data.get("scopes")
            )
        except Exception as e:
            print(f"[ERROR] Failed to reconstruct credentials: {e}")
            return jsonify({"error": "invalid_credentials", "message": str(e)}), 401

        try:
            analytics = build(
                "youtubeAnalytics",
                "v2",
                credentials=credentials
            )
        except Exception as e:
            print(f"[ERROR] Failed to build YouTube Analytics client: {e}")
            return jsonify({"error": "api_build_failed", "message": str(e)}), 500

        end_date = date.today()
        # For lifetime, go back 10 years; otherwise use specified days
        start_date = end_date - timedelta(days=days if days else 3650)

        print(f"[DEBUG] Querying analytics from {start_date} to {end_date} ({days} days)")

        try:
            response = analytics.reports().query(
                ids="channel==MINE",
                startDate=start_date.isoformat(),
                endDate=end_date.isoformat(),
                metrics="views,estimatedMinutesWatched,subscribersGained",
                dimensions="day"
            ).execute()
        except Exception as e:
            print(f"[ERROR] Analytics query failed: {e}")
            return jsonify({"error": "query_failed", "message": str(e), "debug_date_range": f"{start_date} to {end_date}"}), 500

        rows = response.get("rows", [])
        print(f"[DEBUG] Got {len(rows)} rows from YouTube Analytics")

        total_views = 0
        total_watch_minutes = 0
        total_subs = 0
        chart_data = []

        for row in rows:
            try:
                day = row[0]
                views = int(row[1])
                watch = int(row[2])
                subs = int(row[3])

                total_views += views
                total_watch_minutes += watch
                total_subs += subs

                chart_data.append({
                    "day": day,
                    "views": views
                })
            except (IndexError, ValueError) as e:
                print(f"[WARNING] Failed to parse row {row}: {e}")
                continue

        result = {
            "views": total_views,
            "watch_hours": round(total_watch_minutes / 60, 1) if total_watch_minutes > 0 else 0,
            "subs": total_subs,
            "chart": chart_data,
            "date_range": f"{start_date} to {end_date}",
            "rows_count": len(rows)
        }
        
        print(f"[DEBUG] Analytics result: {result}")
        return jsonify(result)

    except Exception as e:
        print(f"[ERROR] Unexpected error in analytics: {e}")
        print(traceback.format_exc())
        return jsonify({"error": "unexpected_error", "message": str(e), "traceback": traceback.format_exc()}), 500

# ── A20: YouTube Status Route ──
@app.route("/api/youtube/status")
def youtube_status():
    """Return YouTube OAuth connection status."""
    creds_data = session.get("credentials")
    connected = bool(creds_data and creds_data.get("token"))
    return jsonify({"connected": connected})

@app.route("/api/youtube/playlists", methods=["GET"])
def youtube_playlists():
    youtube = get_youtube_client()
    if not youtube:
        return jsonify({"error": "youtube_not_connected", "message": "Please connect your YouTube account first"}), 401
    try:
        playlists = []
        request = youtube.playlists().list(part="snippet", mine=True, maxResults=50)
        while request is not None:
            response = request.execute()
            for item in response.get("items", []):
                playlists.append({
                    "id": item["id"],
                    "title": item["snippet"].get("title", "Untitled playlist")
                })
            request = youtube.playlists().list_next(request, response)
        return jsonify({"playlists": playlists})
    except Exception as e:
        print(f"[ERROR] Failed to load playlists: {e}")
        traceback.print_exc()
        return jsonify({"error": "youtube_playlists_error", "message": str(e)}), 500

@app.route("/api/youtube/categories", methods=["GET"])
def youtube_categories():
    youtube = get_youtube_client()
    if not youtube:
        return jsonify({"error": "youtube_not_connected", "message": "Please connect your YouTube account first"}), 401
    try:
        region_code = request.args.get("regionCode", "US")
        response = youtube.videoCategories().list(part="snippet", regionCode=region_code).execute()
        categories = [
            {"id": item["id"], "title": item["snippet"].get("title", "Unknown")}
            for item in response.get("items", [])
            if item.get("snippet")
        ]
        return jsonify({"categories": categories})
    except Exception as e:
        print(f"[ERROR] Failed to load categories: {e}")
        traceback.print_exc()
        return jsonify({"error": "youtube_categories_error", "message": str(e)}), 500

@app.route("/api/youtube/upload", methods=["POST"])
def youtube_upload():
    youtube = get_youtube_client()
    if not youtube:
        return jsonify({"error": "youtube_not_connected", "message": "Please connect your YouTube account first"}), 401

    job_id = request.form.get("job_id")
    video_path = request.form.get("video_path")
    title = request.form.get("title", "Untitled Video")
    description = request.form.get("description", "")
    tags = request.form.get("tags", "")
    privacy_status = request.form.get("privacy_status", "private")
    publish_at = request.form.get("publish_at", "").strip()
    playlist_id = request.form.get("playlist_id", "").strip()
    audience = request.form.get("audience", "not_kids")
    category_id = request.form.get("category_id", "22")

    if not video_path:
        return jsonify({"error": "missing_video_path", "message": "video_path is required"}), 400

    if job_id:
        set_job_status(job_id, 'uploading')
        set_job(job_id, youtube_privacy_status=privacy_status, youtube_publish_at=publish_at)

    if not os.path.isabs(video_path):
        video_path = str(Path.cwd() / video_path)

    if not os.path.exists(video_path):
        if job_id:
            set_job_status(job_id, 'failed', error='Video file not found for upload')
        return jsonify({"error": "video_not_found", "message": f"Video not found: {video_path}"}), 400

    snippet = {
        "title": title,
        "description": description,
        "categoryId": category_id
    }
    tag_list = [tag.strip() for tag in tags.split(",") if tag.strip()]
    if tag_list:
        snippet["tags"] = tag_list

    status_body = {"privacyStatus": privacy_status}
    if publish_at:
        status_body["publishAt"] = publish_at
    status_body["selfDeclaredMadeForKids"] = (audience == 'kids')

    try:
        media = MediaFileUpload(video_path, chunksize=1024*1024, resumable=True)
        upload_request = youtube.videos().insert(
            part="snippet,status",
            body={"snippet": snippet, "status": status_body},
            media_body=media
        )

        response = None
        while response is None:
            status, response = upload_request.next_chunk()
            if status:
                progress_pct = int(status.progress() * 100)
                print(f"[YOUTUBE] Upload progress: {progress_pct}%")

        video_id = response.get("id")
        if not video_id:
            raise Exception("YouTube upload did not return a video ID")

        video_url = f"https://youtu.be/{video_id}"

        thumbnail_file = request.files.get("thumbnail")
        if thumbnail_file:
            thumb_path = OUTPUT_DIR / "jobs" / f"{job_id}_thumb{Path(thumbnail_file.filename).suffix}"
            thumb_path.parent.mkdir(parents=True, exist_ok=True)
            thumbnail_file.save(str(thumb_path))
            thumb_media = MediaFileUpload(str(thumb_path), mimetype=thumbnail_file.mimetype or 'image/jpeg')
            youtube.thumbnails().set(videoId=video_id, media_body=thumb_media).execute()
            try:
                thumb_path.unlink(missing_ok=True)
            except Exception:
                pass

        if playlist_id:
            try:
                youtube.playlistItems().insert(
                    part="snippet",
                    body={
                        "snippet": {
                            "playlistId": playlist_id,
                            "resourceId": {
                                "kind": "youtube#video",
                                "videoId": video_id
                            }
                        }
                    }
                ).execute()
            except Exception as exc:
                print(f"[WARNING] Playlist attachment failed: {exc}")

        if job_id:
            set_job_status(job_id, 'uploaded')
            set_job(job_id, youtube_video_id=video_id, youtube_video_url=video_url,
                    privacy_status=privacy_status, playlist_id=playlist_id,
                    youtube_upload_finished=time.time())
            save_jobs_state()

        return jsonify({"success": True, "video_id": video_id, "video_url": video_url})

    except Exception as exc:
        print(f"[ERROR] YouTube upload failed: {exc}")
        traceback.print_exc()
        if job_id:
            set_job_status(job_id, 'failed', error=str(exc))
        return jsonify({"error": "youtube_upload_failed", "message": str(exc)}), 500

# ── A21: OAuth Token Auto-Refresh Helper ──
def get_youtube_client():
    """Build YouTube client with auto-refresh, never force re-login."""
    creds_data = session.get("credentials")
    if not creds_data:
        return None
    try:
        from google.auth.transport.requests import Request
        credentials = Credentials(
            token=creds_data.get("token"),
            refresh_token=creds_data.get("refresh_token"),
            token_uri=creds_data.get("token_uri"),
            client_id=creds_data.get("client_id"),
            client_secret=creds_data.get("client_secret"),
            scopes=creds_data.get("scopes")
        )
        if credentials.expired and credentials.refresh_token:
            credentials.refresh(Request())
            session["credentials"]["token"] = credentials.token
            session.modified = True
            print("[INFO] OAuth token refreshed successfully")
        return build("youtube", "v3", credentials=credentials)
    except Exception as e:
        print(f"[WARNING] OAuth refresh failed: {e}")
        return None

# ── Static file serving ──
@app.route("/static/<path:filename>")
def serve_static(filename):
    """Serve static files (JS, CSS)."""
    try:
        file_path = Path("static") / filename
        if not file_path.exists():
            return jsonify({"error": "File not found"}), 404
        return send_file(str(file_path))
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ══════════════════════════════════════════════════════════════
# GEMINI AI INTEGRATION - Smart Metadata Generation
# ══════════════════════════════════════════════════════════════

# Initialize Gemini on startup (fails gracefully if key missing)
try:
    from ai.gemini_assistant import init_gemini, generate_video_metadata, get_gemini_status
    GEMINI_AVAILABLE = init_gemini()
except Exception as e:
    print(f"[Gemini] Failed to initialize: {e}")
    GEMINI_AVAILABLE = False
    def generate_video_metadata(*args, **kwargs):
        return None
    def get_gemini_status():
        return False

@app.route("/api/ai/generate_metadata", methods=["POST"])
def ai_generate_metadata():
    """
    Generate YouTube metadata for a video using Gemini AI.
    
    Request body:
    {
        "script": "video script/description",
        "job_id": "optional job ID for status tracking"
    }
    
    Returns: {title, description, hashtags, tags, category, etc.}
    """
    if not GEMINI_AVAILABLE:
        return jsonify({
            "error": "gemini_unavailable",
            "message": "AI metadata generation is not available",
            "metadata": None
        }), 503
    
    try:
        data = request.get_json() or {}
        script = data.get("script", "").strip()
        job_id = data.get("job_id", "").strip()
        
        if not script:
            return jsonify({"error": "missing_script", "message": "script is required"}), 400
        
        # Get channel data from session
        creds_data = session.get("credentials")
        if not creds_data:
            return jsonify({
                "error": "no_channel",
                "message": "YouTube account not connected",
                "metadata": None
            }), 401
        
        # Build credentials and get channel info
        credentials = Credentials(
            token=creds_data.get("token"),
            refresh_token=creds_data.get("refresh_token"),
            token_uri=creds_data.get("token_uri"),
            client_id=creds_data.get("client_id"),
            client_secret=creds_data.get("client_secret"),
            scopes=creds_data.get("scopes")
        )
        youtube = build("youtube", "v3", credentials=credentials)
        
        # Get channel data
        channel_resp = youtube.channels().list(part="snippet,statistics", mine=True).execute()
        channel_items = channel_resp.get("items", [])
        if not channel_items:
            return jsonify({"error": "no_channel", "message": "Could not fetch channel"}), 401
        
        channel = channel_items[0]
        
        # Get recent videos for context
        uploads_resp = youtube.channels().list(part="contentDetails", mine=True).execute()
        uploads_items = uploads_resp.get("items", [])
        recent_videos = []
        if uploads_items:
            uploads_id = uploads_items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
            videos_resp = youtube.playlistItems().list(
                playlistId=uploads_id,
                part="snippet",
                maxResults=5,
                order="date"
            ).execute()
            recent_videos = videos_resp.get("items", [])
        
        # Build channel data
        channel_data = {
            "niche": "shorts",  # Default, could be refined from channel profile
            "name": channel["snippet"]["title"],
            "subs": int(channel["statistics"].get("subscriberCount", 0)),
            "videos": int(channel["statistics"].get("videoCount", 0))
        }
        
        # Placeholder for trending topics (would come from web_ui.html's channel_niche_profile)
        trending_topics = []
        
        # Generate metadata
        metadata = generate_video_metadata(
            script=script,
            channel_data=channel_data,
            trending_topics=trending_topics,
            recent_videos=recent_videos
        )
        
        if not metadata:
            return jsonify({
                "error": "generation_failed",
                "message": "Failed to generate metadata. Please try again.",
                "metadata": None
            }), 500
        
        return jsonify({
            "success": True,
            "metadata": metadata,
            "job_id": job_id
        }), 200
        
    except Exception as e:
        print(f"[Gemini Route] Error: {e}")
        traceback.print_exc()
        return jsonify({
            "error": "internal_error",
            "message": str(e),
            "metadata": None
        }), 500

@app.route("/api/ai/status", methods=["GET"])
def ai_status():
    """Check if Gemini AI is available."""
    return jsonify({
        "gemini_available": GEMINI_AVAILABLE,
        "model": "gemini-1.5-flash" if GEMINI_AVAILABLE else None
    }), 200

# ── A7: Startup Summary Log ──
if __name__ == "__main__":
    print("═══════════════════════════════════════")
    print("  RIYA STUDIO — Queue System v2.0")
    print("═══════════════════════════════════════")
    print(f"  Persistence: enabled (jobs_state.json)")
    print(f"  MAX_CONCURRENT_JOBS: {MAX_CONCURRENT_JOBS}")
    print(f"  FFmpeg: {'available at ' + str(_ffmpeg_path) if FFMPEG_AVAILABLE else 'NOT FOUND'}")
    print(f"  ffprobe: {'available at ' + str(_ffprobe_path) if FFMPEG_AVAILABLE else 'NOT FOUND'}")
    print(f"  Telegram: {'enabled (bot: @' + _telegram_bot_name + ')' if TELEGRAM_ENABLED else 'disabled'}")
    print(f"  Recovered jobs: {len(JOBS)} ({_recovered_count} interrupted)")
    print("═══════════════════════════════════════")
    print(f"  🌐 Web UI: http://localhost:5000")
    print(f"  📡 API:    http://localhost:5000/api/*")
    print("═══════════════════════════════════════")
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)