/* ══════════════════════════════════════
   RIYA STUDIO — App Shell & Navigation
   Page switching, tabs, theme, UI state.
   Depends on: utils.js
   ══════════════════════════════════════ */

// ── Global State ──
window.youtubeChannel = {
  connected: false,
  id: '',
  name: '',
  subs: 0,
  views: 0,
  videos: 0,
  thumb: '',
  recentVideos: [],
  trendingTopics: [],
  channel_niche_profile: null,
  uploadStatus: 'disconnected'
};
let YT_API_KEY = localStorage.getItem('yt_api_key') || '';
let channels = [];
let activeChannelId = '';
let analyticsRange = 7;
const TREND_CACHE_TTL = 180000;
window.trendCache = {};

// ── Navigation ──
function goPg(id,btn){
  document.querySelectorAll('.pg').forEach(p=>p.classList.remove('on'));
  document.querySelectorAll('.rn').forEach(b=>b.classList.remove('on'));
  document.getElementById('pg-'+id).classList.add('on');
  if(btn)btn.classList.add('on');
  const t={create:'Riya Studio',videos:'My Videos',analytics:'Analytics',auto:'Automation',tools:'Tools','settings-page':'API Settings'};
  document.getElementById('tb-title').textContent=t[id]||'Riya Studio';
  if(id==='analytics') refreshAnalytics();
  if(id==='videos') loadVideoGrid();
}

function switchTab(id,btn){
  document.querySelectorAll('.tp').forEach(p=>p.classList.remove('on'));
  btn.closest('.tab-bar').querySelectorAll('.tb').forEach(b=>b.classList.remove('on'));
  document.getElementById('tp-'+id).classList.add('on');
  btn.classList.add('on');
}

function togglePanel(id){document.getElementById(id).classList.toggle('open')}

function pickStyle(chip,name){
  chip.closest('.style-scroll').querySelectorAll('.style-chip').forEach(c=>c.classList.remove('on'));
  chip.classList.add('on');
}

const hookLines={
  Question:'"Would you believe what really happened here?"',
  Shock:'"Nobody talks about what ACTUALLY happened that night…"',
  Story:'"It started with a single text at 2am."',
  Fact:'"This fact was hidden from history books for 200 years."',
  POV:'"POV: You just found out your best friend has been lying for years."',
  Cliffhanger:'"Wait until you hear what happened at the very end…"'
};
function pickHook(btn,type){
  btn.closest('.hook-row').querySelectorAll('.hp').forEach(b=>b.classList.remove('on'));
  btn.classList.add('on');
  const el=document.getElementById('hook-suggest');
  el.innerHTML='<em>💡 Suggested:</em> '+hookLines[type];
  el.classList.add('show');
}

function filt(btn){btn.closest('.frow').querySelectorAll('.fb').forEach(b=>b.classList.remove('on'));btn.classList.add('on')}
function updateCnt(el){document.getElementById('ta-cnt').textContent=el.value.length+' / 500';if(el.value.length>30)document.getElementById('hook-suggest').classList.add('show')}
function selThumb(th){th.closest('.thumb-grid').querySelectorAll('.th').forEach(t=>t.classList.remove('sel'));th.classList.add('sel')}
function setRange(d,btn){analyticsRange=d;btn.closest('.range-filter').querySelectorAll('.rf').forEach(b=>b.classList.remove('on'));btn.classList.add('on');}

// ── Theme ──
function toggleTheme() {
    document.body.classList.toggle("light");
    if (document.body.classList.contains("light")) {
        localStorage.setItem("theme", "light");
    } else {
        localStorage.setItem("theme", "dark");
    }
}

function loadTheme() {
    const saved = localStorage.getItem("theme");
    if (saved === "light") {
        document.body.classList.add("light");
    }
}

// ── Topbar KPI Helpers ──
function getConnectedChannelId(){
  return window.youtubeChannel.connected ? window.youtubeChannel.id : '';
}

function setTopbarKpiLoading(active){
  ['top-kp-vids','top-kp-views','top-kp-subs'].forEach(id=>{
    const el=document.getElementById(id);
    if(!el) return;
    const kp=el.closest('.kp');
    if(active){
      el.textContent='';
      if(kp) kp.classList.add('shimmer');
    } else {
      if(kp) kp.classList.remove('shimmer');
      if(!el.textContent) el.textContent='—';
    }
  });
}
