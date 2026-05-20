/* ══════════════════════════════════════
   RIYA STUDIO — AI Auto Clipper
   Heatmap scan, segment selection, clip generation.
   Depends on: utils.js, app.js, queue.js
   ══════════════════════════════════════ */

let clipperScanning = false;
let clipperSegments = [];
let clipperVideoInfo = null;

async function scanClipperVideo() {
  const input = document.getElementById('clipper-url');
  const url = (input ? input.value : '').trim();
  if (!url) { showToast('Enter URL', 'Paste a YouTube video link first', 'warning'); return; }

  clipperScanning = true;
  const btn = document.getElementById('clipper-scan-btn');
  const resultBox = document.getElementById('clipper-results');
  if (btn) { btn.disabled = true; btn.textContent = 'Scanning…'; }
  if (resultBox) resultBox.innerHTML = '<div style="text-align:center;padding:20px;color:var(--t2)">Scanning heatmap data…</div>';

  try {
    const res = await fetch('/api/clipper/scan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url })
    });
    const data = await res.json();

    if (data.error) {
      showToast('Scan Failed', data.error, 'error');
      if (resultBox) resultBox.innerHTML = '';
      return;
    }

    clipperVideoInfo = data.video;
    clipperSegments = data.segments || [];
    renderClipperResults();

  } catch (e) {
    showToast('Network Error', e.message, 'error');
  } finally {
    clipperScanning = false;
    if (btn) { btn.disabled = false; btn.textContent = 'Scan Heatmap ✂️'; }
  }
}

function renderClipperResults() {
  const box = document.getElementById('clipper-results');
  if (!box) return;

  if (!clipperVideoInfo && !clipperSegments.length) {
    box.innerHTML = '';
    return;
  }

  let html = '';

  // Video info card
  if (clipperVideoInfo) {
    const v = clipperVideoInfo;
    const dur = v.duration ? `${Math.floor(v.duration/60)}:${String(v.duration%60).padStart(2,'0')}` : '—';
    html += `<div class="clipper-video-card">
      <img src="${v.thumbnail || ''}" class="clipper-thumb" onerror="this.style.display='none'">
      <div class="clipper-video-meta">
        <div class="clipper-video-title">${escapeHtml(v.title || 'Unknown')}</div>
        <div class="clipper-video-detail">${escapeHtml(v.channel || '')} · ${dur} · ${fmt(v.view_count || 0)} views</div>
      </div>
    </div>`;
  }

  // Segments
  if (clipperSegments.length) {
    html += `<div class="clipper-seg-header">
      <span>${clipperSegments.length} viral segments found</span>
      <button class="clip-tag on" onclick="selectAllSegments(true)">Select All</button>
      <button class="clip-tag" onclick="selectAllSegments(false)">Deselect</button>
    </div>`;
    html += '<div class="clipper-seg-list">';
    clipperSegments.forEach((seg, i) => {
      const startStr = fmtTime(seg.start);
      const endStr = fmtTime(seg.end);
      const pct = Math.round(seg.score * 100);
      const heat = pct > 80 ? 'hot' : pct > 60 ? 'warm' : 'mild';
      html += `<label class="clipper-seg ${heat}" data-idx="${i}">
        <input type="checkbox" checked class="clipper-seg-check" value="${i}">
        <span class="clipper-seg-time">${startStr} → ${endStr}</span>
        <span class="clipper-seg-score">${pct}%</span>
        <span class="clipper-seg-dur">${seg.duration.toFixed(0)}s</span>
      </label>`;
    });
    html += '</div>';

    // Settings row
    html += `<div class="clipper-settings">
      <div class="clipper-setting">
        <label>Crop</label>
        <select id="clipper-crop">
          <option value="default" selected>Center Crop</option>
          <option value="split_left">Split Left (facecam)</option>
          <option value="split_right">Split Right (facecam)</option>
        </select>
      </div>
      <div class="clipper-setting">
        <label>Subtitles</label>
        <select id="clipper-subtitle">
          <option value="" selected>Off</option>
          <option value="en">English</option>
          <option value="hi">Hindi</option>
          <option value="auto">Auto</option>
        </select>
      </div>
      <div class="clipper-setting">
        <label>Max Clips</label>
        <select id="clipper-max">
          <option value="3">3</option>
          <option value="5" selected>5</option>
          <option value="10">10</option>
        </select>
      </div>
    </div>`;

    html += `<button class="btn clipper-go-btn" onclick="startClipping()">
      <span>✂️ Create Selected Clips</span>
    </button>`;
  } else if (clipperVideoInfo) {
    html += '<div style="text-align:center;padding:16px;color:var(--t2)">No heatmap data found. This video may not have enough views yet.</div>';
  }

  box.innerHTML = html;
}

function selectAllSegments(state) {
  document.querySelectorAll('.clipper-seg-check').forEach(cb => cb.checked = state);
}

function fmtTime(seconds) {
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m}:${String(s).padStart(2, '0')}`;
}

async function startClipping() {
  const input = document.getElementById('clipper-url');
  const url = (input ? input.value : '').trim();
  if (!url) return;

  // Get selected segments
  const checks = document.querySelectorAll('.clipper-seg-check:checked');
  const selectedIndices = Array.from(checks).map(cb => parseInt(cb.value));
  const selectedSegments = selectedIndices.map(i => clipperSegments[i]).filter(Boolean);

  if (!selectedSegments.length) {
    showToast('No Segments', 'Select at least one segment to clip', 'warning');
    return;
  }

  const cropEl = document.getElementById('clipper-crop');
  const subEl = document.getElementById('clipper-subtitle');
  const maxEl = document.getElementById('clipper-max');

  const crop_mode = cropEl ? cropEl.value : 'default';
  const subtitle_lang = subEl ? (subEl.value || null) : null;
  const max_clips = maxEl ? parseInt(maxEl.value) : 5;

  try {
    const res = await fetch('/api/clipper/clip', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        url,
        segments: selectedSegments,
        crop_mode,
        subtitle_lang,
        max_clips,
      })
    });
    const data = await res.json();

    if (data.error) {
      showToast('Clip Failed', data.error, 'error');
      return;
    }

    showToast('Clipping Started', `Job queued at position ${data.position}`, 'success');

    // The existing queue.js polling will pick this up automatically
    // since it goes through the same /api/jobs endpoint

  } catch (e) {
    showToast('Network Error', e.message, 'error');
  }
}
