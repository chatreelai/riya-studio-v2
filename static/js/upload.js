/* ══════════════════════════════════════
   RIYA STUDIO — Upload & AI Metadata
   YouTube upload modal, AI fill, drafts.
   Depends on: utils.js, app.js, queue.js
   ══════════════════════════════════════ */

function openQueuePreview(jobId){
  const job=window.activeJobs[jobId];
  if(job&&(job.video_url||job.videoUrl)&&['done','ready','uploaded','published'].includes(job.status)){
    launchVideoPreview(job.video_url||job.videoUrl);
  }
}

let ytModalJobId = null;
let ytPlaylists = [];
let ytCategories = [];

function openUploadModal(jobId){
  const job = window.activeJobs?.[jobId];
  if(!job) return;
  ytModalJobId = jobId;
  loadUploadSettings();
  if(job.title){document.getElementById('yt-title').value = job.title;} else {document.getElementById('yt-title').value = 'Untitled Video';}
  document.getElementById('yt-description').value = `Generated with Riya Studio.\n\n${job.title || ''}`;
  document.getElementById('yt-tags').value = '';
  document.getElementById('yt-playlist').innerHTML = '<option value="">None</option>';
  document.getElementById('yt-category').innerHTML = '<option value="22">People & Blogs</option>';
  document.getElementById('yt-publish-at').value = '';
  document.getElementById('yt-publish-at-row').style.display = 'none';
  setAudience('not_kids');
  setUploadProgress(0, 'Ready to upload');
  document.getElementById('yt-thumbnail').value = '';
  document.getElementById('yt-modal-bg').classList.add('open');
  fetchYoutubePlaylists();
  fetchYoutubeCategories();
  const settings = getUploadSettings();
  document.getElementById('yt-visibility').value = settings.defaultVisibility || 'private';
  document.getElementById('yt-default-visibility').value = settings.defaultVisibility || 'private';
  document.getElementById('yt-upload-mode').value = settings.uploadMode || 'manual';
  document.getElementById('yt-auto-schedule').checked = settings.autoSchedule;
  document.getElementById('yt-auto-time').checked = settings.bestUploadTime;
  document.getElementById('yt-auto-thumbnails').checked = settings.autoThumbnails;
  document.getElementById('yt-auto-tags').checked = settings.autoTags;
  document.getElementById('yt-auto-playlist').checked = settings.autoPlaylist;

  const draft = loadYoutubeDraft(jobId);
  if (draft) {
    restoreUploadDraft(jobId);
  }

  const DEV_MODE = true;
  if(settings.uploadMode === 'fully' && !DEV_MODE){
    fillAIMetadata().then(() => submitYoutubeUpload());
  }
}

function closeYoutubeModal(e){
  if(e && e.target !== document.getElementById('yt-modal-bg')) return;
  document.getElementById('yt-modal-bg').classList.remove('open');
}

function toggleScheduleField(){
  const checked = document.getElementById('yt-schedule-toggle').checked;
  document.getElementById('yt-publish-at-row').style.display = checked ? 'block' : 'none';
  saveUploadSettings();
}

function setAudience(value){
  document.getElementById('yt-audience-not_kids').classList.toggle('on', value==='not_kids');
  document.getElementById('yt-audience-kids').classList.toggle('on', value==='kids');
  document.getElementById('yt-audience-not_kids').dataset.value = 'not_kids';
  document.getElementById('yt-audience-kids').dataset.value = 'kids';
  document.getElementById('yt-audience-not_kids').setAttribute('data-selected', value==='not_kids');
  document.getElementById('yt-audience-kids').setAttribute('data-selected', value==='kids');
}

function getUploadSettings(){
  return {
    uploadMode: localStorage.getItem('ryia_upload_mode') || 'manual',
    defaultVisibility: localStorage.getItem('ryia_default_visibility') || 'private',
    autoSchedule: localStorage.getItem('ryia_auto_schedule') === 'true',
    bestUploadTime: localStorage.getItem('ryia_best_upload_time') === 'true',
    autoThumbnails: localStorage.getItem('ryia_auto_thumbnails') === 'true',
    autoTags: localStorage.getItem('ryia_auto_tags') === 'true',
    autoPlaylist: localStorage.getItem('ryia_auto_playlist') === 'true'
  };
}

function saveUploadSettings(){
  localStorage.setItem('ryia_upload_mode', document.getElementById('yt-upload-mode').value);
  localStorage.setItem('ryia_default_visibility', document.getElementById('yt-default-visibility').value);
  localStorage.setItem('ryia_auto_schedule', document.getElementById('yt-auto-schedule').checked);
  localStorage.setItem('ryia_best_upload_time', document.getElementById('yt-auto-time').checked);
  localStorage.setItem('ryia_auto_thumbnails', document.getElementById('yt-auto-thumbnails').checked);
  localStorage.setItem('ryia_auto_tags', document.getElementById('yt-auto-tags').checked);
  localStorage.setItem('ryia_auto_playlist', document.getElementById('yt-auto-playlist').checked);
}

async function fetchYoutubePlaylists(){
  try{
    const res = await fetch('/api/youtube/playlists');
    const data = await res.json();
    if(!res.ok||data.error){return;}
    ytPlaylists = data.playlists || [];
    const select = document.getElementById('yt-playlist');
    select.innerHTML = '<option value="">None</option>' + ytPlaylists.map(p=>`<option value="${p.id}">${escapeHtml(p.title)}</option>`).join('');
    const settings = getUploadSettings();
    if(settings.autoPlaylist && ytPlaylists.length){select.value = ytPlaylists[0].id;}
  }catch(err){console.error('Playlist load failed',err);}
}

async function fetchYoutubeCategories(){
  try{
    const res = await fetch('/api/youtube/categories');
    const data = await res.json();
    if(!res.ok||data.error){return;}
    ytCategories = data.categories || [];
    const select = document.getElementById('yt-category');
    select.innerHTML = (ytCategories.map(c=>`<option value="${c.id}">${escapeHtml(c.title)}</option>`).join(''));
  }catch(err){console.error('Category load failed',err);}
}

async function fillAIMetadata(){
  const job = window.activeJobs?.[ytModalJobId];
  if(!job){
    showToast('No job selected', '', 'error');
    return;
  }
  const script = job.script || ((job.title||'').toString());
  if(!script.trim()){
    showToast('Script is empty', '', 'error');
    return;
  }
  
  // Show loading state
  const btn = document.getElementById('ai-fill-btn');
  if(!btn) return;
  const originalText = btn.textContent;
  btn.disabled = true;
  btn.textContent = 'AI Generating...';
  let aiUnavailableToastShown = false;
  const showAIUnavailable = () => {
    if(aiUnavailableToastShown) return;
    aiUnavailableToastShown = true;
    showToast('AI metadata unavailable', '', 'error');
  };
  
  try{
    // Call Gemini API
    const res = await fetch('/api/ai/generate_metadata', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({script, job_id: ytModalJobId})
    });
    
    if(!res.ok){
      const error = await res.json().catch(()=>({}));
      const aiErrorText = `${error.error||''} ${error.message||''}`.toLowerCase();
      if(aiErrorText.includes('gemini') || aiErrorText.includes('metadata') || aiErrorText.includes('ai')){
        showAIUnavailable();
      }
      return;
    }
    
    const data = await res.json();
    if(!data.success || !data.metadata){
      const aiErrorText = `${data.error||''} ${data.message||''}`.toLowerCase();
      if(aiErrorText.includes('gemini') || aiErrorText.includes('metadata') || aiErrorText.includes('ai')){
        showAIUnavailable();
      }
      return;
    }
    
    // Fill fields with AI metadata
    const meta = {
      title: data.metadata.title||'',
      description: data.metadata.description||'',
      tags: Array.isArray(data.metadata.tags) ? data.metadata.tags : (data.metadata.tags?.split(',') || []),
      hashtags: Array.isArray(data.metadata.hashtags) ? data.metadata.hashtags : (data.metadata.hashtags?.split(',') || []),
      categoryId: data.metadata.category_id || ('22'),
      thumbnail_text: data.metadata.thumbnail_text||'',
      bestUploadTimeEst: data.metadata.best_upload_time_est||'',
      bestUploadDay: data.metadata.best_upload_day||'',
      detectedNiche: data.metadata.detected_niche||'',
      viralScore: data.metadata.viral_score||'N/A',
      hookStrategy: data.metadata.hook_strategy||''
    };
    fillMetadataFields(meta);
    showToast('✨ Metadata generated', `${meta.detectedNiche || 'shorts'} • Viral score: ${meta.viralScore}`, 'success');
    
  }catch(e){
    console.error('AI metadata error:', e);
    showAIUnavailable();
  }finally{
    btn.disabled = false;
    btn.textContent = originalText;
  }
}

function fillMetadataFields(meta){
  if(meta.title) document.getElementById('yt-title').value = meta.title;
  if(meta.description) document.getElementById('yt-description').value = meta.description;
  if((meta.tags && meta.tags.length) || (meta.hashtags && meta.hashtags.length)){
    document.getElementById('yt-tags').value = [...(meta.tags||[]), ...(meta.hashtags||[])].join(', ');
  }
  if(meta.categoryId){
    try{document.getElementById('yt-category').value = meta.categoryId;}catch(e){}
  }
  if(meta.thumbnail_text && document.getElementById('yt-thumbnail-text')){
    document.getElementById('yt-thumbnail-text').value = meta.thumbnail_text;
  }
  if(meta.bestUploadTimeEst){
    const publishAt = nextUSUploadDateTime(meta.bestUploadDay, meta.bestUploadTimeEst);
    if(publishAt){
      document.getElementById('yt-publish-at').value = publishAt;
      document.getElementById('yt-schedule-toggle').checked = true;
      toggleScheduleField();
    }
    setUploadProgress(
      0,
      `AI: ${meta.detectedNiche || 'shorts'} • Score ${meta.viralScore || 'N/A'}`
    );
  }
  if(meta.bestUploadTime){
    document.getElementById('yt-publish-at').value = meta.bestUploadTime;
    document.getElementById('yt-schedule-toggle').checked = true;
    toggleScheduleField();
  }
}

function nextUSUploadDateTime(dayName, timeEst){
  if(!timeEst) return '';
  const days = ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'];
  const targetDay = days.findIndex(d => d.toLowerCase() === (dayName||'').toLowerCase());
  const match = timeEst.match(/(\d{1,2})(?::(\d{2}))?\s*(AM|PM)/i);
  if(!match) return '';
  let hours = parseInt(match[1],10);
  const minutes = parseInt(match[2]||'0',10);
  const meridiem = match[3].toUpperCase();
  if(meridiem === 'PM' && hours < 12) hours += 12;
  if(meridiem === 'AM' && hours === 12) hours = 0;
  const now = new Date();
  const date = new Date(now);
  const dayOffset = targetDay >= 0 ? (targetDay - now.getDay() + 7) % 7 : 0;
  date.setDate(now.getDate() + dayOffset);
  date.setHours(hours, minutes, 0, 0);
  if(date <= now) date.setDate(date.getDate() + 7);
  return `${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,'0')}-${String(date.getDate()).padStart(2,'0')}T${String(date.getHours()).padStart(2,'0')}:${String(date.getMinutes()).padStart(2,'0')}`;
}

function generateAIMetadata(script){
  const text = (script||'').trim();
  const lines = text.split(/\r?\n/).filter(Boolean);
  const title = lines[0] ? lines[0].slice(0,75) : 'Riya Studio Chat Video';
  const body = lines.join(' ');
  const description = `Watch this AI-generated chat video created with Riya Studio.\n\n${body.slice(0,280)}\n\nGenerated automatically with the Riya chat video engine.`;
  const words = body.toLowerCase().match(/\b[a-z0-9]{4,}\b/g)||[];
  const freq = {};
  for(const w of words){freq[w] = (freq[w]||0)+1;}
  const tags = Object.keys(freq).sort((a,b)=>freq[b]-freq[a]).slice(0,12);
  const hashtags = tags.slice(0,5).map(t=>`#${t.replace(/[^a-z0-9]/gi,'')}`);
  const categoryId = text.match(/gameplay|game|video game/) ? '20' : text.match(/story|drama|chat|daily/) ? '22' : '22';
  const now = new Date();
  now.setMinutes(0,0,0);
  if(now.getHours() >= 20){ now.setDate(now.getDate()+1); now.setHours(8); }
  else if(now.getHours() >= 12){ now.setHours(18); }
  else { now.setHours(12); }
  const bestUploadTime = now.toISOString().slice(0,16);
  return {title, description, tags, hashtags, categoryId, bestUploadTime};
}

function setUploadProgress(percent, status){
  document.getElementById('yt-upload-progress').style.width = `${percent}%`;
  document.getElementById('yt-upload-status').textContent = status;
}

function saveYoutubeDraft(){
  const draft = {
    title: document.getElementById('yt-title').value,
    description: document.getElementById('yt-description').value,
    tags: document.getElementById('yt-tags').value,
    playlist: document.getElementById('yt-playlist').value,
    category: document.getElementById('yt-category').value,
    visibility: document.getElementById('yt-visibility').value,
    publishAt: document.getElementById('yt-publish-at').value,
    audience: document.getElementById('yt-audience-kids').classList.contains('on') ? 'kids' : 'not_kids'
  };
  localStorage.setItem(`ryia_upload_draft_${ytModalJobId}`, JSON.stringify(draft));
  showToast('Upload Draft Saved', 'Your upload draft is stored locally', 'success', 3000);
}

function loadYoutubeDraft(jobId){
  const raw = localStorage.getItem(`ryia_upload_draft_${jobId}`);
  if(!raw) return null;
  try{return JSON.parse(raw);}catch{return null;}
}

function submitYoutubeUpload(){
  const jobId = ytModalJobId;
  if(!jobId) return;
  const formData = new FormData();
  formData.append('job_id', jobId);
  formData.append('video_path', `output/jobs/${jobId}.mp4`);
  formData.append('title', document.getElementById('yt-title').value);
  formData.append('description', document.getElementById('yt-description').value);
  formData.append('tags', document.getElementById('yt-tags').value);
  formData.append('privacy_status', document.getElementById('yt-visibility').value);
  formData.append('category_id', document.getElementById('yt-category').value);
  formData.append('audience', document.getElementById('yt-audience-kids').classList.contains('on') ? 'kids' : 'not_kids');
  if(document.getElementById('yt-schedule-toggle').checked){
    formData.append('publish_at', document.getElementById('yt-publish-at').value);
  }
  const playlistValue = document.getElementById('yt-playlist').value;
  if(playlistValue) formData.append('playlist_id', playlistValue);
  const thumb = document.getElementById('yt-thumbnail').files[0];
  if(thumb) formData.append('thumbnail', thumb);

  setUploadProgress(0, 'Uploading video...');
  const xhr = new XMLHttpRequest();
  xhr.open('POST', '/api/youtube/upload');
  xhr.upload.onprogress = function(e){
    if(e.lengthComputable){
      setUploadProgress(Math.round((e.loaded/e.total)*47), `Uploading video... ${Math.round((e.loaded/e.total)*100)}%`);
    }
  };
  xhr.onload = function(){
    if(xhr.status === 200){
      const data = JSON.parse(xhr.responseText);
      if(data.success){
        setUploadProgress(100, 'Upload complete ✓');
        if(window.activeJobs?.[jobId]){
          window.activeJobs[jobId].status = 'uploaded';
          window.activeJobs[jobId].youtube_video_url = data.video_url;
          renderQueue();
        }
        showToast('Upload Complete', 'Your video was uploaded to YouTube', 'success', 4000);
        closeYoutubeModal();
      } else {
        setUploadProgress(0, 'Upload failed');
        showToast('Upload Failed', data.message || 'Try again', 'error', 5000);
      }
    } else {
      setUploadProgress(0, 'Upload failed');
      showToast('Upload Error', xhr.responseText || 'Server error', 'error', 5000);
    }
  };
  xhr.onerror = function(){
    setUploadProgress(0, 'Upload failed');
    showToast('Upload Error', 'Network error during upload', 'error', 5000);
  };
  xhr.send(formData);
}

function loadUploadSettings(){
  const settings = getUploadSettings();
  document.getElementById('yt-visibility').value = settings.defaultVisibility || 'private';
  document.getElementById('yt-default-visibility').value = settings.defaultVisibility || 'private';
  document.getElementById('yt-upload-mode').value = settings.uploadMode || 'manual';
  document.getElementById('yt-auto-schedule').checked = settings.autoSchedule;
  document.getElementById('yt-auto-time').checked = settings.bestUploadTime;
  document.getElementById('yt-auto-thumbnails').checked = settings.autoThumbnails;
  document.getElementById('yt-auto-tags').checked = settings.autoTags;
  document.getElementById('yt-auto-playlist').checked = settings.autoPlaylist;
}

function restoreUploadDraft(jobId){
  const draft = loadYoutubeDraft(jobId);
  if(!draft) return;
  document.getElementById('yt-title').value = draft.title || document.getElementById('yt-title').value;
  document.getElementById('yt-description').value = draft.description || document.getElementById('yt-description').value;
  document.getElementById('yt-tags').value = draft.tags || document.getElementById('yt-tags').value;
  document.getElementById('yt-visibility').value = draft.visibility || document.getElementById('yt-visibility').value;
  document.getElementById('yt-default-visibility').value = draft.visibility || document.getElementById('yt-default-visibility').value;
  document.getElementById('yt-playlist').value = draft.playlist || document.getElementById('yt-playlist').value;
  document.getElementById('yt-category').value = draft.category || document.getElementById('yt-category').value;
  const publishAt = draft.publishAt || document.getElementById('yt-publish-at').value;
  document.getElementById('yt-publish-at').value = publishAt;
  if (publishAt) {
    document.getElementById('yt-schedule-toggle').checked = true;
    toggleScheduleField();
  }
  if(draft.audience === 'kids') { setAudience('kids'); } else { setAudience('not_kids'); }
}

function addJobToQueue(jobId,title){
  if(!window.activeJobs) window.activeJobs={};
  window.activeJobs[jobId]={id:jobId,title:title||'Untitled Video',status:'queued',progress:0,retry_count:0,queue_position:null,created_at:new Date().toISOString()};
  if(typeof renderQueue==='function') renderQueue();
  if(typeof startPolling==='function') startPolling();
}

function showToast(title,msg='',type='info',duration=4000){
  const container=document.getElementById('toast-container');
  if(!container)return;
  const toast=document.createElement('div');
  toast.className=`toast toast-${type}`;
  const icons={success:'✓',error:'✕',info:'ⓘ',warning:'⚠'};
  toast.innerHTML=`<div class="toast-icon">${icons[type]||'ⓘ'}</div><div class="toast-content"><div class="toast-title">${title}</div>${msg?`<div class="toast-msg">${msg}</div>`:''}</div>`;
  container.appendChild(toast);
  if(duration>0){setTimeout(()=>{toast.classList.add('removing');setTimeout(()=>toast.remove(),250)},duration);}
  return toast;
}

function escapeHtml(text){const div=document.createElement('div');div.textContent=text;return div.innerHTML;}

