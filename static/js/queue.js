/* ══════════════════════════════════════
   QUEUE SYSTEM — Section B (B1–B13)
   ══════════════════════════════════════ */

// B1: Constants & State
let activeJobs = {};
let pollingActive = false;
let pollingTimeout = null;
const POLL_INTERVAL = 2500;
const FETCH_TIMEOUT = 8000;
const MAX_RETRIES = 3;
const TERMINAL_STATUSES = ['failed', 'cancelled', 'interrupted', 'uploaded', 'published', 'ready', 'done'];
const ACTIVE_JOB_STATUSES = ['running', 'rendering', 'finalizing', 'uploading'];

// B2: Safe Accessor
function getJob(jobId) {
  return activeJobs[jobId] || null;
}

// B3: safeFetch
async function safeFetch(url, options = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), FETCH_TIMEOUT);
  try {
    const res = await fetch(url, { ...options, signal: controller.signal });
    return res;
  } catch (err) {
    if (err.name === 'AbortError') {
      console.warn('[Queue] Fetch timed out:', url);
      return null;
    }
    console.warn('[Queue] Fetch error:', url, err.message);
    return null;
  } finally {
    clearTimeout(timer);
  }
}

// B4: Recursive Safe Polling
async function pollLoop() {
  if (!pollingActive) return;
  await pollQueueJobs();
  pollingTimeout = setTimeout(pollLoop, POLL_INTERVAL);
}

function startPolling() {
  if (pollingActive) return;
  pollingActive = true;
  pollLoop();
}

function stopPolling() {
  pollingActive = false;
  if (pollingTimeout) {
    clearTimeout(pollingTimeout);
    pollingTimeout = null;
  }
}

// B5: pollQueueJobs
async function pollQueueJobs() {
  const jobIds = Object.keys(activeJobs);
  const pollable = jobIds.filter(id => {
    const j = activeJobs[id];
    return j && !TERMINAL_STATUSES.includes(j.status);
  });

  if (pollable.length === 0) {
    stopPolling();
    return;
  }

  for (const jobId of pollable) {
    const res = await safeFetch(`/api/jobs/${jobId}`);
    if (!res) continue;
    if (res.status === 404) {
      // deleted mid-flight
      delete activeJobs[jobId];
      continue;
    }
    let data;
    try { data = await res.json(); } catch { continue; }
    if (data.error) continue;

    const oldStatus = activeJobs[jobId] ? activeJobs[jobId].status : null;
    activeJobs[jobId] = { ...activeJobs[jobId], ...data };

    // Toast notifications on transitions
    if (typeof showToast === 'function') {
        if (data.status === 'running' && oldStatus !== 'running') {
        showToast('Video Processing', 'Generation underway', 'info', 3000);
      }
      if (data.status === 'ready' && oldStatus !== 'ready') {
        showToast('Video Ready!', 'Upload it to YouTube', 'success', 4000);
        if (typeof openUploadModal === 'function') {
          openUploadModal(jobId);
        }
      }
      if (data.status === 'done' && oldStatus !== 'done') {
        showToast('Video Ready!', 'Click Preview to watch', 'success', 4000);
      }
      if (data.status === 'uploading' && oldStatus !== 'uploading') {
        showToast('Upload Started', 'Your video is uploading to YouTube', 'info', 3000);
      }
      if (data.status === 'uploaded' && oldStatus !== 'uploaded') {
        showToast('Upload Complete', 'Video uploaded to YouTube', 'success', 4000);
      }
      if (data.status === 'failed' && oldStatus !== 'failed') {
        showToast('Generation Failed', data.error || 'Unknown error', 'error', 5000);
      }
    }
  }
  renderQueue();
}

function clearStaleHeartbeatCache() {
  const staleKeys = ['worker_last_seen', 'last_worker_heartbeat', 'queue_heartbeat', 'job_heartbeat', 'queue_state'];
  staleKeys.forEach(k => { try { localStorage.removeItem(k); } catch (e) {} });
}

// B6: pollJob — Backward-compat wrapper
function pollJob(jobId) {
  if (!activeJobs[jobId]) {
    activeJobs[jobId] = {
      id: jobId,
      status: 'queued',
      retry_count: 0,
      progress: 0,
      queue_position: null,
      title: 'Untitled Video',
      created_at: new Date().toISOString()
    };
  }
  startPolling();
}

// B7: removeQueueJob
function removeQueueJob(jobId) {
  delete activeJobs[jobId];
  renderQueue();
  // best-effort backend delete
  safeFetch(`/api/jobs/${jobId}`, { method: 'DELETE' });
}

// B8: updateQueueJob
function updateQueueJob(jobId, updates) {
  if (!activeJobs[jobId]) return;
  Object.assign(activeJobs[jobId], updates);
  renderQueue();
}

// B9: restoreQueueFromBackend
async function restoreQueueFromBackend() {
  try {
    clearStaleHeartbeatCache();
    const res = await safeFetch('/api/jobs');
    if (!res) return;
    const data = await res.json();
    const jobs = data.jobs || [];
    activeJobs = {};
    for (const job of jobs) {
      if (TERMINAL_STATUSES.includes(job.status)) {
        job.last_worker_heartbeat = null;
      }
      activeJobs[job.id] = job;
    }
    renderQueue();
    // start polling if any non-terminal
    const hasActive = jobs.some(j => !TERMINAL_STATUSES.includes(j.status));
    if (hasActive) startPolling();
  } catch (err) {
    console.error('[Queue] restoreQueueFromBackend error:', err);
  }
}

// B10: retryJob
async function retryJob(jobId) {
  const job = activeJobs[jobId];
  if (!job) return;
  if ((job.retry_count || 0) >= MAX_RETRIES) return;
  const res = await safeFetch(`/api/jobs/${jobId}/retry`, { method: 'POST' });
  if (res && res.ok) {
    const data = await res.json();
    activeJobs[jobId] = { ...activeJobs[jobId], ...data, status: 'queued' };
    startPolling();
    renderQueue();
  }
}

// B11: resetJob
async function resetJob(jobId) {
  const res = await safeFetch(`/api/jobs/${jobId}/reset`, { method: 'POST' });
  if (res && res.ok) {
    if (activeJobs[jobId]) {
      activeJobs[jobId].retry_count = 0;
    }
    renderQueue();
  }
}

// B12: renderQueue
function renderQueue() {
  const queueList = document.getElementById('video-queue');
  const emptyMsg = document.getElementById('queue-empty-msg');
  if (!queueList) return;

  const jobs = Object.values(activeJobs);
  if (jobs.length === 0) {
    queueList.innerHTML = '';
    if (emptyMsg) emptyMsg.style.display = 'block';
    return;
  }
  if (emptyMsg) emptyMsg.style.display = 'none';

  // Sort: active first, then by created_at desc
  jobs.sort((a, b) => {
    const aTerminal = TERMINAL_STATUSES.includes(a.status) ? 1 : 0;
    const bTerminal = TERMINAL_STATUSES.includes(b.status) ? 1 : 0;
    if (aTerminal !== bTerminal) return aTerminal - bTerminal;
    return (new Date(b.created_at || b.created || 0)) - (new Date(a.created_at || a.created || 0));
  });

  queueList.innerHTML = jobs.map(job => buildQueueCard(job)).join('');
}

function buildQueueCard(job) {
  const id = job.id;
  const title = escapeHtml(job.title || 'Untitled Video');
  const created = job.created_at || job.created;
  const timeLabel = created ? new Date(typeof created === 'number' ? created * 1000 : created).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' }) : '';

  // Status badge
  const statusText = getStatusText(job);
  const badgeClass = `badge-${job.status || 'queued'}`;

  // Interrupted card class
  const cardClass = job.status === 'interrupted' ? 'queue-card queue-card-interrupted' : 'queue-card';

  // Progress bar
  const progressHtml = buildProgressBar(job);

  // Retry info
  const retryHtml = (job.retry_count > 0) ? `<div class="queue-retry-info">Attempt ${job.retry_count}/${MAX_RETRIES}</div>` : '';

  // Heartbeat staleness
  const heartbeatHtml = buildHeartbeatIndicator(job);

  // Action buttons
  const actionsHtml = buildActions(job);

  return `<div class="${cardClass}" id="queue-card-${id}">
    <div class="queue-card-header">
      <div class="queue-card-title">
        <div class="queue-card-name">${title}</div>
        <div class="queue-card-time">${timeLabel}</div>
      </div>
      <span class="queue-status-badge ${badgeClass}">${statusText}</span>
    </div>
    ${retryHtml}
    ${progressHtml}
    ${heartbeatHtml}
    <div class="queue-actions">${actionsHtml}</div>
  </div>`;
}

function getStatusText(job) {
  const s = job.status;
  if (s === 'queued' && job.queue_position) return `Queued (#${job.queue_position})`;
  const map = {
    queued: 'Queued',
    running: '⟳ Processing',
    rendering: '⟳ Rendering',
    finalizing: '⟳ Finalizing',
    ready: '✓ Ready to upload',
    uploading: '⟳ Uploading',
    uploaded: '✓ Uploaded',
    done: '✓ Ready',
    failed: '✕ Failed',
    cancelled: 'Cancelled',
    interrupted: '⚡ Interrupted',
    published: '✓ Published'
  };
  return map[s] || s;
}

function buildProgressBar(job) {
  const p = job.progress;
  if (p === undefined || p === null) return '';
  if (p < 0) {
    return `<div class="queue-progress-track"><div class="queue-progress-fill indeterminate"></div></div>`;
  }
  return `<div class="queue-progress-track"><div class="queue-progress-fill" style="width:${p}%"></div></div>
  <div class="queue-progress-text">${p}%</div>`;
}

function buildHeartbeatIndicator(job) {
  if (!ACTIVE_JOB_STATUSES.includes(job.status)) return '';
  if (!job.last_worker_heartbeat) return '';
  const hasActive = Object.values(activeJobs).some(j => ACTIVE_JOB_STATUSES.includes(j.status));
  if (!hasActive) return '';
  const secondsAgo = (Date.now() - new Date(job.last_worker_heartbeat).getTime()) / 1000;
  if (secondsAgo > 900) {
    return `<div class="queue-heartbeat-danger">🔴 Worker unresponsive (${Math.round(secondsAgo)}s ago). Restart server if this persists.</div>`;
  }
  if (secondsAgo > 60) {
    return `<div class="queue-heartbeat-warning">⚠️ No heartbeat for ${Math.round(secondsAgo)}s. Video may take longer.</div>`;
  }
  return '';
}

function buildActions(job) {
  const id = job.id;
  const s = job.status;
  switch (s) {
    case 'queued':
      return `<button class="queue-action-btn danger" onclick="removeQueueJob('${id}')">Remove</button>`;
    case 'running':
    case 'rendering':
    case 'finalizing':
      return `<button class="queue-action-btn danger" onclick="removeQueueJob('${id}')">Cancel</button>`;
    case 'ready':
      return `<button class="queue-action-btn primary" onclick="openUploadModal('${id}')">Upload</button>
              <button class="queue-action-btn" onclick="openQueuePreview('${id}')">Preview</button>
              <button class="queue-action-btn" onclick="window.open('/output/jobs/${id}.mp4','_blank')">Download</button>`;
    case 'uploading':
      return `<button class="queue-action-btn" disabled>Uploading...</button>`;
    case 'uploaded':
      return `<button class="queue-action-btn primary" onclick="window.open(activeJobs['${id}']?.youtube_video_url || 'https://youtube.com','_blank')">Open on YouTube</button>
              <button class="queue-action-btn" onclick="window.open('/output/jobs/${id}.mp4','_blank')">Download</button>`;
    case 'done':
      return `<button class="queue-action-btn primary" onclick="openQueuePreview('${id}')">Preview</button>
              <button class="queue-action-btn" onclick="window.open('/output/jobs/${id}.mp4','_blank')">Download</button>`;
    case 'failed':
      return buildFailedActions(job);
    case 'cancelled':
      return `<button class="queue-action-btn danger" onclick="removeQueueJob('${id}')">Remove</button>`;
    case 'interrupted':
      return buildInterruptedActions(job);
    case 'published':
      return `<button class="queue-action-btn primary" onclick="window.open('https://youtube.com','_blank')">Open on YouTube</button>`;
    default:
      return `<button class="queue-action-btn danger" onclick="removeQueueJob('${id}')">Remove</button>`;
  }
}

function buildFailedActions(job) {
  const id = job.id;
  const atMax = (job.retry_count || 0) >= MAX_RETRIES;
  if (atMax) {
    return `<button class="queue-action-btn" disabled>Max retries</button>
            <button class="queue-action-btn" onclick="resetJob('${id}')">Reset</button>
            <button class="queue-action-btn danger" onclick="removeQueueJob('${id}')">Remove</button>`;
  }
  return `<button class="queue-action-btn primary" onclick="retryJob('${id}')">Retry</button>
          <button class="queue-action-btn danger" onclick="removeQueueJob('${id}')">Remove</button>`;
}

function buildInterruptedActions(job) {
  const id = job.id;
  const atMax = (job.retry_count || 0) >= MAX_RETRIES;
  if (atMax) {
    return `<button class="queue-action-btn" disabled>Max retries</button>
            <button class="queue-action-btn" onclick="resetJob('${id}')">Reset</button>
            <button class="queue-action-btn danger" onclick="removeQueueJob('${id}')">Remove</button>`;
  }
  return `<button class="queue-action-btn primary" onclick="retryJob('${id}')">Retry</button>
          <button class="queue-action-btn danger" onclick="removeQueueJob('${id}')">Remove</button>`;
}

// escapeHtml - only define if not already global
if (typeof window.escapeHtml !== 'function') {
  window.escapeHtml = function(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  };
}
function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

// B13: Expose Globals
window.pollJob = pollJob;
window.activeJobs = activeJobs;
window.removeQueueJob = removeQueueJob;
window.updateQueueJob = updateQueueJob;
window.retryJob = retryJob;
window.resetJob = resetJob;
window.restoreQueueFromBackend = restoreQueueFromBackend;
window.renderQueue = renderQueue;
window.startPolling = startPolling;
window.stopPolling = stopPolling;
window.getJob = getJob;
