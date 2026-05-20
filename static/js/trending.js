/* ══════════════════════════════════════
   RIYA STUDIO — Trending & Niche Analysis
   YouTube niche profiling & live trend fetch.
   Depends on: utils.js, app.js (state)
   ══════════════════════════════════════ */

const trendStopwords = new Set(['video','story','youtube','shorts','short','viral','trending','trend','watch','views','new','now','best','real','fake','how','this','that','your','with','from','the','and','for','have','more','then','will','what','when','who','where','why','a','an','in','on','of','it','is','to','as','at','by','or','be','are','was','were','so','do','did','does']);

function extractTrendingKeywords(videos){
  const stopwords = new Set(['video','story','youtube','scary','chat','ai','shorts','new','best','real','fake','watch','today','learn','how','this','that','your','with','from','the','and','for','that','this','have','more','then','will','what','when','who','where','why']);
  const corpus = [];
  for(const v of videos){
    corpus.push(v.snippet.title || '');
    corpus.push(v.snippet.description || '');
    if(Array.isArray(v.snippet.tags)) corpus.push(v.snippet.tags.join(' '));
  }
  const words = normalizeTopicText(corpus.join(' ')).match(/\b[a-z0-9]{4,}\b/g) || [];
  const frequency = {};
  for(const word of words){
    if(stopwords.has(word) || word.length < 4) continue;
    frequency[word] = (frequency[word] || 0) + 1;
  }
  return Object.entries(frequency)
    .sort((a,b)=>b[1]-a[1])
    .slice(0,8)
    .map(([word])=>word);
}

function buildChannelNicheProfile(videos){
  const profile = {keywords:[], top_tags:[], categories:[], themes:[], styles:[], emotions:[], signals:{}, querySeeds:[]};
  if(!videos?.length) return profile;
  const wordCounts = new Map();
  const tagCounts = new Map();
  const categories = new Set();
  const themes = new Set();
  const styles = new Set();
  const emotions = new Set();
  let shortCount = 0;
  let totalViews = 0;
  let totalVideos = 0;
  const velocities = [];

  for(const v of videos){
    totalVideos++;
    const title = normalizeSearchText(v.snippet.title);
    const description = normalizeSearchText(v.snippet.description || '');
    const tags = Array.isArray(v.snippet.tags) ? v.snippet.tags.map(t=>normalizeSearchText(t)) : [];
    const words = [...title.split(' '), ...description.split(' '), ...tags.flatMap(t=>t.split(' '))].filter(w=>w.length>2 && !trendStopwords.has(w));
    for(const word of words){ wordCounts.set(word, (wordCounts.get(word)||0)+1); }
    for(const tag of tags){ if(tag.length>2){ tagCounts.set(tag, (tagCounts.get(tag)||0)+1); }}
    const duration = parseIsoDuration(v.contentDetails?.duration||'PT0S');
    if(duration < 60) shortCount++;
    const views = parseInt(v.statistics?.viewCount||0,10);
    totalViews += views;
    const days = Math.max(1, (Date.now() - new Date(v.snippet.publishedAt).getTime()) / 86400000);
    velocities.push(views/days);
    const wordSet = new Set([...title.split(' '), ...description.split(' '), ...tags.flatMap(t=>t.split(' '))]);
    if(wordSet.has('pov')||wordSet.has('pointofview')||wordSet.has('point')) styles.add('POV');
    if(wordSet.has('chat')||wordSet.has('message')||wordSet.has('text')||wordSet.has('whatsapp')) styles.add('chat story');
    if(wordSet.has('story')||wordSet.has('tale')||wordSet.has('voicemail')||wordSet.has('narrative')) themes.add('story');
    if(wordSet.has('mystery')||wordSet.has('unsolved')||wordSet.has('secret')||wordSet.has('clue')||wordSet.has('creepy')) categories.add('mystery');
    if(wordSet.has('scary')||wordSet.has('horror')||wordSet.has('haunted')||wordSet.has('ghost')||wordSet.has('dark')) categories.add('scary');
    if(wordSet.has('snake')||wordSet.has('snakes')||wordSet.has('reptile')||wordSet.has('venom')||wordSet.has('slither')) categories.add('snakes');
    if(wordSet.has('betrayal')||wordSet.has('revenge')||wordSet.has('drama')||wordSet.has('breakup')||wordSet.has('jealous')) emotions.add('drama');
    if(wordSet.has('dark')||wordSet.has('creepy')||wordSet.has('spooky')||wordSet.has('shock')) emotions.add('dark');
  }

  const sortedWords = [...wordCounts.entries()].sort((a,b)=>b[1]-a[1]).map(([w])=>w).slice(0,12);
  const sortedTags = [...tagCounts.entries()].sort((a,b)=>b[1]-a[1]).map(([w])=>w).slice(0,8);
  profile.keywords = sortedWords;
  profile.top_tags = sortedTags;
  profile.categories = [...categories].slice(0,4);
  profile.themes = [...themes].slice(0,4);
  profile.styles = [...styles].slice(0,4);
  profile.emotions = [...emotions].slice(0,4);
  profile.signals = {
    shortsRatio: Math.round((shortCount / Math.max(totalVideos,1)) * 100),
    avgViews: Math.round(totalViews / Math.max(totalVideos,1)),
    fastViewsPerDay: Math.round(Math.max(...velocities,0))
  };
  profile.querySeeds = [...new Set([
    ...sortedWords.slice(0,5),
    ...sortedTags.slice(0,4),
    ...profile.categories.slice(0,3),
    ...profile.styles.slice(0,3),
    ...profile.emotions.slice(0,2)
  ])].filter(Boolean).slice(0,9);
  return profile;
}

function buildSearchQueries(profile){
  const seeds = profile.querySeeds.length ? profile.querySeeds : ['viral shorts'];
  const queries = [];
  for(const seed of seeds){
    if(!seed) continue;
    const clean = seed.replace(/\s+/g,' ').trim();
    queries.push(`${clean} shorts`);
    queries.push(`viral ${clean} shorts`);
    queries.push(`${clean} story short`);
    if(profile.categories[0]) queries.push(`${clean} ${profile.categories[0]} short`);
    if(profile.styles[0]) queries.push(`${clean} ${profile.styles[0]} short`);
    if(profile.emotions[0]) queries.push(`${clean} ${profile.emotions[0]} short`);
  }
  return [...new Set(queries)].slice(0,12);
}

function isTrendCandidateValid(item){
  const title = normalizeSearchText(item.snippet.title);
  if(!title || title.length < 10) return false;
  if(/news|politics|sports|stock|market|weather/.test(title)) return false;
  return true;
}

function scoreTrendRelevance(item, profile){
  const text = `${normalizeSearchText(item.snippet.title)} ${normalizeSearchText(item.snippet.description || '')}`;
  let score = 35;
  score += profile.keywords.reduce((sum,kw)=> sum + (text.includes(kw) ? 3 : 0), 0);
  score += profile.categories.reduce((sum,kw)=> sum + (text.includes(kw) ? 5 : 0), 0);
  score += profile.styles.reduce((sum,kw)=> sum + (text.includes(kw) ? 4 : 0), 0);
  score += profile.emotions.reduce((sum,kw)=> sum + (text.includes(kw) ? 4 : 0), 0);
  const ageDays = Math.max(1,(Date.now() - new Date(item.snippet.publishedAt).getTime())/86400000);
  const velocity = item.views / ageDays;
  score += Math.min(18, Math.round(Math.log10(Math.max(velocity,1)) * 4));
  score += Math.min(8, Math.round((item.commentCount || 0) / Math.max(item.views,1) * 150));
  score += item.duration < 60 ? 5 : 0;
  const tagMatch = (item.tags || []).filter(t=> profile.keywords.includes(normalizeSearchText(t)) || profile.categories.includes(normalizeSearchText(t))).length;
  score += Math.min(10, tagMatch * 3);
  return Math.min(100, Math.max(0, Math.round(score)));
}

async function fetchLiveYouTubeTrendTopics(profile){
  if(!YT_API_KEY || !profile || !profile.querySeeds.length) return [];
  const cacheKey = `${window.youtubeChannel.id||'anon'}|${profile.querySeeds.join(',')}`;
  const now = Date.now();
  if(window.trendCache[cacheKey] && now - window.trendCache[cacheKey].ts < TREND_CACHE_TTL){
    return window.trendCache[cacheKey].data;
  }
  const queries = buildSearchQueries(profile);
  const candidates = [];
  for(const query of queries){
    try{
      const publishedAfter = new Date(Date.now() - 7 * 24 * 60 * 60 * 1000).toISOString();
      const searchRes = await fetch(`https://www.googleapis.com/youtube/v3/search?part=snippet&type=video&order=viewCount&maxResults=5&publishedAfter=${encodeURIComponent(publishedAfter)}&q=${encodeURIComponent(query)}&regionCode=US&key=${YT_API_KEY}`);
      const searchData = await searchRes.json();
      if(searchData.error || !Array.isArray(searchData.items)) continue;
      const ids = searchData.items.map(item=>item.id?.videoId).filter(Boolean);
      if(!ids.length) continue;
      const videoRes = await fetch(`https://www.googleapis.com/youtube/v3/videos?part=snippet,statistics,contentDetails&id=${ids.join(',')}&key=${YT_API_KEY}`);
      const videoData = await videoRes.json();
      if(videoData.error || !Array.isArray(videoData.items)) continue;
      for(const item of videoData.items){
        if(!isTrendCandidateValid(item)) continue;
        const views = parseInt(item.statistics?.viewCount||0,10);
        const comments = parseInt(item.statistics?.commentCount||0,10);
        const duration = parseIsoDuration(item.contentDetails?.duration||'PT0S');
        const ageDays = Math.max(1,(Date.now() - new Date(item.snippet.publishedAt).getTime())/86400000);
        const velocity = views / ageDays;
        const score = scoreTrendRelevance({ ...item, views, commentCount: comments, duration }, profile);
        const trendSeed = query.replace(/shorts|viral|trend|trending/g,'').trim();
        candidates.push({
          id: item.id,
          label: item.snippet.title,
          detail: `${fmt(views)} views · ${Math.round(ageDays)}d ago · ${duration < 60 ? 'Shorts' : 'Video'}`,
          score,
          growth: `${Math.min(999,Math.round(velocity/1000*100))}%`,
          niche: trendSeed || profile.categories[0] || profile.keywords[0] || 'niche',
          url: `https://youtu.be/${item.id}`,
          views,
          velocity,
          status: score > 80 ? 'hot' : score > 60 ? 'rise' : 'steady',
          tags: item.snippet.tags || []
        });
      }
    }catch(e){
      console.warn('Live trend fetch error', e);
    }
  }
  const dedupe = new Set();
  const sorted = candidates
    .sort((a,b)=>b.score - a.score || b.velocity - a.velocity || b.views - a.views)
    .filter(item => {
      if(dedupe.has(item.label)) return false;
      dedupe.add(item.label);
      return true;
    })
    .slice(0,6);
  window.trendCache[cacheKey] = {ts: now, data: sorted};
  return sorted;
}

function setTrendingPanelLoading(active){
  const list = document.getElementById('trend-list');
  if(!list) return;
  if(active){
    list.innerHTML = new Array(3).fill(0).map(()=>`<div class="ti shimmer"><div class="ti-left"><span class="ti-num">&nbsp;</span><div class="ti-txt"><div class="ti-topic">&nbsp;</div><div class="ti-heat">&nbsp;</div></div></div><div class="ti-meta"><span class="ti-badge">&nbsp;</span><span class="ti-growth">&nbsp;</span></div></div>`).join('');
    return;
  }
}

async function refreshTrendingTopics(videos){
  const profile = buildChannelNicheProfile(videos);
  window.youtubeChannel.channel_niche_profile = profile;
  if(!videos?.length || !window.youtubeChannel.connected){
    window.youtubeChannel.trendingTopics = [];
    renderTrendingPanel();
    return [];
  }
  setTrendingPanelLoading(true);
  const liveTopics = await fetchLiveYouTubeTrendTopics(profile);
  window.youtubeChannel.trendingTopics = liveTopics;
  renderTrendingPanel();
  return liveTopics;
}
