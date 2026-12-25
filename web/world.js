/* 书影 · 国际消息（GLOBAL EDITION） */
(function () {
  'use strict';

  const Pub = window.Pub;
  const $ = id => document.getElementById(id);
  const PAGE_SIZE = 20;
  const HOURS = [['72', '3 天'], ['168', '7 天'], ['720', '30 天'], ['0', '全部']];

  const state = {
    filters: { region: '', hours: 168, q: '' },
    meta: null, facetsAll: null, facetsRegion: null, trends: null,
    chains: [], total: 0, itemsTotal: 0, hasMore: false, searchSummary: null,
    loadSeq: 0, loading: false, idMap: new Map(), savedIds: new Set(),
    autoTranslate: false, transCache: readCache(), transQueue: [], transActive: 0,
    transInflight: new Map(), io: null,
  };

  function readCache() {
    try { return JSON.parse(localStorage.getItem('pubintel:trCache') || '{}') || {}; } catch (e) { return {}; }
  }
  function saveCache() {
    try {
      const keys = Object.keys(state.transCache);
      if (keys.length > 450) keys.slice(0, keys.length - 450).forEach(k => delete state.transCache[k]);
      localStorage.setItem('pubintel:trCache', JSON.stringify(state.transCache));
    } catch (e) { /* ignore */ }
  }
  function fmtNum(n) { return typeof n === 'number' ? n.toLocaleString('zh-CN') : (n == null ? '–' : String(n)); }
  function windowLabel(h) {
    const map = { 72: '3 天', 168: '7 天', 720: '30 天', 0: '全部时间' };
    return map[Number(h)] || `${h} 小时`;
  }

  /* ---------------- URL ---------------- */
  function readURL() {
    const p = new URLSearchParams(location.search);
    const f = state.filters;
    if (p.has('hours')) { const h = parseFloat(p.get('hours')); if (!isNaN(h) && h >= 0) f.hours = h; }
    if (p.has('region')) f.region = p.get('region') || '';
    if (p.has('q')) f.q = p.get('q') || '';
  }
  function writeURL() {
    const p = new URLSearchParams(); const f = state.filters;
    if (Number(f.hours) !== 168) p.set('hours', String(f.hours));
    if (f.region) p.set('region', f.region);
    if (f.q) p.set('q', f.q);
    const qs = p.toString();
    history.replaceState(null, '', qs ? '?' + qs : location.pathname);
  }
  function apiParams(extra) {
    const p = new URLSearchParams(); const f = state.filters;
    p.set('intl', '1');
    if (f.hours > 0) p.set('hours', String(f.hours));
    if (f.region) p.set('region', f.region);
    if (f.q) p.set('q', f.q);
    if (extra) Object.keys(extra).forEach(k => p.set(k, extra[k]));
    return p;
  }

  /* ---------------- init ---------------- */
  async function init() {
    Pub.startClock();
    renderHeroDate();
    state.autoTranslate = localStorage.getItem('pubintel:autoTranslate') !== '0';
    applyAutoTranslateUI();
    readURL();
    $('search').value = state.filters.q || '';
    bindEvents();
    renderHours();
    renderSkeletons();
    try {
      const [meta, watch] = await Promise.all([Pub.fetchJSON('/api/meta'), Pub.fetchJSON('/api/watchlist')]);
      state.meta = meta; Pub.applyMeta(meta);
      state.savedIds = new Set(watch.saved || []);
      await loadAll(true);
    } catch (e) {
      $('world-feed').innerHTML = `<div class="empty-state card-surface"><div class="empty-mark">!</div><h3>加载失败</h3><p>${Pub.esc(e.message || '')}</p><button class="pill-btn primary" type="button" onclick="location.reload()">重新加载</button></div>`;
      $('world-results').textContent = '加载出错';
    }
  }

  function renderHeroDate() {
    const d = new Date(); const week = ['日', '一', '二', '三', '四', '五', '六'];
    const el = $('world-date');
    if (el) el.textContent = `${d.getFullYear()} 年 ${d.getMonth() + 1} 月 ${d.getDate()} 日 · 星期${week[d.getDay()]}`;
  }

  /* ---------------- events ---------------- */
  function bindEvents() {
    $('region-tabs').addEventListener('click', ev => {
      const btn = ev.target.closest('[data-region]'); if (!btn) return;
      const v = btn.dataset.region;
      setFilters({ region: v && state.filters.region === v ? '' : v });
    });
    $('world-hours').addEventListener('click', ev => {
      const btn = ev.target.closest('[data-hours]'); if (!btn) return;
      const h = Number(btn.dataset.hours);
      if (h !== Number(state.filters.hours)) setFilters({ hours: h });
    });
    $('world-region-bars').addEventListener('click', ev => {
      const row = ev.target.closest('[data-region]'); if (!row) return;
      if (state.filters.region !== row.dataset.region) setFilters({ region: row.dataset.region });
    });
    $('world-entities').addEventListener('click', ev => {
      const chip = ev.target.closest('[data-entity]'); if (!chip) return;
      const e = chip.dataset.entity;
      setFilters({ q: state.filters.q === e ? '' : e });
    });
    $('world-sources').addEventListener('click', ev => {
      const row = ev.target.closest('[data-source-name]'); if (!row) return;
      const name = row.dataset.sourceName;
      setFilters({ q: state.filters.q === name ? '' : name });
    });
    $('world-feed').addEventListener('click', onFeedClick);
    $('world-more').addEventListener('click', loadMore);
    $('auto-translate-toggle').addEventListener('click', toggleAutoTranslate);

    const doSearch = Pub.debounce(() => {
      const q = $('search').value.trim();
      if (q !== state.filters.q) setFilters({ q });
    }, 420);
    $('search').addEventListener('input', doSearch);
    $('search').addEventListener('keydown', ev => {
      if (ev.key === 'Enter') {
        ev.preventDefault();
        const q = $('search').value.trim();
        if (q !== state.filters.q) setFilters({ q }); else loadAll(true);
      }
      if (ev.key === 'Escape') {
        if ($('search').value) { $('search').value = ''; if (state.filters.q) setFilters({ q: '' }); }
        $('search').blur();
      }
    });
    document.addEventListener('keydown', ev => {
      if (ev.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(ev.target.tagName || '') && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {
        ev.preventDefault(); $('search').focus();
      }
    });
  }

  function setFilters(patch) {
    Object.assign(state.filters, patch);
    if (Object.prototype.hasOwnProperty.call(patch, 'q')) $('search').value = patch.q || '';
    writeURL();
    loadAll(true);
  }

  /* ---------------- data ---------------- */
  async function loadAll(reset) {
    const seq = ++state.loadSeq;
    if (reset) { state.chains = []; state.total = 0; state.hasMore = false; state.searchSummary = null; renderSkeletons(); }
    updateToolbar();
    const h = state.filters.hours > 0 ? state.filters.hours : 0;
    const f = state.filters;
    const facetsAllP = Pub.fetchJSON(`/api/facets?hours=${h}&intl=1`);
    const facetsRegionP = f.region ? Pub.fetchJSON(`/api/facets?hours=${h}&intl=1&region=${encodeURIComponent(f.region)}`) : facetsAllP;
    try {
      const [chainsRes, facetsAll, facetsRegion, trendsRes] = await Promise.all([
        Pub.fetchJSON('/api/chains?' + apiParams({ limit: PAGE_SIZE, offset: 0 }).toString()),
        facetsAllP, facetsRegionP,
        Pub.fetchJSON('/api/trends?hours=168&intl=1'),
      ]);
      if (seq !== state.loadSeq) return;
      state.chains = chainsRes.chains || [];
      state.total = chainsRes.total || 0;
      state.hasMore = !!chainsRes.has_more;
      state.itemsTotal = chainsRes.items_total || 0;
      state.searchSummary = chainsRes.summary || null;
      state.facetsAll = facetsAll; state.facetsRegion = facetsRegion; state.trends = trendsRes;
      renderAll();
    } catch (e) {
      if (seq !== state.loadSeq) return;
      $('world-feed').innerHTML = `<div class="empty-state card-surface"><div class="empty-mark">!</div><h3>加载失败</h3><p>${Pub.esc(e.message || '未知错误')}</p><button class="pill-btn primary" type="button" data-action="retry">重试</button></div>`;
      $('world-results').textContent = '加载出错';
    }
  }

  async function loadMore() {
    if (state.loading || !state.hasMore) return;
    state.loading = true;
    const btn = $('world-more'); btn.disabled = true; btn.textContent = '加载中…';
    const seq = state.loadSeq;
    try {
      const res = await Pub.fetchJSON('/api/chains?' + apiParams({ limit: PAGE_SIZE, offset: state.chains.length }).toString());
      if (seq !== state.loadSeq) return;
      const fresh = res.chains || [];
      state.chains = state.chains.concat(fresh);
      state.total = res.total || state.total;
      state.hasMore = !!res.has_more;
      appendChains(fresh);
      updateToolbar();
    } catch (e) { Pub.toast('加载失败：' + e.message); }
    finally { state.loading = false; btn.disabled = false; btn.textContent = '加载更多情报链'; updateToolbar(); }
  }

  /* ---------------- rendering ---------------- */
  function renderHours() {
    const cur = Number(state.filters.hours);
    $('world-hours').innerHTML = HOURS.map(([v, label]) =>
      `<button type="button" data-hours="${v}" class="${cur === Number(v) ? 'active' : ''}" aria-pressed="${cur === Number(v)}">${label}</button>`
    ).join('');
  }

  function countsByRegion() {
    const map = {};
    ((state.facetsAll && state.facetsAll.regions) || []).forEach(r => { map[r.id] = r.count; });
    return map;
  }

  function renderMeta() {
    const fa = state.facetsAll || { total: 0, sources: [], regions: [] };
    const rc = countsByRegion();
    const activeRegions = Object.values(rc).filter(n => n > 0).length;
    const activeSources = (fa.sources || []).length;
    $('world-hero-meta').textContent = `${windowLabel(state.filters.hours)}窗口 · 国际报道 ${fmtNum(fa.total)} 条 · 活跃国际信源 ${activeSources} 个`;
    let note = `共 ${activeSources} 个活跃国际信源 · ${activeRegions} 个地区有更新 · 不含中国大陆来源`;
    if (!rc['southeast-asia']) note += ' · 东南亚暂无稳定一手 RSS 源';
    $('region-note').textContent = note;
    $('world-region-window').textContent = windowLabel(state.filters.hours);
  }

  function renderRegionTabs() {
    const rc = countsByRegion();
    const fa = state.facetsAll || { total: 0 };
    const cur = state.filters.region;
    let html = `<button type="button" role="tab" class="region-tab ${!cur ? 'active' : ''}" data-region="" aria-selected="${!cur}">全部国际<span>${fa.total || 0}</span></button>`;
    html += (state.meta.regions || []).map(r => {
      const n = rc[r.id] || 0;
      return `<button type="button" role="tab" class="region-tab ${cur === r.id ? 'active' : ''} ${n === 0 ? 'empty' : ''}" data-region="${Pub.esc(r.id)}" aria-selected="${cur === r.id}" title="${Pub.esc(r.en || r.label)}"><span class="region-tab-en">${Pub.esc(r.en || '')}</span>${Pub.esc(r.label)}<span>${n}</span></button>`;
    }).join('');
    $('region-tabs').innerHTML = html;
  }

  function renderRegionBars() {
    const rc = countsByRegion();
    const cur = state.filters.region;
    const rows = (state.meta.regions || []).map(r => ({ id: r.id, label: r.label, count: rc[r.id] || 0 })).sort((a, b) => b.count - a.count);
    const max = Math.max.apply(null, rows.map(r => r.count).concat([1]));
    const shown = rows.filter(r => r.count > 0 || cur === r.id);
    $('world-region-bars').innerHTML = shown.map(r => `<button type="button" class="region-bar-row ${cur === r.id ? 'active' : ''}" data-region="${Pub.esc(r.id)}" title="只看${Pub.esc(r.label)}">
      <span class="topic-line"><span>${Pub.esc(r.label)}</span><span class="muted">${r.count}</span></span>
      <span class="bar"><i style="width:${Math.max(5, Math.round(r.count / max * 100))}%"></i></span>
    </button>`).join('') || '<span class="muted small">暂无地区数据</span>';
  }

  function renderSources() {
    const list = ((state.facetsRegion && state.facetsRegion.sources) || []).slice(0, 12);
    if (!list.length) { $('world-sources').innerHTML = '<span class="muted small">当前地区暂无活跃信源</span>'; return; }
    const max = Math.max.apply(null, list.map(s => s.count).concat([1]));
    const q = (state.filters.q || '').toLowerCase();
    $('world-sources').innerHTML = list.map(s => `<button type="button" class="source-row ${q === s.name.toLowerCase() ? 'active' : ''}" data-source-name="${Pub.esc(s.name)}" title="搜索「${Pub.esc(s.name)}」">
      <span class="topic-line"><span class="source-rank-name">${Pub.esc(s.name)}</span><span class="muted">${s.count}</span></span>
      <span class="bar"><i style="width:${Math.max(5, Math.round(s.count / max * 100))}%"></i></span>
    </button>`).join('');
  }

  function renderEntities() {
    const ents = ((state.trends && state.trends.entities) || []).slice(0, 14);
    if (!ents.length) { $('world-entities').innerHTML = '<span class="muted small">近 7 天暂无主体信号</span>'; return; }
    const q = (state.filters.q || '').toLowerCase();
    $('world-entities').innerHTML = ents.map(e => `<button type="button" class="radar-chip ${q === e.name.toLowerCase() ? 'active' : ''}" data-entity="${Pub.esc(e.name)}" title="${Pub.esc(Pub.entityTypeLabel(e.type))} · 近 7 天 ${e.count} 次">
      <span class="radar-name">${Pub.esc(e.name)}</span><span class="radar-count">${e.count}</span>${e.delta > 0 ? `<span class="delta up">▲${e.delta}</span>` : (e.delta < 0 ? `<span class="delta down">▼${-e.delta}</span>` : '')}</button>`).join('');
  }

  function renderSummary() {
    const box = $('world-summary'); const sum = state.searchSummary;
    if (!sum || !state.filters.q) { box.hidden = true; box.innerHTML = ''; return; }
    const langs = (sum.languages || []).map(l => Pub.langLabel(l)).join('、') || '—';
    const ents = (sum.entities || []).map(e => `<button type="button" class="chip entity-chip" data-entity="${Pub.esc(e.name)}">${Pub.esc(e.name)}<em>${e.count}</em></button>`).join('');
    const topics = (sum.topics || []).map(t => `<a class="chip topic-chip" href="/?topic=${encodeURIComponent(t.label)}">${Pub.esc(t.label)}<em>${t.count}</em></a>`).join('');
    box.hidden = false;
    box.innerHTML = `<div class="sum-head"><div><span class="eyebrow">SEARCH SUMMARY</span><h3>「${Pub.esc(state.filters.q)}」国际搜索汇总</h3></div><span class="muted small">${Pub.esc(windowLabel(state.filters.hours))}窗口${state.filters.region ? ' · ' + Pub.esc(Pub.regionLabel(state.filters.region)) : ''}</span></div>
      <div class="sum-stats"><div><strong>${fmtNum(sum.total)}</strong><span>命中报道</span></div><div><strong>${sum.sources}</strong><span>独立信源</span></div><div><strong>${(sum.languages || []).length}</strong><span>原始语种</span></div><div><strong>${sum.from ? Pub.fmtLocal(sum.from).slice(0, 10) : '—'}</strong><span>窗口内跨度</span></div></div>
      <p class="sum-langs muted small">语种：${Pub.esc(langs)}</p>
      ${topics ? `<div class="sum-row"><span class="sum-label">相关主题</span><div class="chip-cloud">${topics}</div></div>` : ''}
      ${ents ? `<div class="sum-row"><span class="sum-label">相关主体</span><div class="chip-cloud">${ents}</div></div>` : ''}`;
    box.onclick = ev => {
      const e = ev.target.closest('[data-entity]'); if (e) setFilters({ q: e.dataset.entity });
    };
  }

  function rebuildIdMap() {
    state.idMap = new Map();
    state.chains.forEach(c => (c.members || [c.latest]).forEach(m => state.idMap.set(m.id, m)));
  }

  function renderAll() {
    renderMeta(); renderRegionTabs(); renderHours(); renderRegionBars(); renderSources(); renderEntities(); renderSummary(); renderFeed(); updateToolbar();
  }

  function renderSkeletons() {
    const feed = $('world-feed'); if (!feed) return;
    feed.innerHTML = Array.from({ length: 4 }).map(() => `<div class="card skeleton-card" aria-hidden="true"><div class="sk sk-row"></div><div class="sk sk-title"></div><div class="sk sk-title short"></div><div class="sk sk-text"></div><div class="sk sk-text short"></div></div>`).join('');
    $('world-results').textContent = '正在整理国际消息…';
  }

  function memberHTML(m) {
    return `<div class="member" data-desk="${Pub.esc(m.desk)}">
      <time datetime="${Pub.esc(m.published_at)}" title="${Pub.esc(Pub.fmtFull(m.published_at))}">${Pub.esc(Pub.fmtLocal(m.published_at))}</time>
      <a href="${Pub.esc(m.url)}" target="_blank" rel="noopener noreferrer">${Pub.esc(m.title)}</a>
      <span class="member-src">${Pub.esc(m.feed_name)}</span>
    </div>`;
  }

  function chainCardHTML(chain) {
    const it = chain.latest;
    const saved = state.savedIds.has(it.id);
    const members = chain.members || [];
    const otherCount = chain.size - 1;
    const watchBadge = it.watch_hit ? `<span class="watch-badge">★ 关注命中${it.watch_terms && it.watch_terms.length ? ' · ' + Pub.esc(it.watch_terms.join(' / ')) : ''}</span>` : '';
    const chainBadge = chain.size > 1 ? `<span class="chain-badge" title="同一事件的多篇报道">${chain.size} 条进展 · ${chain.source_count} 源</span>` : '';
    const trExist = it.language && !String(it.language).toLowerCase().startsWith('zh');
    const regionLabel = it.region_label || Pub.regionLabel(it.region);
    return `<article class="card chain-card world-card${it.watch_hit ? ' watch-hit' : ''}" data-desk="${Pub.esc(it.desk)}" data-id="${Pub.esc(it.id)}" data-chain="${Pub.esc(chain.cluster_id)}">
      <header class="card-top">
        <div class="card-badges">
          <span class="desk-pill" data-desk="${Pub.esc(it.desk)}"><i></i>${Pub.esc(Pub.deskLabel(it.desk))}</span>
          <span class="type-tag">${Pub.esc(Pub.typeLabel(it.content_type))}</span>
          ${regionLabel ? `<span class="region-pill">${Pub.esc(regionLabel)}</span>` : ''}
          ${chainBadge}${watchBadge}
        </div>
        <div class="card-meta">
          <span class="source-name">${Pub.esc(it.feed_name)}</span>
          <span class="dot-sep">·</span>
          <span class="lang-tag" title="${Pub.esc(Pub.langLabel(it.language))}">${Pub.esc(String(it.language || '').toUpperCase())}</span>
          ${it.country ? `<span class="country-tag" title="地区：${Pub.esc(regionLabel)}">${Pub.esc(it.country)}</span>` : ''}
          <time datetime="${Pub.esc(it.published_at)}" title="${Pub.esc(Pub.fmtFull(it.published_at))}">${Pub.esc(Pub.timeAgo(it.published_at))}</time>
        </div>
      </header>
      <h3 class="card-title"><a href="${Pub.esc(it.url)}" target="_blank" rel="noopener noreferrer">${Pub.esc(it.title)}</a></h3>
      <div class="translation" data-tr-for="${Pub.esc(it.id)}" hidden></div>
      ${it.summary ? `<p class="card-summary">${Pub.esc(it.summary)}</p>` : ''}
      <div class="bg-panel" data-bg-for="${Pub.esc(it.id)}" hidden></div>
      <div class="card-tags">
        ${(it.topics || []).map(t => `<a class="chip topic-chip" href="/?topic=${encodeURIComponent(t)}" title="在情报流中查看该主题">${Pub.esc(Pub.topicLabel(t))}</a>`).join('')}
        ${(it.entities || []).slice(0, 8).map(e => `<button class="chip entity-chip" type="button" data-action="entity" data-entity="${Pub.esc(e)}">${Pub.esc(e)}</button>`).join('')}
      </div>
      <footer class="card-footer">
        <div class="card-actions">
          ${otherCount > 0 ? `<button class="action-btn chain-toggle" type="button" data-action="toggle-chain" aria-expanded="false">展开全部 ${chain.size} 条进展 <span class="chev">▾</span></button>` : ''}
          ${trExist ? `<button class="action-btn tr-btn" type="button" data-action="translate" data-id="${Pub.esc(it.id)}">中译</button>` : ''}
          <button class="action-btn bg-btn" type="button" data-action="background" data-id="${Pub.esc(it.id)}" title="用本机 Ollama 生成背景介绍">背景介绍</button>
          <button class="action-btn share-card-btn" type="button" data-action="share" data-id="${Pub.esc(it.id)}" title="生成分享卡片">分享卡片</button>
          <button class="action-btn" type="button" data-action="copy" data-id="${Pub.esc(it.id)}">复制摘要</button>
        </div>
        <div class="card-actions right">
          <button class="action-btn save-btn${saved ? ' saved' : ''}" type="button" data-action="save" data-id="${Pub.esc(it.id)}" aria-pressed="${saved}">${saved ? '★ 已收藏' : '☆ 收藏'}</button>
        </div>
      </footer>
      ${otherCount > 0 ? `<div class="chain-members" hidden>${members.slice(1).map(memberHTML).join('')}</div>` : ''}
    </article>`;
  }

  function renderFeed() {
    rebuildIdMap();
    const feed = $('world-feed');
    if (!state.chains.length) { feed.innerHTML = emptyStateHTML(); observeAutoTranslate(); return; }
    feed.innerHTML = state.chains.map(chainCardHTML).join('');
    observeAutoTranslate();
  }

  function appendChains(chains) {
    rebuildIdMap();
    const feed = $('world-feed');
    chains.forEach(c => feed.insertAdjacentHTML('beforeend', chainCardHTML(c)));
    observeAutoTranslate();
  }

  function emptyStateHTML() {
    const f = state.filters;
    if (f.region === 'southeast-asia' && !f.q) {
      return `<div class="empty-state card-surface">
        <div class="empty-mark" aria-hidden="true">◇</div>
        <h3>东南亚暂缺稳定一手信源</h3>
        <p>我们探测了 Jakarta Post、CNA、VNExpress、Bangkok Post、The Star 等候选：多数只提供综合生活/娱乐 RSS 或已失效。为保证情报密度与新鲜度，暂不纳入；可在 <code>config/feeds.json</code> 自行添加（方法见 README）。</p>
        <button class="pill-btn primary" type="button" data-action="reset-region">查看全部国际</button>
      </div>`;
    }
    let hint = '当前地区与筛选条件下暂无国际情报。可以放宽时间窗口，或切换到其他地区。';
    if (f.q) hint = `没有找到同时匹配「${Pub.esc(f.q)}」的国际情报。试试更短的关键词、英文原名，或切换到「全部国际」。`;
    return `<div class="empty-state card-surface">
      <div class="empty-mark" aria-hidden="true">◇</div>
      <h3>暂无匹配情报</h3>
      <p>${hint}</p>
      <button class="pill-btn primary" type="button" data-action="reset-all">重置国际筛选</button>
    </div>`;
  }

  function updateToolbar() {
    const info = $('world-results');
    if (state.chains.length || state.total) {
      info.innerHTML = `共 <strong>${fmtNum(state.total)}</strong> 条情报链 · <strong>${fmtNum(state.itemsTotal)}</strong> 条报道 <span class="muted">· ${Pub.esc(windowLabel(state.filters.hours))}窗口${state.filters.region ? ' · ' + Pub.esc(Pub.regionLabel(state.filters.region)) : ''}</span>`;
    } else if (!state.filters.q) {
      info.textContent = '暂无国际情报';
    }
    const more = $('world-more'), end = $('world-end');
    const hasAny = state.chains.length > 0;
    more.hidden = !(state.hasMore && hasAny);
    end.hidden = !(hasAny && !state.hasMore);
    if (state.hasMore && hasAny) more.textContent = `加载更多情报链（已显示 ${state.chains.length} / ${state.total}）`;
    if (hasAny && !state.hasMore) end.textContent = `— 已显示全部 ${state.chains.length} 条情报链 / ${fmtNum(state.itemsTotal)} 条报道 —`;
    // search summary / region tabs / sources active states are rerendered by renderAll; keep counts light
  }

  /* ---------------- feed actions ---------------- */
  async function onFeedClick(ev) {
    const btn = ev.target.closest('[data-action]'); if (!btn) return;
    const action = btn.dataset.action;
    const card = btn.closest('.card');
    if (action === 'retry') { loadAll(true); return; }
    if (action === 'reset-all') { setFilters({ region: '', q: '' }); return; }
    if (action === 'reset-region') { setFilters({ region: '' }); return; }
    if (action === 'toggle-chain') {
      const box = card.querySelector('.chain-members'); if (!box) return;
      const willOpen = box.hidden;
      box.hidden = !willOpen;
      btn.setAttribute('aria-expanded', String(willOpen));
      btn.classList.toggle('open', willOpen);
      btn.innerHTML = (willOpen ? '收起进展 ' : `展开全部 ${card.querySelectorAll('.member').length + 1} 条进展 `) + '<span class="chev">▾</span>';
      return;
    }
    if (action === 'entity') {
      const e = btn.dataset.entity;
      setFilters({ q: state.filters.q === e ? '' : e });
      return;
    }
    if (action === 'save') { await toggleSave(btn.dataset.id); return; }
    if (action === 'copy') {
      const it = state.idMap.get(btn.dataset.id); if (!it) return;
      const text = `${it.title}\n${it.summary ? it.summary + '\n' : ''}${it.feed_name} · ${Pub.fmtLocal(it.published_at)}\n${it.url}`;
      const ok = await Pub.copy(text);
      Pub.toast(ok ? '已复制摘要' : '复制失败，请手动复制');
      return;
    }
    if (action === 'translate') { await manualTranslate(card, btn); return; }
    if (action === 'background') { await toggleBackground(card, btn); return; }
    if (action === 'share') { openShareCardFromCard(card, btn); }
  }

  function openShareCardFromCard(card, btn) {
    if (!window.ShareCard) { Pub.toast('分享卡片脚本未加载'); return; }
    const id = btn && btn.dataset.id;
    const it = (state.idMap && state.idMap.get(id)) || {};
    const titleEl = card && card.querySelector('.card-title a');
    const sumEl = card && card.querySelector('.card-summary');
    const title = (titleEl && titleEl.textContent.trim()) || it.title || '';
    const summary = (sumEl && sumEl.textContent.trim()) || it.summary || '';
    const desk = Pub.deskLabel ? Pub.deskLabel(it.desk) : '';
    const ctype = Pub.typeLabel ? Pub.typeLabel(it.content_type) : '';
    window.ShareCard.open({
      site: '书影 · BOOKS & SCREEN INTEL', stamp: 'PUBLISHING INTELLIGENCE · SHARE', accent: '#d9a441',
      badge: [desk, ctype].filter(Boolean).join(' · '),
      title: title, summary: summary, source: it.feed_name || '', time: it.published_at || '',
      tags: (it.topics || []).slice(0, 5).map(t => (Pub.topicLabel ? Pub.topicLabel(t) : t)),
      url: it.url || '', note: '机器翻译 / 摘要仅供参考，请以原文为准',
    });
  }

  async function toggleBackground(card, btn) {
    const id = btn && btn.dataset.id;
    if (!id || !card) return;
    const panel = card.querySelector('.bg-panel');
    if (!panel) return;
    if (panel.dataset.loaded === '1') {
      panel.hidden = !panel.hidden;
      btn.textContent = panel.hidden ? '背景介绍' : '收起背景';
      return;
    }
    if (btn.dataset.loading === '1') return;
    btn.dataset.loading = '1';
    btn.textContent = '生成中…';
    panel.hidden = false;
    panel.innerHTML = '<span class="bg-loading">正在用本机 Ollama 生成背景介绍…</span>';
    try {
      const res = await Pub.fetchJSON('/api/background?id=' + encodeURIComponent(id));
      if (res && res.ok && res.background) {
        panel.dataset.loaded = '1';
        panel.innerHTML = '<span class="bg-label">背景介绍</span>' + Pub.esc(res.background);
        btn.textContent = '收起背景';
      } else {
        panel.innerHTML = '<span class="bg-error">背景介绍生成失败：' + Pub.esc((res && (res.error || res.detail)) || '未知错误') + '</span>';
        btn.textContent = '重试背景';
      }
    } catch (e) {
      panel.innerHTML = '<span class="bg-error">背景介绍生成失败：' + Pub.esc((e && e.message) || '网络错误') + '</span>';
      btn.textContent = '重试背景';
    } finally {
      btn.dataset.loading = '0';
    }
  }

  async function toggleSave(id) {
    if (!id) return;
    const saved = state.savedIds.has(id);
    try {
      const res = saved
        ? await Pub.fetchJSON('/api/save?id=' + encodeURIComponent(id), { method: 'DELETE' })
        : await Pub.fetchJSON('/api/save', { method: 'POST', headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' }, body: JSON.stringify({ id }) });
      state.savedIds = new Set(res.saved || []);
      Pub.toast(saved ? '已取消收藏' : '已收藏');
      document.querySelectorAll(`.save-btn[data-id="${cssEscape(id)}"]`).forEach(b => {
        const isSaved = state.savedIds.has(id);
        b.classList.toggle('saved', isSaved);
        b.setAttribute('aria-pressed', String(isSaved));
        b.textContent = isSaved ? '★ 已收藏' : '☆ 收藏';
      });
    } catch (e) { Pub.toast('操作失败：' + e.message); }
  }
  function cssEscape(v) { return (window.CSS && CSS.escape) ? CSS.escape(v) : String(v).replace(/["\\]/g, '\\$&'); }

  /* ---------------- translation ---------------- */
  function toggleAutoTranslate() {
    state.autoTranslate = !state.autoTranslate;
    localStorage.setItem('pubintel:autoTranslate', state.autoTranslate ? '1' : '0');
    applyAutoTranslateUI();
    if (!state.autoTranslate && state.io) {
      state.io.disconnect(); state.io = null;
      document.querySelectorAll('.translation[data-mode="auto"]').forEach(b => { b.hidden = true; });
      document.querySelectorAll('.card.chain-card').forEach(c => { delete c.dataset.autoDone; });
    } else if (state.autoTranslate) {
      observeAutoTranslate();
      Pub.toast('已开启自动中译（仅标题，机器翻译）');
    }
  }
  function applyAutoTranslateUI() {
    const btn = $('auto-translate-toggle'); if (!btn) return;
    btn.classList.toggle('active', state.autoTranslate);
    btn.setAttribute('aria-pressed', String(state.autoTranslate));
  }
  function observeAutoTranslate() {
    if (!state.autoTranslate) return;
    if (!state.io) {
      state.io = new IntersectionObserver(entries => {
        entries.forEach(en => { if (en.isIntersecting) { state.io.unobserve(en.target); autoTranslateCard(en.target); } });
      }, { rootMargin: '140px 0px' });
    }
    document.querySelectorAll('.card.chain-card:not([data-auto-done])').forEach(c => state.io.observe(c));
  }
  async function autoTranslateCard(card) {
    if (!state.autoTranslate || card.dataset.autoDone) return;
    const item = state.idMap.get(card.dataset.id); if (!item) return;
    const lang = String(item.language || '').toLowerCase();
    if (lang.startsWith('zh')) { card.dataset.autoDone = '1'; return; }
    const box = card.querySelector('.translation');
    if (box && box.dataset.mode === 'manual') { card.dataset.autoDone = '1'; return; }
    card.dataset.autoDone = '1';
    try {
      const tr = await translateText(item.title, item.language);
      if (!state.autoTranslate || !tr || !card.isConnected) return;
      const b = card.querySelector('.translation'); if (!b || b.dataset.mode === 'manual') return;
      b.innerHTML = `<p class="tr-line"><span class="tr-label">中译</span>${Pub.esc(tr)}</p>`;
      b.hidden = false; b.dataset.mode = 'auto';
    } catch (e) { /* silent */ }
  }
  async function manualTranslate(card, btn) {
    const item = state.idMap.get(card.dataset.id); if (!item) return;
    const box = card.querySelector('.translation'); if (!box) return;
    if (box.dataset.mode === 'manual' && !box.hidden) { box.hidden = true; box.dataset.mode = ''; btn.textContent = '中译'; return; }
    if (String(item.language || '').toLowerCase().startsWith('zh')) { Pub.toast('原文已是中文'); return; }
    const old = btn.textContent; btn.disabled = true; btn.textContent = '翻译中…';
    try {
      const [t1, t2] = await Promise.all([translateText(item.title, item.language), item.summary ? translateText(item.summary, item.language) : Promise.resolve('')]);
      if (!t1 && !t2) throw new Error('翻译服务无返回');
      box.innerHTML = (t1 ? `<p class="tr-line"><span class="tr-label">中译</span>${Pub.esc(t1)}</p>` : '') +
        (t2 ? `<p class="tr-summary">${Pub.esc(t2)}</p>` : '') + '<p class="tr-note">机器翻译 · 仅作参考</p>';
      box.hidden = false; box.dataset.mode = 'manual'; btn.textContent = '收起中译';
    } catch (e) { Pub.toast('翻译失败：' + e.message); btn.textContent = old; }
    finally { btn.disabled = false; }
  }
  function translateText(text, sourceLang) {
    const key = String(text || '').trim();
    if (!key) return Promise.resolve('');
    if (state.transCache[key]) return Promise.resolve(state.transCache[key]);
    if (state.transInflight.has(key)) return state.transInflight.get(key);
    const p = new Promise((resolve, reject) => {
      state.transQueue.push({ text: key, source: sourceLang || '', resolve, reject });
      pumpTranslateQueue();
    });
    state.transInflight.set(key, p);
    p.then(tr => { if (tr) { state.transCache[key] = tr; saveCache(); } }).catch(() => {}).finally(() => state.transInflight.delete(key));
    return p;
  }
  function pumpTranslateQueue() {
    while (state.transActive < 2 && state.transQueue.length) {
      const job = state.transQueue.shift(); state.transActive++;
      Pub.fetchJSON('/api/translate', {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
        body: JSON.stringify({ text: job.text, target: 'zh-CN', source: job.source || '' }),
      }).then(res => job.resolve((res && res.translated) || '')).catch(err => job.reject(err)).finally(() => { state.transActive--; pumpTranslateQueue(); });
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
