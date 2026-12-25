/* 书影 · 信源看板 */
(function () {
  'use strict';
  const Pub = window.Pub;
  const $ = id => document.getElementById(id);
  let pollTimer = null;

  function init() {
    Pub.startClock();
    $('src-refresh').addEventListener('click', refreshAll);
    load();
    setInterval(() => { if (!pollTimer) load(); }, 30000);
  }

  async function load() {
    try {
      const data = await Pub.fetchJSON('/api/sources');
      render(data);
      renderLive(data.last_ingest || {}, false);
    } catch (e) {
      $('src-tbody').innerHTML = `<tr><td colspan="7" class="muted">加载失败：${Pub.esc(e.message)}</td></tr>`;
      $('src-updated').textContent = '无法连接本地服务';
    }
  }

  function render(data) {
    const sources = data.sources || [];
    $('src-updated').textContent = `信源 ${data.enabled} / ${data.total} 已启用`;
    $('src-ingest').textContent = data.last_ingest && data.last_ingest.finished_at
      ? `最近同步 ${Pub.fmtLocal(data.last_ingest.finished_at)} · 新增 ${data.last_ingest.new_items || 0} 条`
      : '等待首次同步';
    $('sources-kpis').innerHTML = `
      <article class="kpi"><span class="kpi-label">已启用信源</span><strong class="kpi-value">${data.enabled}</strong><span class="kpi-sub">共登记 ${data.total} 个</span></article>
      <article class="kpi"><span class="kpi-label">健康</span><strong class="kpi-value" style="color:var(--good)">${data.ok}</strong><span class="kpi-sub">最近一次抓取成功</span></article>
      <article class="kpi"><span class="kpi-label">失败 / 告警</span><strong class="kpi-value" style="color:${data.failing ? 'var(--bad)' : 'var(--text-2)'}">${data.failing}</strong><span class="kpi-sub">连续失败或最近一次失败</span></article>
      <article class="kpi"><span class="kpi-label">上次同步新增</span><strong class="kpi-value">${data.last_ingest ? (data.last_ingest.new_items || 0) : '–'}</strong><span class="kpi-sub">${data.last_ingest && data.last_ingest.finished_at ? '成功 ' + (data.last_ingest.ok || 0) + ' · 失败 ' + (data.last_ingest.failed || 0) : '尚无记录'}</span></article>`;

    $('src-tbody').innerHTML = sources.map(rowHTML).join('') || '<tr><td colspan="7" class="muted">暂无信源</td></tr>';
  }

  function statusOf(s) {
    if (!s.enabled) return ['status-idle', '已停用'];
    const lastFetch = s.last_fetch_at ? new Date(s.last_fetch_at).getTime() : 0;
    const lastOk = s.last_success_at ? new Date(s.last_success_at).getTime() : 0;
    if (!lastFetch) return ['status-idle', '待抓取'];
    if (s.fail_count > 0 && lastFetch > lastOk) {
      return lastOk ? ['status-warn', '告警 · 重试中'] : ['status-err', '失败'];
    }
    if (s.last_error && s.last_status !== 304 && (!lastOk || lastFetch > lastOk)) {
      return ['status-err', '失败'];
    }
    if (lastOk) return ['status-ok', '正常'];
    return ['status-idle', '待抓取'];
  }

  function rowHTML(s) {
    const [cls, label] = statusOf(s);
    const home = s.homepage || s.url || '#';
    const lang = Pub.langLabel(s.language) || s.language || '';
    const loc = [lang, s.country && s.country !== 'INTL' ? s.country : (s.country === 'INTL' ? '国际' : '')].filter(Boolean).join(' · ');
    const err = s.last_error ? `<span class="src-error">${Pub.esc(s.last_error)}</span>` : '';
    return `<tr>
      <td>
        <div class="feed-name"><a href="${Pub.esc(home)}" target="_blank" rel="noopener noreferrer">${Pub.esc(s.name)}</a></div>
        <div class="sub">${Pub.esc(s.publisher || '')} · ${Pub.esc(s.kind === 'html' ? '网页列表' : 'RSS / Atom')}</div>
      </td>
      <td><span class="desk-pill" data-desk="${Pub.esc(s.desk || 'publishing')}"><i></i>${Pub.esc(s.desk_label || Pub.deskLabel(s.desk))}</span><div class="sub">${Pub.esc(s.beat || '')}</div></td>
      <td>${Pub.esc(loc)}</td>
      <td class="num">${s.recent_7d || 0}</td>
      <td class="num">${s.total_count || 0}</td>
      <td class="time-cell">${s.last_success_at ? Pub.fmtLocal(s.last_success_at) : '—'}</td>
      <td><span class="status-pill ${cls}">${label}</span>${err}</td>
    </tr>`;
  }

  function renderLive(last, running) {
    const el = $('src-live'), label = $('src-live-label');
    el.classList.remove('ok', 'err', 'running');
    if (running) {
      el.classList.add('running');
      label.textContent = '同步中…';
    } else if (last && last.finished_at) {
      el.classList.add((last.failed || 0) > 0 && !(last.ok > 0) ? 'err' : 'ok');
      label.textContent = '已同步 ' + Pub.fmtLocal(last.finished_at).slice(6);
    } else {
      el.classList.add('ok');
      label.textContent = '就绪';
    }
  }

  async function refreshAll() {
    const btn = $('src-refresh');
    if (btn.disabled) return;
    btn.disabled = true; btn.textContent = '同步中…';
    try {
      const res = await Pub.fetchJSON('/api/refresh', {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' }, body: '{}',
      });
      if (res.started) { Pub.toast('已开始同步全部信源…'); poll(); }
      else if (res.reason === 'already_running') { Pub.toast('同步正在进行中…'); poll(); }
      else if (res.reason === 'fetch_disabled') {
        Pub.toast('当前为离线只读模式（PUB_NO_FETCH）');
        btn.disabled = false; btn.textContent = '立即同步全部';
      }
    } catch (e) {
      Pub.toast('刷新失败：' + e.message);
      btn.disabled = false; btn.textContent = '立即同步全部';
    }
  }

  function poll() {
    clearTimeout(pollTimer);
    pollTimer = setTimeout(async () => {
      try {
        const data = await Pub.fetchJSON('/api/status');
        const st = data.status || {};
        const last = data.last_ingest || st.last_summary || {};
        if (st.running) {
          renderLive(last, true);
          const btn = $('src-refresh');
          btn.textContent = st.total ? `同步中 ${st.processed || 0}/${st.total}` : '同步中…';
          poll();
          return;
        }
        pollTimer = null;
        renderLive(last, false);
        Pub.toast(last.finished_at ? `同步完成：新增 ${last.new_items || 0} 条 · 失败 ${last.failed || 0} 源` : '同步完成');
        const btn = $('src-refresh');
        btn.disabled = false; btn.textContent = '立即同步全部';
        await load();
      } catch (e) {
        pollTimer = null;
        const btn = $('src-refresh');
        btn.disabled = false; btn.textContent = '立即同步全部';
      }
    }, 1500);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
