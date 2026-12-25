/* Shared helpers for 书影 · 出版物情报站 (vanilla JS, no dependencies) */
(function () {
  'use strict';

  const Pub = {
    labels: { desks: {}, topics: {}, types: {}, langs: {}, regions: {}, entityTypes: {} },
    deskColors: { publishing: '#d9a441', books: '#e2725b', screen: '#6fb3a8', dtp: '#8b93e6' },

    esc(value) {
      return String(value == null ? '' : value)
        .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    },

    applyMeta(meta) {
      this.labels = { desks: {}, topics: {}, types: {}, langs: {}, regions: {}, entityTypes: {} };
      (meta.desks || []).forEach(d => { this.labels.desks[d.id] = d.label; });
      (meta.topics || []).forEach(t => { this.labels.topics[t.id] = t.label; });
      (meta.content_types || []).forEach(c => { this.labels.types[c.id] = c.label; });
      (meta.languages || []).forEach(l => { this.labels.langs[l.id] = l.label; });
      (meta.regions || []).forEach(r => { this.labels.regions[r.id] = r.label; });
      Object.assign(this.labels.entityTypes, meta.entity_types || {});
    },

    deskLabel(id) { return this.labels.desks[id] || id || ''; },
    topicLabel(id) { return this.labels.topics[id] || id || ''; },
    typeLabel(id) { return this.labels.types[id] || id || '快讯·报道'; },
    langLabel(id) { return this.labels.langs[id] || id || ''; },
    regionLabel(id) { return this.labels.regions[id] || id || ''; },
    entityTypeLabel(t) { return this.labels.entityTypes[t] || t || '实体'; },

    parseDate(iso) {
      if (!iso) return null;
      const d = new Date(iso);
      return isNaN(d.getTime()) ? null : d;
    },

    fmtLocal(iso, withSeconds) {
      const d = this.parseDate(iso);
      if (!d) return '';
      const p = n => String(n).padStart(2, '0');
      const now = new Date();
      const sameYear = d.getFullYear() === now.getFullYear();
      const date = sameYear ? `${p(d.getMonth() + 1)}-${p(d.getDate())}` : `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
      const time = `${p(d.getHours())}:${p(d.getMinutes())}${withSeconds ? ':' + p(d.getSeconds()) : ''}`;
      return `${date} ${time}`;
    },

    fmtFull(iso) {
      const d = this.parseDate(iso);
      if (!d) return '';
      return d.toLocaleString('zh-CN', { hour12: false });
    },

    timeAgo(iso) {
      const d = this.parseDate(iso);
      if (!d) return '';
      const sec = Math.max(0, Math.floor((Date.now() - d.getTime()) / 1000));
      if (sec < 60) return '刚刚';
      if (sec < 3600) return `${Math.floor(sec / 60)} 分钟前`;
      if (sec < 86400) return `${Math.floor(sec / 3600)} 小时前`;
      if (sec < 86400 * 30) return `${Math.floor(sec / 86400)} 天前`;
      return this.fmtLocal(iso).slice(0, 10);
    },

    async fetchJSON(url, options) {
      const resp = await fetch(url, Object.assign({ headers: { 'Accept': 'application/json' } }, options || {}));
      let body = null;
      try { body = await resp.json(); } catch (e) { body = null; }
      if (!resp.ok) {
        const msg = (body && (body.error || body.message)) || `HTTP ${resp.status}`;
        throw new Error(msg);
      }
      return body;
    },

    debounce(fn, ms) {
      let timer = null;
      return function () {
        const args = arguments, ctx = this;
        clearTimeout(timer);
        timer = setTimeout(() => fn.apply(ctx, args), ms);
      };
    },

    toast(message, ms) {
      const el = document.getElementById('toast');
      if (!el) return;
      el.textContent = message;
      el.classList.add('show');
      clearTimeout(el._timer);
      el._timer = setTimeout(() => el.classList.remove('show'), ms || 2600);
    },

    async copy(text) {
      try {
        if (navigator.clipboard && window.isSecureContext) {
          await navigator.clipboard.writeText(text);
        } else {
          const ta = document.createElement('textarea');
          ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
          document.body.appendChild(ta); ta.select(); document.execCommand('copy'); document.body.removeChild(ta);
        }
        return true;
      } catch (e) { return false; }
    },

    startClock() {
      const timeEl = document.getElementById('clock-time');
      const tick = () => {
        if (!timeEl) return;
        const d = new Date();
        const p = n => String(n).padStart(2, '0');
        timeEl.textContent = `${p(d.getHours())}:${p(d.getMinutes())}`;
      };
      tick();
      setInterval(tick, 15000);
    },

    currentQuery() {
      return new URLSearchParams(location.search);
    }
  };

  window.Pub = Pub;
})();
