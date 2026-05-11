from flask import session, redirect, request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from datetime import date, timedelta
from youtube_api import get_flow
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from datetime import date, timedelta
from flask import Flask, request, jsonify, send_file, render_template_string, Response
from flask_cors import CORS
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


def set_job(job_id, **updates):
    with JOBS_LOCK:
        if job_id in JOBS:
            JOBS[job_id].update(updates)


def public_job(job):
    return {k: v for k, v in job.items() if k != "script"}


def run_generation_job(job_id):
    job = JOBS[job_id]
    set_job(job_id, status="running", started=time.time())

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

    try:
        result = subprocess.run(
            python_cmd + [
                "-m", "engines.chat.main",
                "--theme", job["theme"],
                "--speed", str(job["speed"]),
                "--script-file", str(script_file),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=300,
            cwd=str(Path.cwd()),
            env={**os.environ, "TELEGRAM_ENABLED": "false"},
        )

        if result.returncode != 0:
            set_job(
                job_id,
                status="failed",
                error="Generation failed",
                details=result.stderr,
                stdout=result.stdout,
                finished=time.time(),
            )
            return

        video_file = OUTPUT_DIR / "final.mp4"
        if not video_file.exists():
            set_job(
                job_id,
                status="failed",
                error="Video file not created",
                details=f"Missing output: {video_file}",
                finished=time.time(),
            )
            return

        jobs_dir = OUTPUT_DIR / "jobs"
        jobs_dir.mkdir(parents=True, exist_ok=True)
        job_video = jobs_dir / f"{job_id}.mp4"
        shutil.copy2(video_file, job_video)

        telegram_status = "skipped"
        telegram_error = ""
        if send_video:
            set_job(job_id, telegram_status="sending")
            try:
                telegram_status = "sent" if send_video(str(job_video)) else "failed"
            except Exception as exc:
                telegram_status = "failed"
                telegram_error = str(exc)

        set_job(
            job_id,
            status="done",
            video_url=f"/output/jobs/{job_id}.mp4",
            message="Video generated successfully",
            telegram_status=telegram_status,
            telegram_error=telegram_error,
            finished=time.time(),
        )
    except subprocess.TimeoutExpired:
        set_job(job_id, status="failed", error="Generation timed out", finished=time.time())
    except Exception as e:
        import traceback
        set_job(job_id, status="failed", error=str(e), details=traceback.format_exc(), finished=time.time())
    finally:
        try:
            script_file.unlink(missing_ok=True)
        except Exception:
            pass


def generation_worker():
    global WORKER_RUNNING
    while True:
        with JOBS_LOCK:
            if not JOB_QUEUE:
                WORKER_RUNNING = False
                return
            job_id = JOB_QUEUE.pop(0)
        run_generation_job(job_id)


def enqueue_generation(script, theme, speed):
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
        }
        JOB_QUEUE.append(job_id)
        position = len(JOB_QUEUE)
        should_start = not WORKER_RUNNING
        if should_start:
            WORKER_RUNNING = True

    if should_start:
        threading.Thread(target=generation_worker, daemon=True).start()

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
    """Remove a queued, failed, or completed job."""
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            return jsonify({"error": "Job not found"}), 404
        if job.get("status") == "running":
            return jsonify({"error": "Running jobs cannot be removed"}), 409
        if job_id in JOB_QUEUE:
            JOB_QUEUE.remove(job_id)
        JOBS.pop(job_id, None)

    try:
        (OUTPUT_DIR / "jobs" / f"{job_id}.mp4").unlink(missing_ok=True)
    except Exception:
        pass
    return jsonify({"status": "removed", "job_id": job_id})


@app.route("/api/jobs", methods=["GET"])
def list_jobs():
    """Return current generation jobs."""
    with JOBS_LOCK:
        jobs = []
        for job in JOBS.values():
            jobs.append(public_job(job))
        jobs.sort(key=lambda item: item.get("created", 0), reverse=True)
        return jsonify({"jobs": jobs})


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
        import traceback
        print(f"[ERROR] Unexpected error in analytics: {e}")
        print(traceback.format_exc())
        return jsonify({"error": "unexpected_error", "message": str(e), "traceback": traceback.format_exc()}), 500

if __name__ == "__main__":
    print("""
    ╔════════════════════════════════════════════╗
    ║   RIYA STUDIO - Chat Video Generator       ║
    ║         LOCAL VERSION (OFFLINE)            ║
    ╚════════════════════════════════════════════╝
    
    🌐 Web UI: http://localhost:5000
    📡 API: http://localhost:5000/api/*
    
    💾 Projects: ./projects/
    📁 Output: ./output/
    
    """)
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)