/* ══════════════════════════════════════
   RIYA STUDIO — YouTube Integration
   API key, channels, analytics, video grid.
   Depends on: utils.js, app.js, trending.js
   ══════════════════════════════════════ */

function saveApiKey(){
  const k = document.getElementById('yt-api-key-input').value.trim();
  if(!k){alert('Please enter an API key');return;}
  YT_API_KEY = k;
  localStorage.setItem('yt_api_key', k);
  document.getElementById('api-status').textContent = '✓ Key saved. Testing connection…';
  document.getElementById('api-status').style.color = 'var(--am)';
  testApiKey(k);
}

async function testApiKey(k){
  try{
    const res = await fetch(`https://www.googleapis.com/youtube/v3/videos?part=snippet&chart=mostPopular&maxResults=1&key=${k}`);
    const data = await res.json();
    if(data.error){
      document.getElementById('api-status').textContent = '✗ '+data.error.message;
      document.getElementById('api-status').style.color = 'var(--r)';
    } else {
      document.getElementById('api-status').textContent = '✓ Connected! API key works.';
      document.getElementById('api-status').style.color = 'var(--g)';
    }
  }catch(e){
    document.getElementById('api-status').textContent = '✗ Network error — check key and try again.';
    document.getElementById('api-status').style.color = 'var(--r)';
  }
}

// ══════════════════════════════════════
// CHANNEL MANAGEMENT
// ══════════════════════════════════════
function saveChannels(){localStorage.setItem('yt_channels', JSON.stringify(channels));}

async function fetchChannelInfo(channelId){
  if(!YT_API_KEY) throw new Error('No API key saved — go to API Settings first');
  const url = `https://www.googleapis.com/youtube/v3/channels?part=snippet,statistics&id=${channelId}&key=${YT_API_KEY}`;
  const res = await fetch(url);
  const data = await res.json();
  if(data.error) throw new Error(data.error.message);
  if(!data.items || data.items.length===0) throw new Error('Channel not found. Check the channel ID.');
  const ch = data.items[0];
  return {
    id: channelId,
    name: ch.snippet.title,
    thumb: ch.snippet.thumbnails?.default?.url || '',
    subs: ch.statistics.subscriberCount || '0',
    views: ch.statistics.viewCount || '0',
    videos: ch.statistics.videoCount || '0',
    customUrl: ch.snippet.customUrl || ''
  };
}

async function addChannel(){
  const id = document.getElementById('new-ch-id').value.trim();
  if(!id){alert('Enter a channel ID');return;}
  await addChannelById(id);
  document.getElementById('new-ch-id').value = '';
  document.getElementById('add-ch-form').style.display = 'none';
}

async function addChannelFromSettings(){
  const id = document.getElementById('settings-new-ch-id').value.trim();
  const nick = document.getElementById('settings-new-ch-name').value.trim();
  if(!id){alert('Enter a channel ID');return;}
  const statusEl = document.getElementById('settings-ch-status');
  statusEl.textContent = 'Fetching channel info…';
  statusEl.style.color = 'var(--am)';
  try{
    const info = await fetchChannelInfo(id);
    if(nick) info.name = nick + ' — ' + info.name;
    if(channels.find(c=>c.id===id)){statusEl.textContent='Channel already added.';return;}
    channels.push(info);
    saveChannels();
    if(!activeChannelId){activeChannelId=id;localStorage.setItem('yt_active_channel',id);}
    statusEl.textContent = '✓ Added: '+info.name;
    statusEl.style.color = 'var(--g)';
    document.getElementById('settings-new-ch-id').value='';
    document.getElementById('settings-new-ch-name').value='';
    renderSettingsChannelList();
    renderChannelPills();
    renderChannelModal();
    updateTopbarKpis();
  }catch(e){
    statusEl.textContent = '✗ '+e.message;
    statusEl.style.color = 'var(--r)';
  }
}

function addChannelById(id){
  return addChannelFromSettingsById(id);
}

function addChannelFromSettingsById(id){
  const statusEl = document.getElementById('settings-ch-status');
  statusEl.textContent = 'This feature uses OAuth. Click the YouTube OAuth button in API Settings.';
  statusEl.style.color = 'var(--am)';
  return;
}

function setActiveChannel(id){
  // No-op: only OAuth-connected channel is active
  closeChannelModal();
  return;
}

function removeChannel(id){
  // No-op: only OAuth-connected channel can be removed by disconnecting OAuth
  return;
}

function renderSettingsChannelList(){
  const el = document.getElementById('settings-ch-list');
  if(!window.youtubeChannel.connected){
    el.innerHTML='<div style="font-size:11px;color:var(--t2)">Connect with YouTube OAuth to load your channel.</div>';
    return;
  }
  const c = window.youtubeChannel;
  el.innerHTML = `
    <div class="bq">
      <div style="display:flex;align-items:center;gap:8px;flex:1;min-width:0">
        ${c.thumb?`<img src="${c.thumb}" style="width:22px;height:22px;border-radius:50%;flex-shrink:0">`:
          `<div style="width:22px;height:22px;border-radius:50%;background:var(--s3);flex-shrink:0;display:flex;align-items:center;justify-content:center;font-size:10px">${c.name[0]||'?'}</div>`}
        <div style="min-width:0">
          <div class="bq-txt" style="color:var(--t0)">${c.name}</div>
          <div style="font-size:10px;color:var(--t2)">${fmt(c.subs)} subs · ${fmt(c.videos)} videos</div>
        </div>
      </div>
    </div>
  `;
}

function renderChannelPills(){
  const el = document.getElementById('ch-pills');
  if(!window.youtubeChannel.connected){
    el.innerHTML='<span style="font-size:11px;color:var(--t2)">Not connected — connect your YouTube account to see channel analytics.</span>';
    return;
  }
  const c = window.youtubeChannel;
  el.innerHTML = `
    <button class="ch-selector-pill active" style="cursor:default;">
      <div class="ch-selector-pill-avatar">${c.thumb?`<img src="${c.thumb}">`:c.name[0]||'?'} </div>
      ${c.name}
    </button>
  `;
}

function renderChannelModal(){
  const el = document.getElementById('ch-list');
  if(!window.youtubeChannel.connected){
    el.innerHTML='<div class="empty-state" style="padding:20px"><div class="empty-state-sub">Connect your YouTube account to see the connected channel.</div></div>';
    return;
  }
  const c = window.youtubeChannel;
  el.innerHTML = `
    <div class="ch-item active" style="cursor:default">
      <div class="ch-avatar">${c.thumb?`<img src="${c.thumb}">`:c.name[0]||'?'} </div>
      <div class="ch-info">
        <div class="ch-name">${c.name}</div>
        <div class="ch-handle">${fmt(c.subs)} subs · ${fmt(c.videos)} videos</div>
      </div>
      <span class="ch-check">✓</span>
    </div>
  `;
}

function openChannelModal(){document.getElementById('ch-modal-bg').classList.add('open');}
function closeChannelModal(e){
  if(!e||e.target===document.getElementById('ch-modal-bg')){
    document.getElementById('ch-modal-bg').classList.remove('open');
  }
}
function showAddChannel(){
  const f=document.getElementById('add-ch-form');
  f.style.display=f.style.display==='flex'?'none':'flex';
}

// ══════════════════════════════════════
// TOPBAR KPIs
// ══════════════════════════════════════
function updateTopbarKpis(){
  const ch = window.youtubeChannel.connected ? window.youtubeChannel : null;
  const vids = document.getElementById('top-kp-vids');
  const views = document.getElementById('top-kp-views');
  const subs = document.getElementById('top-kp-subs');
  const name = document.getElementById('kp-ch-name');
  if(!ch){
    setTopbarKpiLoading(false);
    if(vids) vids.textContent = '—';
    if(views) views.textContent = '—';
    if(subs) subs.textContent = '—';
    if(name) name.textContent = 'Connect YouTube';
    updateHealthCard(null);
    return;
  }
  if(vids) vids.textContent = fmt(ch.videos);
  if(views) views.textContent = fmt(ch.views);
  if(subs) subs.textContent = fmt(ch.subs);
  if(name){
    name.textContent = ch.name.length > 18 ? ch.name.slice(0,16)+'…' : ch.name;
  }
  updateHealthCard(ch);
}
 
function updateHealthCard(ch){
  const avatar = document.getElementById('hc-avatar');
  const nameEl = document.getElementById('hc-name');
  const statusEl = document.getElementById('hc-status');
  const uploadEl = document.getElementById('hc-upload');
  if(!ch){
    if(avatar) avatar.innerHTML = 'YT';
    if(nameEl) nameEl.textContent = 'Disconnected';
    if(statusEl) statusEl.textContent = 'Connect via YouTube OAuth to view live channel health.';
    if(uploadEl) uploadEl.textContent = 'Upload status: disconnected';
    document.getElementById('hc-fill').style.width='0%';
    document.getElementById('hc-subs').textContent='—';
    document.getElementById('hc-videos').textContent='—';
    document.getElementById('hc-views').textContent='—';
    document.getElementById('hr-vids').style.width='0%';
    document.getElementById('hrv-vids').textContent='—';
    document.getElementById('hr-subs').style.width='0%';
    document.getElementById('hrv-subs').textContent='—';
    document.getElementById('hr-views').style.width='0%';
    document.getElementById('hrv-views').textContent='—';
    return;
  }
  const vids = parseInt(ch.videos)||0;
  const subs = parseInt(ch.subs)||0;
  const views = parseInt(ch.views)||0;
  const vidScore = Math.min(100, Math.log10(vids+1)/Math.log10(1000)*100);
  const subScore = Math.min(100, Math.log10(subs+1)/Math.log10(1000000)*100);
  const viewScore = Math.min(100, Math.log10(views+1)/Math.log10(10000000)*100);
  const health = Math.round((vidScore*0.2+subScore*0.4+viewScore*0.4));
  if(avatar){
    if(ch.thumb){avatar.innerHTML = `<img src="${ch.thumb}" style="width:100%;height:100%;object-fit:cover">`;}
    else {avatar.textContent = ch.name[0]||'Y';}
  }
  if(nameEl) nameEl.textContent = ch.name;
  if(statusEl) statusEl.textContent = `Connected · ${ch.uploadStatus || 'live data'}`;
  if(uploadEl) uploadEl.textContent = `Upload status: ${ch.recentVideos && ch.recentVideos.length ? 'recent uploads available' : 'no recent uploads'}`;
  document.getElementById('hc-fill').style.width=health+'%';
  document.getElementById('hc-subs').textContent=fmt(subs);
  document.getElementById('hc-videos').textContent=fmt(vids);
  document.getElementById('hc-views').textContent=fmt(views);
  document.getElementById('hr-vids').style.width=Math.min(100,vidScore)+'%';
  document.getElementById('hrv-vids').textContent=fmt(vids);
  document.getElementById('hr-subs').style.width=Math.min(100,subScore)+'%';
  document.getElementById('hrv-subs').textContent=fmt(subs);
  document.getElementById('hr-views').style.width=Math.min(100,viewScore)+'%';
  document.getElementById('hrv-views').textContent=fmt(views);
}


// ══════════════════════════════════════
// ANALYTICS
// ══════════════════════════════════════
async function refreshAnalytics(){
  if(!window.youtubeChannel.connected){
    setTopbarKpiLoading(false);
    setAnalyticsEmpty('YouTube OAuth disconnected. Connect to load analytics.');
    renderTrendingPanel();
    return;
  }
  setTopbarKpiLoading(true);
  try{
    const res = await fetch('/api/youtube/channel');
    const data = await res.json();
    if(!data.success){
      throw new Error('Unable to load connected channel');
    }
    window.youtubeChannel = {
      ...window.youtubeChannel,
      connected: true,
      id: data.channel.id,
      name: data.channel.name,
      subs: parseInt(data.channel.subs || 0),
      views: parseInt(data.channel.views || 0),
      videos: parseInt(data.channel.videos || 0),
      thumb: data.channel.thumb,
      uploadStatus: 'connected'
    };
    activeChannelId = window.youtubeChannel.id;
    updateTopbarKpis();

    document.getElementById('ana-views').textContent=fmt(window.youtubeChannel.views);
    document.getElementById('ana-subs').textContent=fmt(window.youtubeChannel.subs);
    document.getElementById('ana-vids').textContent=fmt(window.youtubeChannel.videos);
    const avg = window.youtubeChannel.videos>0?Math.round(window.youtubeChannel.views/window.youtubeChannel.videos):0;
    document.getElementById('ana-avg').textContent=fmt(avg);
    document.getElementById('ana-views-d').textContent='lifetime total';
    document.getElementById('ana-views-d').className='kpi-delta neu';
    document.getElementById('ana-subs-d').textContent='lifetime total';
    document.getElementById('ana-avg-d').textContent='per video';

    const analyticsRes = await fetch(`/api/youtube/analytics?days=${analyticsRange}`);
    const analytics = await analyticsRes.json();
    if(analytics.error){
      throw new Error(analytics.message || analytics.error);
    }
    const chart = document.getElementById('bar-chart');
    if(Array.isArray(analytics.chart) && analytics.chart.length){
      const max = Math.max(...analytics.chart.map(r=>parseInt(r.views)||0),1);
      chart.innerHTML = analytics.chart.slice(-8).map(row=>{
        const height = Math.max(6, Math.round((parseInt(row.views)||0)/max*68));
        return `<div class="bc-wrap"><div class="bc-bar" style="height:${height}px"></div><div class="bc-lbl">${row.day.slice(5)}</div></div>`;
      }).join('');
    } else {
      chart.innerHTML = '<div style="font-size:11px;color:var(--t2);padding:10px">No analytics chart data available.</div>';
    }

    document.getElementById('ch-overview').innerHTML = `
      <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px">
        ${window.youtubeChannel.thumb?`<img src="${window.youtubeChannel.thumb}" style="width:32px;height:32px;border-radius:50%">`:
          `<div style="width:32px;height:32px;border-radius:50%;background:var(--s3);display:flex;align-items:center;justify-content:center;font-size:14px">${window.youtubeChannel.name[0]||'Y'}</div>`}
        <div>
          <div style="font-size:12px;color:var(--t0);font-weight:500">${window.youtubeChannel.name}</div>
        </div>
      </div>
      <div style="display:flex;flex-direction:column;gap:5px">
        <div style="display:flex;justify-content:space-between"><span style="color:var(--t2)">Subscribers</span><span style="color:var(--t0)">${fmt(window.youtubeChannel.subs)}</span></div>
        <div style="display:flex;justify-content:space-between"><span style="color:var(--t2)">Total views</span><span style="color:var(--t0)">${fmt(window.youtubeChannel.views)}</span></div>
        <div style="display:flex;justify-content:space-between"><span style="color:var(--t2)">Videos</span><span style="color:var(--t0)">${fmt(window.youtubeChannel.videos)}</span></div>
        <div style="display:flex;justify-content:space-between"><span style="color:var(--t2)">Avg/video</span><span style="color:var(--t0)">${fmt(avg)}</span></div>
      </div>
    `;

    await loadLatestVideosAnalytics();
    renderTrendingPanel();
    startAnalyticsAutoRefresh();
  }catch(e){
    setAnalyticsEmpty('Error: '+e.message);
    renderTrendingPanel();
  }finally{
    setTopbarKpiLoading(false);
  }
}

async function loadLatestVideosAnalytics(){
  try{
    const res = await fetch('/api/youtube/recent_videos');
    const data = await res.json();
    if(data.error){
      throw new Error(data.message || data.error);
    }
    const videos = Array.isArray(data.videos) ? data.videos : [];
    window.youtubeChannel.recentVideos = videos;
    window.youtubeChannel.trendingTopics = await refreshTrendingTopics(videos);

    const bc = document.getElementById('bar-chart');
    if(!videos.length){
      bc.innerHTML = '<div style="font-size:11px;color:var(--t2);padding:10px">No recent uploads available to build analytics.</div>';
      document.getElementById('perf-rows').innerHTML = '<div class="pt-row"><div class="pt-cell" style="grid-column:1/-1;color:var(--t2)">No recent uploads available.</div></div>';
      renderTrendingPanel();
      return;
    }

    const maxV = Math.max(...videos.map(v=>parseInt(v.statistics.viewCount)||0),1);
    bc.innerHTML = videos.slice(0,8).map(v=>{
      const views = parseInt(v.statistics.viewCount)||0;
      const height = Math.max(6, Math.round((views/maxV)*68));
      return `<div class="bc-wrap"><div class="bc-bar" style="height:${height}px"></div><div class="bc-lbl">${fmtDate(v.snippet.publishedAt).split(' ')[0]}</div></div>`;
    }).join('');

    const rows = document.getElementById('perf-rows');
    rows.innerHTML = videos.map(v=>{
      const views=parseInt(v.statistics.viewCount)||0;
      const likes=parseInt(v.statistics.likeCount)||0;
      const pub=fmtDate(v.snippet.publishedAt);
      const title=v.snippet.title.length>32?v.snippet.title.slice(0,30)+'…':v.snippet.title;
      const status=v.status?.privacyStatus||'public';
      return `<div class="pt-row" onclick="window.open('https://youtube.com/watch?v=${v.id}','_blank')">
        <div class="pt-cell">${title}</div>
        <div class="pt-cell mu">${fmt(views)}</div>
        <div class="pt-cell mu">${fmt(likes)}</div>
        <div class="pt-cell mu">${pub}</div>
      </div>`;
    }).join('');

    renderTrendingPanel();
  }catch(e){
    console.error('Analytics video load failed', e);
    document.getElementById('bar-chart').innerHTML = '<div style="font-size:11px;color:var(--t2);padding:10px">Unable to load recent upload data.</div>';
    document.getElementById('perf-rows').innerHTML = `<div class="pt-row"><div class="pt-cell" style="grid-column:1/-1;color:var(--t2)">Error: ${e.message}</div></div>`;
    renderTrendingPanel();
  }
}

function setAnalyticsEmpty(msg){
  ['ana-views','ana-subs','ana-vids','ana-avg'].forEach(id=>document.getElementById(id).textContent='—');
  ['ana-views-d','ana-subs-d','ana-vids-d','ana-avg-d'].forEach(id=>{
    const el=document.getElementById(id);el.textContent=msg;el.className='kpi-delta neu';
  });
  document.getElementById('bar-chart').innerHTML=`<div style="font-size:11px;color:var(--t2);padding:10px">${msg}</div>`;
  document.getElementById('perf-rows').innerHTML=`<div class="pt-row"><div class="pt-cell" style="grid-column:1/-1;color:var(--t2)">${msg}</div></div>`;
  document.getElementById('ch-overview').innerHTML=`<div style="color:var(--t2);font-size:11px">${msg}</div>`;
}

// ══════════════════════════════════════
// VIDEO GRID (My Videos page)
// ══════════════════════════════════════
async function loadVideoGrid(){
  if(!window.youtubeChannel.connected){
    document.getElementById('vgrid').innerHTML=`<div class="empty-state" style="grid-column:1/-1"><div class="empty-state-icon">📹</div><div class="empty-state-title">No channel connected</div><div class="empty-state-sub">Connect your YouTube account to view your uploads.</div></div>`;
    return;
  }
  document.getElementById('vgrid').innerHTML='<div style="grid-column:1/-1;padding:20px;font-size:11px;color:var(--t2)">Loading recent uploads…</div>';
  try{
    const res = await fetch('/api/youtube/recent_videos');
    const data = await res.json();
    if(data.error){
      throw new Error(data.message || data.error);
    }
    const videos = Array.isArray(data.videos) ? data.videos : [];
    if(!videos.length){
      document.getElementById('vgrid').innerHTML='<div class="empty-state" style="grid-column:1/-1"><div class="empty-state-title">No videos yet</div><div class="empty-state-sub">Your connected channel has no uploads.</div></div>';
      document.getElementById('panel-vid-count').textContent='0 loaded';
      return;
    }
    renderVideoGrid(videos);
    document.getElementById('panel-vid-count').textContent=videos.length+' loaded';
  }catch(e){
    document.getElementById('vgrid').innerHTML=`<div class="empty-state" style="grid-column:1/-1"><div class="empty-state-sub">Error: ${e.message}</div></div>`;
  }
}

function renderVideoGrid(videos){
  const grid = document.getElementById('vgrid');
  if(!videos.length){grid.innerHTML='<div class="empty-state" style="grid-column:1/-1"><div class="empty-state-title">No videos found</div></div>';return;}
  grid.innerHTML = videos.map((v,i)=>{
    const thumb = v.snippet.thumbnails?.medium?.url||v.snippet.thumbnails?.default?.url||'';
    const views = parseInt(v.statistics?.viewCount)||0;
    const status = v.status?.privacyStatus||'public';
    const tagClass = status==='private'?'draft':status==='unlisted'?'sched':'done';
    const tagText = status==='private'?'private':status==='unlisted'?'unlisted':'public';
    return `<div class="vc" style="animation:up .3s var(--ease) both ${i*0.03}s" onclick="window.open('https://youtube.com/watch?v=${v.id}','_blank')">
      <div class="vc-thumb">
        ${thumb?`<img src="${thumb}" alt="${v.snippet.title}" loading="lazy">`:'📹'}
        <span class="vtag ${tagClass}">${tagText}</span>
      </div>
      <div class="vc-info">
        <div class="vc-name">${v.snippet.title}</div>
        <div class="vc-meta">${fmt(views)} views · ${fmtDate(v.snippet.publishedAt)}</div>
      </div>
    </div>`;
  }).join('');
}

// ══════════════════════════════════════
// RECENT VIDEOS PANEL (Create page)
// ══════════════════════════════════════
async function loadRecentVideosPanel(){
  if(!window.youtubeChannel.connected) {
    document.getElementById('v-list').innerHTML = `<div class="empty-state"><div class="empty-state-sub">Connect your YouTube account to show recent uploads.</div></div>`;
    return;
  }
  try{
    const res = await fetch('/api/youtube/recent_videos');
    const data = await res.json();
    if(data.error){
      throw new Error(data.message || data.error);
    }
    const items = Array.isArray(data.videos) ? data.videos : [];
    window.youtubeChannel.recentVideos = items;
    window.youtubeChannel.trendingTopics = await refreshTrendingTopics(items);
    document.getElementById('panel-vid-count').textContent=items.length+' total';
    if(!items.length){
      document.getElementById('v-list').innerHTML = `<div class="empty-state"><div class="empty-state-title">No uploads yet</div><div class="empty-state-sub">Your connected channel has no recent uploads.</div></div>`;
      renderTrendingPanel();
      return;
    }
    document.getElementById('v-list').innerHTML = items.map(v=>{
      const views=parseInt(v.statistics?.viewCount)||0;
      const status=v.status?.privacyStatus||'public';
      return `<div class="vi" onclick="window.open('https://youtube.com/watch?v=${v.id}','_blank')">
        <div class="vi-thumb" style="background:var(--s3);overflow:hidden;position:relative">
          ${v.snippet.thumbnails?.default?.url?`<img src="${v.snippet.thumbnails.default.url}" style="width:100%;height:100%;object-fit:cover;position:absolute;inset:0">`:
          '<span style="position:relative;z-index:1">📹</span>'}
        </div>
        <div class="vi-info">
          <div class="vi-title">${v.snippet.title}</div>
          <div class="vi-meta">${fmt(views)} views · ${fmtDate(v.snippet.publishedAt)}</div>
        </div>
        <span class="vi-tag ${status==='private'?'draft':status==='unlisted'?'sched':'done'}">${status}</span>
      </div>`;
    }).join('');
    renderTrendingPanel();
  }catch(e){
    console.error('Panel videos error',e);
    document.getElementById('v-list').innerHTML = `<div class="empty-state"><div class="empty-state-sub">Unable to load recent videos.</div></div>`;
  }
}


function renderTrendingPanel(){
  const list = document.getElementById('trend-list');
  const countBadge = document.getElementById('panel-trend-count');
  if(!list) return;
  const topics = window.youtubeChannel.trendingTopics || [];
  if(!window.youtubeChannel.connected){
    list.innerHTML = `
      <div class="empty-state" style="padding:24px 12px">
        <div class="empty-state-icon">🔥</div>
        <div class="empty-state-title">Trending topics are unavailable</div>
        <div class="empty-state-sub">Connect your YouTube account to view live channel trends.</div>
      </div>
    `;
    if(countBadge) countBadge.textContent = '—';
    return;
  }
  if(!topics.length){
    list.innerHTML = `
      <div class="empty-state" style="padding:24px 12px">
        <div class="empty-state-icon">🔥</div>
        <div class="empty-state-title">No niche trends available</div>
        <div class="empty-state-sub">We couldn't find strong channel-specific trends from recent uploads. Try refreshing after more live uploads.</div>
      </div>
    `;
    if(countBadge) countBadge.textContent = '0';
    return;
  }
  list.innerHTML = topics.map((topic,i)=>{
    const badgeLabel = topic.niche ? topic.niche.replace(/_/g, ' ') : (topic.status === 'rise' ? 'rising' : topic.status === 'hot' ? 'hot' : 'steady');
    const scoreLabel = topic.score ? `Score ${topic.score}` : 'Score N/A';
    const growthLabel = topic.growth ? `${topic.growth} momentum` : '';
    const url = topic.url || '#';
    return `<a class="ti" href="${url}" target="_blank" rel="noreferrer noopener">
      <div class="ti-left">
        <span class="ti-num">${i+1}</span>
        <div class="ti-txt">
          <div class="ti-topic">${topic.label}</div>
          <div class="ti-heat">${topic.detail || 'Niche trend signal'}</div>
        </div>
      </div>
      <div class="ti-meta">
        <span class="ti-badge ${topic.status || 'hot'}">${badgeLabel}</span>
        <span class="ti-score">${scoreLabel}</span>
        <span class="ti-growth">${growthLabel}</span>
      </div>
    </a>`;
  }).join('');
  if(countBadge) countBadge.textContent = topics.length.toString();
}



// ══════════════════════════════════════
// GENERATE / PREVIEW (unchanged logic)
// ══════════════════════════════════════
const API_BASE='';

