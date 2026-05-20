/* ══════════════════════════════════════
   RIYA STUDIO — Shared Utilities
   Pure helpers with no DOM side effects.
   ══════════════════════════════════════ */

function fmt(n){
  n=parseInt(n)||0;
  if(n>=1000000)return (n/1000000).toFixed(1)+'M';
  if(n>=1000)return (n/1000).toFixed(1)+'k';
  return n.toString();
}

function fmtDate(iso){
  const d=new Date(iso);
  return d.toLocaleDateString('en-IN',{day:'numeric',month:'short',year:'2-digit'});
}

function escapeHtml(text){
  const div=document.createElement('div');
  div.textContent=text;
  return div.innerHTML;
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

function parseIsoDuration(iso){
  const m = iso.match(/PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?/i);
  if(!m) return 0;
  return (parseInt(m[1]||0,10)*3600) + (parseInt(m[2]||0,10)*60) + parseInt(m[3]||0,10);
}

function normalizeTopicText(text){
  return (text || '').toString().replace(/\s+/g, ' ').trim().toLowerCase();
}

function normalizeSearchText(text){
  return (text||'').toString().toLowerCase().replace(/[^a-z0-9\s]/g,' ').replace(/\s+/g,' ').trim();
}
