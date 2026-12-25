/* 书影 · 每日简报 */
(function () {
  'use strict';
  const Pub = window.Pub;
  const $ = id => document.getElementById(id);
  let meta = null;

  function getHours() {
    const p = new URLSearchParams(location.search);
    const h = parseInt(p.get('hours') || '72', 10);
    return [24, 72, 168].includes(h) ? h : 72;
  }
  function windowText(h) { return h === 24 ? '24 小时' : (h === 72 ? '3 天' : '7 天'); }

  async function load(showToast) {
    const hours = parseInt($('brief-hours').value, 10) || 72;
    const p = new URLSearchParams(location.search);
    if (hours === 72) p.delete('hours'); else p.set('hours', String(hours));
    const qs = p.toString();
    history.replaceState(null, '', qs ? '?' + qs : location.pathname);
    $('brief-meta').textContent = '正在生成简报…';
    try {
      const [metaRes, data] = await Promise.all([
        meta ? Promise.resolve(meta) : Pub.fetchJSON('/api/meta'),
        Pub.fetchJSON('/api/briefing?hours=' + hours),
      ]);
      if (!meta) { meta = metaRes; Pub.applyMeta(meta); }
      render(data);
      if (showToast) Pub.toast('简报已刷新');
    } catch (e) {
      $('brief-meta').textContent = '加载失败：' + e.message;
      $('brief-sections').innerHTML = `<div class="empty-state card-surface"><div class="empty-mark">!</div><h3>简报生成失败</h3><p>${Pub.esc(e.message)}</p><button class="pill-btn primary" type="button" onclick="location.reload()">重新加载</button></div>`;
    }
  }

  function render(data) {
    const hours = data.window_hours || 72;
    $('brief-meta').textContent = `${windowText(hours)}窗口 · 生成于 ${Pub.fmtLocal(data.generated_at, true)} · 收录 ${data.total_articles} 条报道，归并为 ${data.total_chains} 条情报链`;
    $('brief-summary').innerHTML = `
      <div class="sum-box"><strong>${data.total_articles}</strong><span>收录报道</span></div>
      <div class="sum-box"><strong>${data.total_chains}</strong><span>情报链</span></div>
      <div class="sum-box"><strong>${data.watch_hits || 0}</strong><span>关注词命中</span></div>
      <div class="sum-box"><strong>${windowText(hours)}</strong><span>简报时间窗</span></div>`;

    const ents = data.top_entities || [];
    if (ents.length) {
      $('brief-radar').hidden = false;
      $('brief-entities').innerHTML = ents.map(e =>
        `<a class="radar-chip" href="/?q=${encodeURIComponent(e.name)}" title="在情报流中查看「${Pub.esc(e.name)}」"><span class="radar-name">${Pub.esc(e.name)}</span><span class="radar-count">${e.count}</span></a>`
      ).join('');
    } else {
      $('brief-radar').hidden = true;
    }

    const deskEn = {};
    (meta.desks || []).forEach(d => { deskEn[d.id] = d.en || ''; });
    const sections = data.sections || [];
    $('brief-sections').innerHTML = sections.map(sec => {
      const items = sec.items || [];
      const body = items.length
        ? `<div class="brief-items">${items.map((c, i) => briefItemHTML(c, i + 1)).join('')}</div>`
        : `<p class="brief-empty">该板块在 ${windowText(hours)}窗口内暂无更新。</p>`;
      return `<section class="brief-section" data-desk="${Pub.esc(sec.desk)}">
        <header class="brief-sec-head">
          <span class="sec-bar"></span>
          <h2>${Pub.esc(sec.label)}</h2>
          <span class="sec-en">${Pub.esc(deskEn[sec.desk] || '')}</span>
          <span class="sec-count">${items.length} 条精选 / ${sec.chain_count || 0} 条情报链</span>
        </header>
        ${body}
      </section>`;
    }).join('');
  }

  function briefItemHTML(chain, rank) {
    const it = chain.latest;
    const topicLinks = (it.topics || []).slice(0, 4).map(t => `<a class="chip topic-chip" href="/?topic=${encodeURIComponent(t)}">${Pub.esc(Pub.topicLabel(t))}</a>`).join('');
    const entLinks = (it.entities || []).slice(0, 4).map(e => `<a class="chip entity-chip" href="/?q=${encodeURIComponent(e)}">${Pub.esc(e)}</a>`).join('');
    const others = (chain.members || []).slice(1, 4);
    const more = chain.size > 1
      ? `<div class="more">另 ${chain.size - 1} 条进展：${others.map(m => `<a href="${Pub.esc(m.url)}" target="_blank" rel="noopener noreferrer">${Pub.esc(m.feed_name)}</a>`).join(' · ')}${chain.size - 1 > others.length ? ' …' : ''}</div>`
      : '';
    const watch = it.watch_hit ? '<span class="watch-badge">★ 关注命中</span>' : '';
    return `<article class="brief-item">
      <span class="brief-rank">${String(rank).padStart(2, '0')}</span>
      <div class="brief-item-top">
        <span class="src">${Pub.esc(it.feed_name)}</span>
        <span>·</span>
        <span>${Pub.esc(Pub.fmtLocal(it.published_at))}</span>
        <span>·</span>
        <span>${Pub.esc(it.content_type_label || Pub.typeLabel(it.content_type))}</span>
        ${watch}
      </div>
      <h3><a href="${Pub.esc(it.url)}" target="_blank" rel="noopener noreferrer">${Pub.esc(it.title)}</a></h3>
      ${it.summary ? `<p class="summary">${Pub.esc(it.summary)}</p>` : ''}
      <div class="mini-tags">${topicLinks}${entLinks}</div>
      ${more}
    </article>`;
  }

  function init() {
    Pub.startClock();
    $('brief-hours').value = String(getHours());
    $('brief-hours').addEventListener('change', () => load(false));
    $('brief-refresh').addEventListener('click', () => load(true));
    $('brief-print').addEventListener('click', () => window.print());
    load(false);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
