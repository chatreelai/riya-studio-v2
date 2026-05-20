/* ══════════════════════════════════════
   RIYA STUDIO — Generation & Preview
   Video generation trigger, preview player, init.
   Depends on: utils.js, app.js, youtube.js, upload.js, queue.js
   ══════════════════════════════════════ */

async function triggerGen(){
  const script=document.getElementById('ta-script').value.trim();
  if(!script){showToast('Script Required','Paste a script to generate','warning',4000);return;}
  try{
    showToast('Generating...','Starting generation','info',2000);
    const res=await fetch('/api/generate/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({script:script,theme:'whatsapp_dark',speed:1})});
    const data=await res.json();
    if(data.job_id){
      const titleLine=script.split('\n')[0].slice(0,50);
      addJobToQueue(data.job_id,titleLine||'Untitled Video');
      showToast('Generation Started','Watch queue','success',3000);
    }else{showToast('Failed to Start',data.error||data.message||'Unknown','error',4000);}
  }catch(err){console.error('Gen error:',err);showToast('Generation Error',err.message||'Check console','error',5000);}
}
// preview
const chatLines=[{s:'them',t:'hey… are you still awake?'},{s:'me',t:'yeah why?'},{s:'them',t:'i need to tell you something'},{s:'me',t:'omg what is it??'},{s:'them',t:'i quit my job today lol'},{s:'me',t:'WHAT 😭'}];
const caps=['she texted','after 3 years…','out of nowhere'];
let tick=null,ctick=null,pct=0,paused=false;
function launchVideoPreview(url){
  clearInterval(tick);clearInterval(ctick);
  document.getElementById('ph-idle').style.display='none';
  document.getElementById('ph-live').style.display='none';
  const video=document.getElementById('ph-video');
  video.style.display='block';
  video.src=(url.startsWith('http')?url:API_BASE+url)+'?v='+Date.now();
  video.load();video.play().catch(()=>{});
  document.getElementById('tl').style.display='none';
  document.getElementById('pv-ctrls').style.display='none';
  const dl=document.getElementById('pc-dl');dl.style.display='flex';dl.onclick=()=>window.open(video.src,'_blank');
}
function launchPreview(){
  document.getElementById('ph-video').style.display='none';
  document.getElementById('ph-idle').style.display='none';
  document.getElementById('ph-live').style.display='flex';
  document.getElementById('tl').style.display='flex';
  document.getElementById('pv-ctrls').style.display='flex';
  document.getElementById('pc-dl').style.display='flex';
  const bbs=document.getElementById('ph-bbs');bbs.innerHTML='';document.getElementById('ph-cap').innerHTML='';
  let d=0;
  chatLines.forEach(l=>{
    setTimeout(()=>{
      const b=document.createElement('div');b.className='bb '+l.s;b.textContent=l.t;bbs.appendChild(b);
      requestAnimationFrame(()=>requestAnimationFrame(()=>b.classList.add('show')));
      const all=bbs.querySelectorAll('.bb');if(all.length>4){all[0].classList.remove('show');setTimeout(()=>all[0].remove(),320);}
    },d);d+=800;
  });
  let ci=0;clearInterval(ctick);const cap=document.getElementById('ph-cap');
  ctick=setInterval(()=>{cap.innerHTML='<mark>'+caps[ci++%caps.length]+'</mark>';},1600);
  pct=0;paused=false;setPlayUI(false);clearInterval(tick);
  tick=setInterval(()=>{if(paused)return;pct+=100/450;if(pct>=100){pct=100;clearInterval(tick);clearInterval(ctick);}setTime(pct);},100);
}
function replay(){clearInterval(tick);clearInterval(ctick);document.getElementById('ph-bbs').innerHTML='';document.getElementById('ph-cap').innerHTML='';pct=0;setTime(0);setTimeout(launchPreview,60);}
function togglePlay(){paused=!paused;setPlayUI(paused);}
function setPlayUI(p){document.getElementById('play-ico').innerHTML=p?'<polygon points="2,1 10,6 2,11"/>':'<rect x="1.5" y="1" width="2.5" height="10" rx=".4"/><rect x="8" y="1" width="2.5" height="10" rx=".4"/>';document.getElementById('play-lbl').textContent=p?'Play':'Pause';}
function setTime(p){document.getElementById('tl-fill').style.width=p+'%';const s=Math.round((p/100)*45);document.getElementById('tl-cur').textContent=Math.floor(s/60)+':'+String(s%60).padStart(2,'0');}
function scrub(e,bar){const r=bar.getBoundingClientRect();pct=Math.max(0,Math.min(100,(e.clientX-r.left)/r.width*100));setTime(pct);}

// ══════════════════════════════════════
// INIT
// ══════════════════════════════════════

;(async function init() {

    // load saved theme FIRST
    loadTheme();

    // D5: Restore queue from backend
    if (typeof restoreQueueFromBackend === 'function') {
        await restoreQueueFromBackend();
    }

    // restore api key display
    if (typeof YT_API_KEY !== "undefined" && YT_API_KEY) {

        const apiInput = document.getElementById("yt-api-key-input");
        const apiStatus = document.getElementById("api-status");

        if (apiInput) {
            apiInput.value = YT_API_KEY;
        }

        if (apiStatus) {
            apiStatus.textContent = "✓ API key saved.";
            apiStatus.style.color = "var(--g)";
        }
    }

    // restore active channel
    if (!activeChannelId && channels.length) {
        activeChannelId = channels[0].id;
    }

    renderChannelPills();
    renderChannelModal();
    renderSettingsChannelList();
    setTopbarKpiLoading(true);
    updateTopbarKpis();

    // check oauth connection
    await checkYoutubeStatus();

    // load connected youtube channel
    await loadYoutubeChannel();

    // recent videos
    if (window.youtubeChannel.connected) {
        loadRecentVideosPanel();
    }

    // analytics
    refreshAnalytics();

})();

function toggleTheme() {

    document.body.classList.toggle("light");

    if (document.body.classList.contains("light")) {
        localStorage.setItem("theme", "light");
    } else {
        localStorage.setItem("theme", "dark");
    }

}

async function checkYoutubeStatus() {
    try {
        const res = await fetch("/api/youtube/status");
        const data = await res.json();
        console.log("YT STATUS:", data);
        window.youtubeChannel.connected = Boolean(data.connected);
        const btn = document.querySelector(
            'button[onclick="window.location=\'/login/youtube\'"]'
        );
        const status = document.getElementById("oauth-status");
        if (data.connected) {
            if (btn) {
                btn.innerText = "✓ YouTube Connected";
                btn.style.background = "#22c55e";
            }
            if (status) {
                status.innerText = "Connected via OAuth";
                status.style.color = "#22c55e";
            }
        } else {
            if (btn) {
                btn.innerText = "Connect YouTube Account";
                btn.style.background = "var(--bl)";
            }
            if (status) {
                status.innerText = "Not connected via OAuth";
                status.style.color = "var(--t2)";
            }
            updateTopbarKpis();
        }
    } catch (err) {
        console.error("YouTube status error:", err);
        window.youtubeChannel.connected = false;
        const status = document.getElementById("oauth-status");
        if (status) {
            status.innerText = "Not connected via OAuth";
            status.style.color = "var(--t2)";
        }
        updateTopbarKpis();
    }
}

async function loadYoutubeChannel() {
    setTopbarKpiLoading(true);
    try {
        const res = await fetch("/api/youtube/channel");
        const data = await res.json();
        console.log("CHANNEL DATA:", data);
        if (!data.success) {
            window.youtubeChannel.connected = false;
            updateTopbarKpis();
            updateHealthCard(null);
            renderChannelPills();
            renderChannelModal();
            renderSettingsChannelList();
            return;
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
            recentVideos: [],
            trendingTopics: [],
            uploadStatus: 'connected'
        };
        channels = [window.youtubeChannel];
        activeChannelId = data.channel.id;
        renderChannelPills();
        renderChannelModal();
        renderSettingsChannelList();
        renderTrendingPanel();
        loadRecentVideosPanel();
        updateTopbarKpis();
        updateHealthCard(window.youtubeChannel);
        startAnalyticsAutoRefresh();
    } catch(err) {
        console.error("Load channel error:", err);
        window.youtubeChannel.connected = false;
        renderTrendingPanel();
        updateTopbarKpis();
        updateHealthCard(null);
    } finally {
        setTopbarKpiLoading(false);
    }
}

function loadTheme() {

    const saved = localStorage.getItem("theme");

    if (saved === "light") {
        document.body.classList.add("light");
    }

}

loadTheme();

// D4/D6: Old pollJob removed — now handled by /static/js/queue.js
// pollJob, pollQueueJobs, removeQueueJob, updateQueueJob, activeJobs all come from queue.js
