/* 书影 · 出版物情报站 — 首页情报流 */
(function () {
  'use strict';

  const Pub = window.Pub;
  const $ = id => document.getElementById(id);
  const PAGE_SIZE = 20;
  const HOURS_OPTIONS = [['24', '24 小时'], ['72', '3 天'], ['168', '7 天'], ['720', '30 天'], ['0', '全部']];

  const state = {
    filters: { hours: 72, desk: '', topic: '', type: '', lang: '', source: '', region: '', q: '', watch: false, saved: false },
    meta: null, facets: null, stats: null, trends: null,
    chains: [], total: 0, hasMore: false, itemsTotal: 0, searchSummary: null,
    loading: false, loadSeq: 0, idMap: new Map(),
    watchTerms: [], savedIds: new Set(),
    autoTranslate: false, transCache: readCache(), transQueue: [], transActive: 0, transInflight: new Map(),
    io: null, pollTimer: null, wasRunning: false, seenFinished: null,
    showAllSources: false,
  };

  function readCache() {
    try { return JSON.parse(localStorage.getItem('pubintel:trCache') || '{}') || {}; } catch (e) { return {}; }
  }
  function saveCache() {
    try {
      const keys = Object.keys(state.transCache);
      if (keys.length > 450) keys.slice(0, keys.length - 400).forEach(k => delete state.transCache[k]);
      localStorage.setItem('pubintel:trCache', JSON.stringify(state.transCache));
    } catch (e) { /* ignore */ }
  }
  function fmtNum(n) { return typeof n === 'number' ? n.toLocaleString('zh-CN') : (n == null ? '–' : String(n)); }
  function windowLabel(h) {
    const map = { 24: '24 小时', 72: '3 天', 168: '7 天', 720: '30 天' };
    if (!h) return '全部时间';
    return map[Number(h)] || `${h} 小时`;
  }

  /* ---------------- URL state ---------------- */
  function readURL() {
    const p = new URLSearchParams(location.search);
    const f = state.filters;
    if (p.has('hours')) {
      const h = parseFloat(p.get('hours'));
      if (!isNaN(h) && h >= 0) f.hours = h;
    }
    ['desk', 'topic', 'type', 'lang', 'q', 'region'].forEach(k => { if (p.has(k)) f[k] = p.get(k) || ''; });
    if (p.has('source')) f.source = p.get('source') || '';
    f.watch = p.get('watch') === '1';
    f.saved = p.get('saved') === '1';
  }
  function writeURL() {
    const p = new URLSearchParams();
    const f = state.filters;
    if (Number(f.hours) !== 72) p.set('hours', String(f.hours));
    if (f.desk) p.set('desk', f.desk);
    if (f.region) p.set('region', f.region);
    if (f.topic) p.set('topic', f.topic);
    if (f.type) p.set('type', f.type);
    if (f.lang) p.set('lang', f.lang);
    if (f.source) p.set('source', f.source);
    if (f.q) p.set('q', f.q);
    if (f.watch) p.set('watch', '1');
    if (f.saved) p.set('saved', '1');
    const qs = p.toString();
    history.replaceState(null, '', qs ? '?' + qs : location.pathname);
  }
  function apiParams(extra) {
    const p = new URLSearchParams();
    const f = state.filters;
    if (f.hours > 0) p.set('hours', String(f.hours));
    if (f.desk) p.set('desk', f.desk);
    if (f.region) p.set('region', f.region);
    if (f.topic) p.set('topic', f.topic);
    if (f.type) p.set('type', f.type);
    if (f.lang) p.set('lang', f.lang);
    if (f.source) p.set('source', f.source);
    if (f.q) p.set('q', f.q);
    if (f.watch) p.set('watch', '1');
    if (f.saved) p.set('saved', '1');
    if (extra) Object.keys(extra).forEach(k => p.set(k, extra[k]));
    return p;
  }

  /* ---------------- boot ---------------- */
  async function init() {
    Pub.startClock();
    renderHeroDate();
    // 默认开启自动中译；用户手动关闭后写 '0' 才保持关闭（2026-12-20）
    state.autoTranslate = localStorage.getItem('pubintel:autoTranslate') !== '0';
    applyAutoTranslateUI();
    readURL();
    $('search').value = state.filters.q || '';
    bindEvents();
    renderSkeletons();
    try {
      const [meta, watch] = await Promise.all([Pub.fetchJSON('/api/meta'), Pub.fetchJSON('/api/watchlist')]);
      state.meta = meta;
      Pub.applyMeta(meta);
      state.watchTerms = watch.terms || [];
      state.savedIds = new Set(watch.saved || []);
      renderRail();
      renderWatchTerms();
      await pollStatus(true);
      await refreshAll(true);
    } catch (e) {
      renderFatal(e);
    }
    setInterval(() => pollStatus(false), 30000);
  }

  function renderHeroDate() {
    const d = new Date();
    const week = ['日', '一', '二', '三', '四', '五', '六'];
    const el = $('hero-date');
    if (el) el.textContent = `${d.getFullYear()} 年 ${d.getMonth() + 1} 月 ${d.getDate()} 日 · 星期${week[d.getDay()]}`;
  }

  /* ---------------- events ---------------- */
  function bindEvents() {
    const rail = $('rail');
    rail.addEventListener('click', ev => {
      const btn = ev.target.closest('[data-hours],[data-region],[data-desk],[data-type],[data-topic],[data-lang],[data-source]');
      if (!btn) return;
      if (btn.dataset.hours !== undefined) {
        updateFilter({ hours: Number(btn.dataset.hours) });
      } else if (btn.dataset.region !== undefined) {
        const v = btn.dataset.region;
        updateFilter({ region: state.filters.region === v ? '' : v });
      } else if (btn.dataset.desk !== undefined) {
        const v = btn.dataset.desk;
        updateFilter({ desk: v && state.filters.desk !== v ? v : (v ? '' : '') });
      } else if (btn.dataset.type !== undefined) {
        const v = btn.dataset.type;
        updateFilter({ type: state.filters.type === v ? '' : v });
      } else if (btn.dataset.topic !== undefined) {
        const v = btn.dataset.topic;
        updateFilter({ topic: state.filters.topic === v ? '' : v });
      } else if (btn.dataset.lang !== undefined) {
        const v = btn.dataset.lang;
        updateFilter({ lang: state.filters.lang === v ? '' : v });
      } else if (btn.dataset.source !== undefined) {
        const v = btn.dataset.source;
        updateFilter({ source: state.filters.source === v ? '' : v });
      }
      closeRail();
    });

    $('reset-filters').addEventListener('click', resetAllFilters);
    $('source-more').addEventListener('click', () => {
      state.showAllSources = !state.showAllSources;
      renderRail();
    });

    $('watch-only-btn').addEventListener('click', () => updateFilter({ watch: !state.filters.watch }));
    $('saved-only-btn').addEventListener('click', () => updateFilter({ saved: !state.filters.saved }));

    const doSearch = Pub.debounce(() => {
      const q = $('search').value.trim();
      if (q !== state.filters.q) updateFilter({ q });
    }, 420);
    $('search').addEventListener('input', doSearch);
    $('search').addEventListener('keydown', ev => {
      if (ev.key === 'Enter') {
        ev.preventDefault();
        const q = $('search').value.trim();
        if (q !== state.filters.q) updateFilter({ q }); else refreshAll(true);
      }
      if (ev.key === 'Escape') {
        if ($('search').value) { $('search').value = ''; if (state.filters.q) updateFilter({ q: '' }); }
        $('search').blur();
      }
    });
    document.addEventListener('keydown', ev => {
      if (ev.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(ev.target.tagName || '') && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {
        ev.preventDefault();
        $('search').focus();
      }
    });

    $('radar-chips').addEventListener('click', ev => {
      const chip = ev.target.closest('[data-entity]');
      if (!chip) return;
      const e = chip.dataset.entity;
      updateFilter({ q: state.filters.q === e ? '' : e });
    });
    $('entity-board').addEventListener('click', ev => {
      const row = ev.target.closest('[data-entity]');
      if (!row) return;
      const e = row.dataset.entity;
      updateFilter({ q: state.filters.q === e ? '' : e });
    });

    $('active-filters').addEventListener('click', ev => {
      const chip = ev.target.closest('[data-clear]');
      if (!chip) return;
      const key = chip.dataset.clear;
      if (key === 'watch') updateFilter({ watch: false });
      else if (key === 'saved') updateFilter({ saved: false });
      else if (key === 'q') updateFilter({ q: '' });
      else if (key === 'hours') updateFilter({ hours: 72 });
      else updateFilter({ [key]: '' });
    });

    $('feed').addEventListener('click', onFeedClick);

    $('load-more').addEventListener('click', loadMore);
    $('refresh-btn').addEventListener('click', manualRefresh);
    $('auto-translate-toggle').addEventListener('click', toggleAutoTranslate);

    $('watch-form').addEventListener('submit', async ev => {
      ev.preventDefault();
      const input = $('watch-input');
      const term = input.value.trim();
      if (!term) return;
      try {
        const res = await Pub.fetchJSON('/api/watchlist', {
          method: 'POST', headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
          body: JSON.stringify({ term }),
        });
        state.watchTerms = res.terms || [];
        input.value = '';
        renderWatchTerms();
        Pub.toast(`已关注「${term}」`);
        await refreshAll(true);
      } catch (e) { Pub.toast('添加失败：' + e.message); }
    });
    $('watch-terms').addEventListener('click', async ev => {
      const btn = ev.target.closest('[data-remove-term]');
      if (!btn) return;
      const term = btn.dataset.removeTerm;
      try {
        const res = await Pub.fetchJSON('/api/watchlist?term=' + encodeURIComponent(term), { method: 'DELETE' });
        state.watchTerms = res.terms || [];
        renderWatchTerms();
        await refreshAll(true);
      } catch (e) { Pub.toast('移除失败：' + e.message); }
    });

    $('rail-toggle').addEventListener('click', openRail);
    $('rail-close').addEventListener('click', closeRail);
    $('rail-backdrop').addEventListener('click', closeRail);
  }

  function openRail() {
    $('rail').classList.add('open');
    $('rail-backdrop').hidden = false;
    document.body.classList.add('rail-open');
  }
  function closeRail() {
    $('rail').classList.remove('open');
    $('rail-backdrop').hidden = true;
    document.body.classList.remove('rail-open');
  }

  function resetAllFilters() {
    state.filters = { hours: 72, desk: '', topic: '', type: '', lang: '', source: '', region: '', q: '', watch: false, saved: false };
    $('search').value = '';
    writeURL();
    refreshAll(true);
  }

  function updateFilter(patch) {
    Object.assign(state.filters, patch);
    if (Object.prototype.hasOwnProperty.call(patch, 'q')) $('search').value = patch.q || '';
    writeURL();
    refreshAll(true);
  }

  /* ---------------- data ---------------- */
  async function refreshAll(reset) {
    if (reset) { state.chains = []; state.total = 0; state.hasMore = false; state.searchSummary = null; }
    const seq = ++state.loadSeq;
    if (reset) renderSkeletons();
    updateToolbar();
    const h = state.filters.hours > 0 ? state.filters.hours : 0;
    try {
      const [chainsRes, facetsRes, statsRes, trendsRes] = await Promise.all([
        Pub.fetchJSON('/api/chains?' + apiParams({ limit: PAGE_SIZE, offset: 0 }).toString()),
        Pub.fetchJSON('/api/facets?hours=' + h),
        Pub.fetchJSON('/api/stats?hours=' + h),
        Pub.fetchJSON('/api/trends?hours=168'),
      ]);
      if (seq !== state.loadSeq) return;
      state.facets = facetsRes;
      state.stats = statsRes;
      state.trends = trendsRes;
      state.chains = chainsRes.chains || [];
      state.total = chainsRes.total || 0;
      state.hasMore = !!chainsRes.has_more;
      state.itemsTotal = chainsRes.items_total || 0;
      state.searchSummary = chainsRes.summary || null;
      renderAll();
    } catch (e) {
      if (seq !== state.loadSeq) return;
      renderFeedError(e);
    }
  }

  async function loadMore() {
    if (state.loading || !state.hasMore) return;
    state.loading = true;
    const btn = $('load-more');
    btn.disabled = true; btn.textContent = '加载中…';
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
    } catch (e) {
      Pub.toast('加载失败：' + e.message);
    } finally {
      state.loading = false;
      btn.disabled = false;
      btn.textContent = '加载更多情报链';
      updateToolbar();
    }
  }

  /* ---------------- status ---------------- */
  async function pollStatus(initial) {
    clearTimeout(state.pollTimer);
    try {
      const data = await Pub.fetchJSON('/api/status');
      const st = data.status || {};
      const last = data.last_ingest || st.last_summary || null;
      renderLiveStatus(st, last);
      const finished = (last && last.finished_at) || '';
      if (st.running) {
        state.wasRunning = true;
        state.pollTimer = setTimeout(() => pollStatus(false), 1500);
        return;
      }
      if (state.wasRunning && !initial) {
        state.wasRunning = false;
        Pub.toast(last ? `同步完成：新增 ${last.new_items || 0} 条 · 失败 ${last.failed || 0} 源` : '同步完成');
        await reloadAfterIngest();
        state.seenFinished = finished;
        return;
      }
      if (!initial && finished && state.seenFinished !== null && finished !== state.seenFinished) {
        await reloadAfterIngest();
      }
      state.seenFinished = finished;
    } catch (e) {
      const label = $('live-label'); if (label) label.textContent = '离线';
      const el = $('live-status'); if (el) el.className = 'live-status err';
      $('hero-ingest').textContent = '无法连接本地服务，请确认服务进程是否在运行。';
    }
  }

  async function reloadAfterIngest() {
    try {
      const watch = await Pub.fetchJSON('/api/watchlist');
      state.watchTerms = watch.terms || [];
      state.savedIds = new Set(watch.saved || []);
      renderWatchTerms();
    } catch (e) { /* ignore */ }
    await refreshAll(true);
  }

  function renderLiveStatus(st, last) {
    const el = $('live-status'), label = $('live-label'), hero = $('hero-ingest');
    el.classList.remove('running', 'ok', 'err');
    if (st.running) {
      el.classList.add('running');
      const prog = st.total ? `${st.processed || 0}/${st.total}` : '';
      label.textContent = '同步中' + (prog ? ' ' + prog : '');
      hero.textContent = `后台同步中：已处理 ${st.processed || 0} / ${st.total || 0} 个信源 · 新增 ${st.new_items || 0} 条…`;
    } else if (st.no_fetch) {
      el.classList.add('ok');
      label.textContent = '只读模式';
      hero.textContent = last
        ? `只读模式（PUB_NO_FETCH）· 最近数据 ${Pub.fmtLocal(last.finished_at)}`
        : '只读模式（PUB_NO_FETCH）· 后台抓取已关闭';
    } else if (last && last.finished_at) {
      el.classList.add((last.failed || 0) > 0 && !(last.ok > 0) ? 'err' : 'ok');
      label.textContent = '已同步 ' + Pub.fmtLocal(last.finished_at).slice(6);
      hero.textContent = `最近同步 ${Pub.fmtLocal(last.finished_at)} · 成功 ${last.ok || 0} · 失败 ${last.failed || 0} · 新增 ${last.new_items || 0} 条`;
    } else {
      el.classList.add('running');
      label.textContent = '等待同步';
      hero.textContent = '等待首次同步…';
    }
  }

  async function manualRefresh() {
    const btn = $('refresh-btn');
    if (btn.disabled) return;
    btn.classList.add('spinning'); btn.disabled = true;
    try {
      const res = await Pub.fetchJSON('/api/refresh', {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' }, body: '{}',
      });
      if (res.started) { Pub.toast('已开始同步全部信源…'); state.wasRunning = true; pollStatus(false); }
      else if (res.reason === 'already_running') { Pub.toast('同步正在进行中…'); pollStatus(false); }
      else if (res.reason === 'fetch_disabled') { Pub.toast('当前为离线只读模式（PUB_NO_FETCH）'); }
    } catch (e) {
      Pub.toast('刷新失败：' + e.message);
    } finally {
      setTimeout(() => { btn.classList.remove('spinning'); btn.disabled = false; }, 900);
    }
  }

  /* ---------------- rendering: rail ---------------- */
  function renderRail() {
    const meta = state.meta; if (!meta) return;
    const f = state.filters;
    const fc = state.facets || { desks: [], topics: [], languages: [], content_types: [], sources: [], regions: [], total: 0 };
    const countOf = (list, id) => { const x = (list || []).find(v => v.id === id); return x ? x.count : 0; };

    $('hours-filter').innerHTML = HOURS_OPTIONS.map(([v, label]) =>
      `<button type="button" data-hours="${v}" class="${Number(f.hours) === Number(v) ? 'active' : ''}" aria-pressed="${Number(f.hours) === Number(v)}">${label}</button>`
    ).join('');

    const regionEl = $('region-filter');
    if (regionEl) {
      const regions = (meta.regions || []).map(r => ({ id: r.id, label: r.label, count: countOf(fc.regions, r.id) }));
      let regHtml = `<button type="button" class="option compact-opt ${!f.region ? 'active' : ''}" data-region=""><span class="opt-name">全部地区</span><span class="opt-count">${fc.total || 0}</span></button>`;
      regHtml += regions.filter(r => r.count > 0 || f.region === r.id).map(r =>
        `<button type="button" class="option compact-opt ${f.region === r.id ? 'active' : ''}" data-region="${Pub.esc(r.id)}"><span class="opt-name">${Pub.esc(r.label)}</span><span class="opt-count">${r.count}</span></button>`
      ).join('');
      regionEl.innerHTML = regHtml;
    }

    const desks = meta.desks.map(d => ({ id: d.id, label: d.label, count: countOf(fc.desks, d.id) }));
    let deskHtml = `<button type="button" class="option ${!f.desk ? 'active' : ''}" data-desk=""><span class="dot all"></span><span class="opt-name">全部板块</span><span class="opt-count">${fc.total || 0}</span></button>`;
    deskHtml += desks.map(d =>
      `<button type="button" class="option ${f.desk === d.id ? 'active' : ''}" data-desk="${Pub.esc(d.id)}"><span class="dot" data-desk="${Pub.esc(d.id)}"></span><span class="opt-name">${Pub.esc(d.label)}</span><span class="opt-count">${d.count}</span></button>`
    ).join('');
    $('desk-filter').innerHTML = deskHtml;

    let typeHtml = `<button type="button" class="option compact-opt ${!f.type ? 'active' : ''}" data-type=""><span class="opt-name">全部形态</span><span class="opt-count">${fc.total || 0}</span></button>`;
    typeHtml += meta.content_types.map(t => {
      const c = countOf(fc.content_types, t.id);
      return `<button type="button" class="option compact-opt ${f.type === t.id ? 'active' : ''}" data-type="${Pub.esc(t.id)}"><span class="opt-name">${Pub.esc(t.label)}</span><span class="opt-count">${c}</span></button>`;
    }).join('');
    $('type-filter').innerHTML = typeHtml;

    const topics = meta.topics.slice().sort((a, b) => countOf(fc.topics, b.id) - countOf(fc.topics, a.id));
    $('topic-filter').innerHTML = topics.filter(t => countOf(fc.topics, t.id) > 0 || f.topic === t.id).map(t => {
      const c = countOf(fc.topics, t.id);
      return `<button type="button" class="chip ${f.topic === t.id ? 'active' : ''}" data-topic="${Pub.esc(t.id)}">${Pub.esc(t.label)}<em>${c}</em></button>`;
    }).join('') || '<span class="muted small">暂无主题数据</span>';

    const langs = meta.languages.slice().sort((a, b) => countOf(fc.languages, b.id) - countOf(fc.languages, a.id));
    $('lang-filter').innerHTML = langs.filter(l => countOf(fc.languages, l.id) > 0 || f.lang === l.id).map(l => {
      const c = countOf(fc.languages, l.id);
      return `<button type="button" class="chip ${f.lang === l.id ? 'active' : ''}" data-lang="${Pub.esc(l.id)}">${Pub.esc(l.label)}<em>${c}</em></button>`;
    }).join('') || '<span class="muted small">暂无语言数据</span>';

    const sources = (fc.sources || []).slice();
    if (f.source && !sources.some(s => s.id === f.source)) {
      const metaFeed = (fc.sources || []).find(s => s.id === f.source);
      if (metaFeed) sources.unshift(metaFeed);
    }
    const limit = state.showAllSources ? sources.length : 12;
    const shown = sources.slice(0, limit);
    if (f.source && !shown.some(s => s.id === f.source)) {
      const sel = sources.find(s => s.id === f.source);
      if (sel) shown.unshift(sel);
    }
    $('source-filter').innerHTML = `<button type="button" class="option compact-opt ${!f.source ? 'active' : ''}" data-source=""><span class="opt-name">全部信源</span><span class="opt-count">${sources.length}</span></button>` +
      shown.map(s => `<button type="button" class="option compact-opt source-opt ${f.source === s.id ? 'active' : ''}" data-source="${Pub.esc(s.id)}" title="${Pub.esc(s.name)}"><span class="opt-name">${Pub.esc(s.name)}</span><span class="opt-count">${s.count}</span></button>`).join('');
    const moreBtn = $('source-more');
    if (sources.length > 12) {
      moreBtn.hidden = false;
      moreBtn.textContent = state.showAllSources ? '收起信源列表' : `展开全部信源（${sources.length}）`;
    } else { moreBtn.hidden = true; }
  }

  /* ---------------- rendering: kpis / radar / boards ---------------- */
  function renderKpis() {
    const s = state.stats || {};
    $('kpi-articles').textContent = fmtNum(s.articles);
    $('kpi-articles-sub').textContent = `${windowLabel(state.filters.hours)}窗口 · 条报道`;
    $('kpi-chains').textContent = fmtNum(s.chains);
    $('kpi-sources').textContent = fmtNum(s.sources);
    $('kpi-sources-sub').textContent = `家媒体 / 机构在本窗口活跃`;
    $('kpi-watch').textContent = fmtNum(s.watch_hits);
    $('kpi-watch-sub').textContent = `我的关注 ${state.watchTerms.length} 个关键词`;
  }

  function renderRadar() {
    const tr = state.trends; if (!tr) return;
    const q = (state.filters.q || '').toLowerCase();
    const list = (tr.entities || []).slice(0, 12);
    if (!list.length) { $('radar-chips').innerHTML = '<span class="muted small">近 7 天暂无足够实体信号</span>'; return; }
    $('radar-chips').innerHTML = list.map(e => {
      const active = q && e.name.toLowerCase() === q;
      const delta = e.delta > 0 ? `<span class="delta up">▲${e.delta}</span>` : (e.delta < 0 ? `<span class="delta down">▼${-e.delta}</span>` : '');
      return `<button type="button" class="radar-chip ${active ? 'active' : ''}" data-entity="${Pub.esc(e.name)}" title="${Pub.esc(Pub.entityTypeLabel(e.type))} · 近7天 ${e.count} 次，前7天 ${e.prev} 次">
        <span class="radar-name">${Pub.esc(e.name)}</span><span class="radar-count">${e.count}</span>${delta}
      </button>`;
    }).join('');
  }

  function renderBoards() {
    const tr = state.trends || { entities: [], topics: [] };
    const q = (state.filters.q || '').toLowerCase();
    const ents = (tr.entities || []).slice(0, 9);
    if (!ents.length) {
      $('entity-board').innerHTML = '<span class="muted small">暂无主体信号</span>';
    } else {
      const max = Math.max.apply(null, ents.map(e => e.count).concat([1]));
      $('entity-board').innerHTML = ents.map(e => {
        const active = q && e.name.toLowerCase() === q;
        const delta = e.delta > 0 ? `<span class="delta up">+${e.delta}</span>` : (e.delta < 0 ? `<span class="delta down">${e.delta}</span>` : '');
        return `<button type="button" class="entity-row ${active ? 'active' : ''}" data-entity="${Pub.esc(e.name)}">
          <span class="entity-line"><span class="entity-name">${Pub.esc(e.name)}</span><span class="entity-meta">${Pub.esc(Pub.entityTypeLabel(e.type))} · ${e.count}${delta}</span></span>
          <span class="bar"><i style="width:${Math.max(6, Math.round(e.count / max * 100))}%"></i></span>
        </button>`;
      }).join('');
    }
    const tps = (tr.topics || []).slice(0, 8);
    if (!tps.length) {
      $('topic-board').innerHTML = '<span class="muted small">暂无主题信号</span>';
    } else {
      const maxT = Math.max.apply(null, tps.map(t => t.count).concat([1]));
      $('topic-board').innerHTML = tps.map(t => `<div class="topic-row">
        <span class="topic-line"><span>${Pub.esc(t.label)}</span><span class="muted">${t.count}</span></span>
        <span class="bar"><i style="width:${Math.max(6, Math.round(t.count / maxT * 100))}%"></i></span>
      </div>`).join('');
    }
  }

  /* ---------------- rendering: feed ---------------- */
  function rebuildIdMap() {
    state.idMap = new Map();
    state.chains.forEach(c => (c.members || [c.latest]).forEach(m => state.idMap.set(m.id, m)));
  }

  function renderAll() {
    renderRail();
    renderKpis();
    renderRadar();
    renderBoards();
    renderFeed();
    renderSearchSummary();
    renderActiveFilters();
    updateToolbar();
  }

  function renderSkeletons() {
    const feed = $('feed'); if (!feed) return;
    feed.innerHTML = Array.from({ length: 4 }).map(() => `<div class="card skeleton-card" aria-hidden="true">
      <div class="sk sk-row"></div><div class="sk sk-title"></div><div class="sk sk-title short"></div><div class="sk sk-text"></div><div class="sk sk-text short"></div>
    </div>`).join('');
    $('results-info').textContent = '正在整理情报…';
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
    return `<article class="card chain-card${it.watch_hit ? ' watch-hit' : ''}" data-desk="${Pub.esc(it.desk)}" data-id="${Pub.esc(it.id)}" data-chain="${Pub.esc(chain.cluster_id)}">
      <header class="card-top">
        <div class="card-badges">
          <span class="desk-pill" data-desk="${Pub.esc(it.desk)}"><i></i>${Pub.esc(Pub.deskLabel(it.desk))}</span>
          <span class="type-tag">${Pub.esc(Pub.typeLabel(it.content_type))}</span>
          ${chainBadge}${watchBadge}
        </div>
        <div class="card-meta">
          <span class="source-name">${Pub.esc(it.feed_name)}</span>
          <span class="dot-sep">·</span>
          <span class="lang-tag" title="${Pub.esc(Pub.langLabel(it.language))}">${Pub.esc(String(it.language || '').toUpperCase())}</span>
          ${it.country ? `<span class="country-tag" title="地区：${Pub.esc(it.region_label || Pub.regionLabel(it.region))}">${Pub.esc(it.country)}</span>` : ''}
          <time datetime="${Pub.esc(it.published_at)}" title="${Pub.esc(Pub.fmtFull(it.published_at))}">${Pub.esc(Pub.timeAgo(it.published_at))}</time>
        </div>
      </header>
      <h3 class="card-title"><a href="${Pub.esc(it.url)}" target="_blank" rel="noopener noreferrer">${Pub.esc(it.title)}</a></h3>
      <div class="translation" data-tr-for="${Pub.esc(it.id)}" hidden></div>
      ${it.summary ? `<p class="card-summary">${Pub.esc(it.summary)}</p>` : ''}
      <div class="bg-panel" data-bg-for="${Pub.esc(it.id)}" hidden></div>
      <div class="card-tags">
        ${(it.topics || []).map(t => `<button class="chip topic-chip" type="button" data-action="topic" data-topic="${Pub.esc(t)}">${Pub.esc(Pub.topicLabel(t))}</button>`).join('')}
        ${(it.entities || []).slice(0, 8).map(e => `<button class="chip entity-chip" type="button" data-action="entity" data-entity="${Pub.esc(e)}">${Pub.esc(e)}</button>`).join('')}
      </div>
      <footer class="card-footer">
        <div class="card-actions">
          <a class="action-btn" href="${Pub.esc(it.url)}" target="_blank" rel="noopener noreferrer">阅读原文 ↗</a>
          ${otherCount > 0 ? `<button class="action-btn chain-toggle" type="button" data-action="toggle-chain" aria-expanded="false">展开全部 ${chain.size} 条进展 <span class="chev">▾</span></button>` : ''}
          ${trExist ? `<button class="action-btn tr-btn" type="button" data-action="translate" data-id="${Pub.esc(it.id)}">翻译</button>` : ''}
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
    const feed = $('feed');
    if (!state.chains.length) {
      feed.innerHTML = emptyStateHTML();
      observeAutoTranslate();
      return;
    }
    feed.innerHTML = state.chains.map(chainCardHTML).join('');
    observeAutoTranslate();
  }

  function appendChains(chains) {
    rebuildIdMap();
    const feed = $('feed');
    chains.forEach(c => feed.insertAdjacentHTML('beforeend', chainCardHTML(c)));
    observeAutoTranslate();
  }

  function emptyStateHTML() {
    const f = state.filters;
    let hint = '当前筛选条件下没有情报。可以放宽时间窗口或清空部分筛选。';
    if (f.q) hint = `没有找到同时匹配「${Pub.esc(f.q)}」的情报。试试更短的关键词，或用英文原名 / 中文译名。`;
    else if (f.watch) hint = '当前时间窗口内没有命中关注词的情报。可以添加更宽泛的关键词，或放宽时间窗口。';
    else if (f.saved) hint = '还没有收藏任何情报。在卡片右下角点「☆ 收藏」即可保存到这里。';
    return `<div class="empty-state card-surface">
      <div class="empty-mark" aria-hidden="true">◇</div>
      <h3>暂无匹配情报</h3>
      <p>${hint}</p>
      <button class="pill-btn primary" type="button" data-action="reset-all">清空筛选，查看全部</button>
    </div>`;
  }

  function renderFeedError(err) {
    $('feed').innerHTML = `<div class="empty-state card-surface">
      <div class="empty-mark" aria-hidden="true">!</div>
      <h3>加载失败</h3>
      <p>${Pub.esc(err.message || '未知错误')}</p>
      <button class="pill-btn primary" type="button" data-action="retry">重试</button>
    </div>`;
    $('results-info').textContent = '加载出错';
  }

  function renderFatal(err) {
    $('feed').innerHTML = `<div class="empty-state card-surface"><div class="empty-mark">!</div><h3>服务未就绪</h3><p>${Pub.esc(err.message || '')}</p><button class="pill-btn primary" type="button" onclick="location.reload()">重新加载</button></div>`;
  }

  function renderSearchSummary() {
    const box = $('search-summary');
    const sum = state.searchSummary;
    if (!sum || !state.filters.q) { box.hidden = true; box.innerHTML = ''; return; }
    const langs = (sum.languages || []).map(l => Pub.langLabel(l)).join('、') || '—';
    const topics = (sum.topics || []).map(t => `<button type="button" class="chip" data-sum-topic="${Pub.esc(t.label)}">${Pub.esc(t.label)}<em>${t.count}</em></button>`).join('');
    const ents = (sum.entities || []).map(e => `<button type="button" class="chip entity-chip" data-sum-entity="${Pub.esc(e.name)}">${Pub.esc(e.name)}<em>${e.count}</em></button>`).join('');
    const chains = (sum.chains || []).map(c => `<li><span class="sum-chain-size">${c.size} 条 / ${c.sources} 源</span> ${Pub.esc(c.title)}</li>`).join('');
    box.hidden = false;
    box.innerHTML = `<div class="sum-head">
        <div><span class="eyebrow">SEARCH SUMMARY</span><h3>「${Pub.esc(state.filters.q)}」搜索汇总</h3></div>
        <span class="muted small">${Pub.esc(windowLabel(state.filters.hours))}窗口</span>
      </div>
      <div class="sum-stats">
        <div><strong>${fmtNum(sum.total)}</strong><span>命中报道</span></div>
        <div><strong>${sum.sources}</strong><span>独立信源</span></div>
        <div><strong>${(sum.languages || []).length}</strong><span>原始语种</span></div>
        <div><strong>${sum.from ? Pub.fmtLocal(sum.from).slice(0, 10) : '—'}</strong><span>最早 / ${sum.to ? Pub.fmtLocal(sum.to).slice(0, 5) : ''}</span></div>
      </div>
      <p class="sum-langs muted small">语种：${Pub.esc(langs)}</p>
      ${topics ? `<div class="sum-row"><span class="sum-label">相关主题</span><div class="chip-cloud">${topics}</div></div>` : ''}
      ${ents ? `<div class="sum-row"><span class="sum-label">相关主体</span><div class="chip-cloud">${ents}</div></div>` : ''}
      ${chains ? `<div class="sum-row"><span class="sum-label">多源情报链</span><ul class="sum-chains">${chains}</ul></div>` : ''}`;
    box.onclick = ev => {
      const t = ev.target.closest('[data-sum-topic]');
      const e = ev.target.closest('[data-sum-entity]');
      if (t) {
        const label = t.dataset.sumTopic;
        const meta = (state.meta.topics || []).find(x => x.label === label);
        if (meta) updateFilter({ topic: meta.id });
      } else if (e) {
        updateFilter({ q: e.dataset.sumEntity });
      }
    };
  }

  function renderActiveFilters() {
    const f = state.filters; const chips = [];
    if (f.desk) chips.push(['desk', '板块：' + Pub.deskLabel(f.desk)]);
    if (f.region) chips.push(['region', '地区：' + Pub.regionLabel(f.region)]);
    if (f.type) chips.push(['type', '形态：' + Pub.typeLabel(f.type)]);
    if (f.topic) chips.push(['topic', '主题：' + Pub.topicLabel(f.topic)]);
    if (f.lang) chips.push(['lang', '语言：' + Pub.langLabel(f.lang)]);
    if (f.source) {
      const s = state.facets && (state.facets.sources || []).find(x => x.id === f.source);
      chips.push(['source', '信源：' + (s ? s.name : f.source)]);
    }
    if (f.q) chips.push(['q', '搜索：' + f.q]);
    if (f.watch) chips.push(['watch', '只看关注']);
    if (f.saved) chips.push(['saved', '只看收藏']);
    if (Number(f.hours) !== 72) chips.push(['hours', '时间：' + windowLabel(f.hours)]);
    $('active-filters').innerHTML = chips.map(([key, label]) =>
      `<button type="button" class="active-chip" data-clear="${Pub.esc(key)}" title="移除该筛选">${Pub.esc(label)} <i>×</i></button>`
    ).join('');
  }

  function updateToolbar() {
    const info = $('results-info');
    if (state.chains.length || state.total) {
      info.innerHTML = `共 <strong>${fmtNum(state.total)}</strong> 条情报链 · <strong>${fmtNum(state.itemsTotal)}</strong> 条报道 <span class="muted">· ${Pub.esc(windowLabel(state.filters.hours))}窗口</span>`;
    } else if (!state.filters.q && !state.filters.watch && !state.filters.saved) {
      info.textContent = '暂无情报';
    }
    const wb = $('watch-only-btn'), sb = $('saved-only-btn');
    wb.classList.toggle('active', state.filters.watch); wb.setAttribute('aria-pressed', String(state.filters.watch));
    sb.classList.toggle('active', state.filters.saved); sb.setAttribute('aria-pressed', String(state.filters.saved));
    $('export-csv').href = '/api/export.csv?' + apiParams().toString();
    const more = $('load-more'), end = $('feed-end');
    const hasAny = state.chains.length > 0;
    more.hidden = !(state.hasMore && hasAny);
    end.hidden = !(hasAny && !state.hasMore);
    if (state.hasMore && hasAny) more.textContent = `加载更多情报链（已显示 ${state.chains.length} / ${state.total}）`;
    if (hasAny && !state.hasMore) end.textContent = `— 已显示全部 ${state.chains.length} 条情报链 / ${fmtNum(state.itemsTotal)} 条报道 —`;
  }

  function renderWatchTerms() {
    $('watch-count').textContent = `${state.watchTerms.length} 个`;
    const box = $('watch-terms');
    if (!state.watchTerms.length) {
      box.innerHTML = '<span class="muted small">还没有关注词。添加作者、书名、平台、工具或话题。</span>';
    } else {
      box.innerHTML = state.watchTerms.map(w =>
        `<span class="chip watch-chip">${Pub.esc(w)}<button type="button" data-remove-term="${Pub.esc(w)}" aria-label="移除 ${Pub.esc(w)}">×</button></span>`
      ).join('');
    }
    if (state.stats) $('kpi-watch-sub').textContent = `我的关注 ${state.watchTerms.length} 个关键词`;
  }

  /* ---------------- feed interactions ---------------- */
  async function onFeedClick(ev) {
    const btn = ev.target.closest('[data-action]');
    if (!btn) return;
    const action = btn.dataset.action;
    const card = btn.closest('.card');
    if (action === 'reset-all') { resetAllFilters(); return; }
    if (action === 'retry') { refreshAll(true); return; }
    if (action === 'toggle-chain') {
      const box = card.querySelector('.chain-members'); if (!box) return;
      const willOpen = box.hidden;
      box.hidden = !willOpen;
      btn.setAttribute('aria-expanded', String(willOpen));
      btn.classList.toggle('open', willOpen);
      btn.innerHTML = (willOpen ? '收起进展 ' : `展开全部 ${card.querySelectorAll('.member').length + 1} 条进展 `) + '<span class="chev">▾</span>';
      return;
    }
    if (action === 'topic') {
      const t = btn.dataset.topic;
      updateFilter({ topic: state.filters.topic === t ? '' : t });
      return;
    }
    if (action === 'entity') {
      const e = btn.dataset.entity;
      updateFilter({ q: state.filters.q === e ? '' : e });
      return;
    }
    if (action === 'save') {
      await toggleSave(btn.dataset.id);
      return;
    }
    if (action === 'copy') {
      const it = state.idMap.get(btn.dataset.id); if (!it) return;
      const text = `${it.title}\n${it.summary ? it.summary + '\n' : ''}${it.feed_name} · ${Pub.fmtLocal(it.published_at)}\n${it.url}`;
      const ok = await Pub.copy(text);
      Pub.toast(ok ? '已复制摘要' : '复制失败，请手动复制');
      return;
    }
    if (action === 'translate') {
      await manualTranslate(card, btn);
      return;
    }
    if (action === 'background') {
      await toggleBackground(card, btn);
      return;
    }
    if (action === 'share') {
      openShareCardFromCard(card, btn);
    }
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
      let res;
      if (saved) {
        res = await Pub.fetchJSON('/api/save?id=' + encodeURIComponent(id), { method: 'DELETE' });
      } else {
        res = await Pub.fetchJSON('/api/save', {
          method: 'POST', headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
          body: JSON.stringify({ id }),
        });
      }
      state.savedIds = new Set(res.saved || []);
      Pub.toast(saved ? '已取消收藏' : '已收藏');
      if (state.filters.saved && saved) {
        await refreshAll(true);
        return;
      }
      document.querySelectorAll(`.save-btn[data-id="${cssEscape(id)}"]`).forEach(b => {
        const isSaved = state.savedIds.has(id);
        b.classList.toggle('saved', isSaved);
        b.setAttribute('aria-pressed', String(isSaved));
        b.textContent = isSaved ? '★ 已收藏' : '☆ 收藏';
      });
    } catch (e) { Pub.toast('操作失败：' + e.message); }
  }

  function cssEscape(v) {
    if (window.CSS && CSS.escape) return CSS.escape(v);
    return String(v).replace(/["\\]/g, '\\$&');
  }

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
    const btn = $('auto-translate-toggle');
    if (!btn) return;
    btn.classList.toggle('active', state.autoTranslate);
    btn.setAttribute('aria-pressed', String(state.autoTranslate));
  }

  function observeAutoTranslate() {
    if (!state.autoTranslate) return;
    if (!state.io) {
      state.io = new IntersectionObserver(entries => {
        entries.forEach(en => {
          if (en.isIntersecting) {
            state.io.unobserve(en.target);
            autoTranslateCard(en.target);
          }
        });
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
    } catch (e) { /* silent for auto */ }
  }

  async function manualTranslate(card, btn) {
    const item = state.idMap.get(card.dataset.id); if (!item) return;
    const box = card.querySelector('.translation'); if (!box) return;
    if (box.dataset.mode === 'manual' && !box.hidden) {
      box.hidden = true; box.dataset.mode = ''; btn.textContent = '中译'; return;
    }
    if (String(item.language || '').toLowerCase().startsWith('zh')) { Pub.toast('原文已是中文'); return; }
    const old = btn.textContent;
    btn.disabled = true; btn.textContent = '翻译中…';
    try {
      const [t1, t2] = await Promise.all([translateText(item.title, item.language), item.summary ? translateText(item.summary, item.language) : Promise.resolve('')]);
      if (!t1 && !t2) throw new Error('翻译服务无返回');
      box.innerHTML = (t1 ? `<p class="tr-line"><span class="tr-label">中译</span>${Pub.esc(t1)}</p>` : '') +
        (t2 ? `<p class="tr-summary">${Pub.esc(t2)}</p>` : '') +
        '<p class="tr-note">机器翻译 · 仅作参考</p>';
      box.hidden = false; box.dataset.mode = 'manual';
      btn.textContent = '收起中译';
    } catch (e) {
      Pub.toast('翻译失败：' + e.message);
      btn.textContent = old;
    } finally { btn.disabled = false; }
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
      const job = state.transQueue.shift();
      state.transActive++;
      Pub.fetchJSON('/api/translate', {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
        body: JSON.stringify({ text: job.text, target: 'zh-CN', source: job.source || '' }),
      }).then(res => {
        const tr = (res && res.translated) || '';
        job.resolve(tr || '');
      }).catch(err => job.reject(err)).finally(() => {
        state.transActive--;
        pumpTranslateQueue();
      });
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
