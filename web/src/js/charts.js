/* Monetaria chart kit: the interactive charts of the web edition.
   Plain SVG and HTML, no dependencies. Colours are CSS custom properties, so
   light and dark mode come from the stylesheet. Every chart:
   - draws from the data it is given and nothing else;
   - answers hover, touch and arrow keys with a crosshair or row tooltip;
   - redraws on resize, and animates once when it first scrolls into view. */
const MC = (() => {
  const NS = 'http://www.w3.org/2000/svg';
  const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const DAY = 864e5;
  const MINUS = '−';
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ── DOM helpers ─────────────────────────────────── */
  function s(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) if (attrs[k] != null) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function h(tag, attrs, parent, text) {
    const e = document.createElement(tag);
    for (const k in attrs || {}) {
      if (attrs[k] == null) continue;
      if (k === 'class') e.className = attrs[k];
      else if (k === 'style') e.style.cssText = attrs[k];
      else e.setAttribute(k, attrs[k]);
    }
    if (text != null) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }
  const esc = t => String(t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  /* ── Numbers and dates ───────────────────────────── */
  const fix = (v, dp) => {
    const r = Math.abs(v).toFixed(dp);
    return Number(r) === 0 ? (0).toFixed(dp) : r;
  };
  const signed = (v, dp = 1) => {
    if (v == null || !isFinite(v)) return '–';
    const r = fix(v, dp);
    return (Number(r) === 0 ? '' : v > 0 ? '+' : MINUS) + r;
  };
  const num = (v, dp = 0) => v == null || !isFinite(v) ? '–'
    : (v < 0 && Number(fix(v, dp)) !== 0 ? MINUS : '') + Math.abs(v).toLocaleString('en-GB', { minimumFractionDigits: dp, maximumFractionDigits: dp });
  const level = v => num(v, Math.abs(v) >= 1000 ? 0 : Math.abs(v) >= 100 ? 1 : Math.abs(v) >= 10 ? 2 : Math.abs(v) >= 1 ? 3 : 4);
  const P = d => Date.parse(d + 'T00:00:00Z');
  const D = t => new Date(t);
  const fmtDate = t => { const d = D(t); return d.getUTCDate() + ' ' + MON[d.getUTCMonth()] + ' ' + d.getUTCFullYear(); };
  const fmtDay = t => { const d = D(t); return d.getUTCDate() + ' ' + MON[d.getUTCMonth()]; };
  const fmtMonth = t => { const d = D(t); return MON[d.getUTCMonth()] + ' ' + d.getUTCFullYear(); };
  const iso = t => D(t).toISOString().slice(0, 10);

  /** Decode a series stored as first date + day gaps. */
  function decode(r) {
    const t = new Array(r.v.length);
    let d = P(r.d0);
    for (let i = 0; i < r.dd.length; i++) { d += r.dd[i] * DAY; t[i] = d; }
    return { ...r, t, v: r.v };
  }

  /** Index of the last observation on or before time x, or -1. */
  function atOrBefore(t, x) {
    let lo = 0, hi = t.length - 1, ans = -1;
    while (lo <= hi) { const m = (lo + hi) >> 1; if (t[m] <= x) { ans = m; lo = m + 1; } else hi = m - 1; }
    return ans;
  }
  function nearest(t, x) {
    const i = atOrBefore(t, x);
    if (i < 0) return 0;
    if (i >= t.length - 1) return t.length - 1;
    return x - t[i] <= t[i + 1] - x ? i : i + 1;
  }

  /** Calendar anchor for a horizon, measured back from time t. */
  function anchor(t, key) {
    const d = D(t), y = d.getUTCFullYear(), m = d.getUTCMonth(), dd = d.getUTCDate();
    const back = (yy, mm) => { const last = new Date(Date.UTC(yy, mm + 1, 0)).getUTCDate(); return Date.UTC(yy, mm, Math.min(dd, last)); };
    switch (key) {
      case '1W': return t - 7 * DAY;
      case '4W': return t - 28 * DAY;
      case '1M': return back(y, m - 1);
      case '3M': return back(y, m - 3);
      case '6M': return back(y, m - 6);
      case 'YTD': return Date.UTC(y - 1, 11, 31);
      case '1Y': return back(y - 1, m);
      case '2Y': return back(y - 2, m);
      case '3Y': return back(y - 3, m);
      case '5Y': return back(y - 5, m);
      case '10Y': return back(y - 10, m);
      default: { const k = /^(\d+)Y$/.exec(key); return k ? back(y - +k[1], m) : -Infinity; }
    }
  }

  /** Change over a horizon: last value against the last value on or before the anchor. */
  function change(r, key, tRef) {
    const i1 = tRef == null ? r.t.length - 1 : atOrBefore(r.t, tRef);
    if (i1 < 0) return null;
    // A day is the previous observation, whatever the calendar gap (a Monday against Friday).
    if (key === '1D') {
      if (i1 < 1) return null;
      const v0 = r.v[i1 - 1], v1 = r.v[i1];
      return { v0, v1, t0: r.t[i1 - 1], t1: r.t[i1], pct: (v1 / v0 - 1) * 100, diff: v1 - v0 };
    }
    const a = anchor(tRef == null ? r.t[i1] : tRef, key);
    const i0 = key === 'MAX' ? 0 : atOrBefore(r.t, a);
    if (i0 < 0 || i0 === i1) return null;
    // A horizon the series does not cover is no answer, not a shorter one.
    if (key !== 'MAX' && key !== 'YTD' && a - r.t[0] < -7 * DAY) return null;
    const v0 = r.v[i0], v1 = r.v[i1];
    return { v0, v1, t0: r.t[i0], t1: r.t[i1], pct: (v1 / v0 - 1) * 100, diff: v1 - v0 };
  }

  /* ── Scales and ticks ────────────────────────────── */
  function niceStep(span, n) {
    const raw = span / Math.max(1, n), mag = 10 ** Math.floor(Math.log10(raw)), e = raw / mag;
    return (e >= 7.5 ? 10 : e >= 3.5 ? 5 : e >= 1.5 ? 2 : 1) * mag;
  }
  function yScale(lo, hi, n) {
    if (lo === hi) { lo -= 1; hi += 1; }
    const st = niceStep(hi - lo, n);
    const a = Math.floor(lo / st + 1e-9) * st, b = Math.ceil(hi / st - 1e-9) * st, ticks = [];
    for (let v = a; v <= b + st * 1e-6; v += st) ticks.push(Math.round(v / st) * st);
    return { lo: a, hi: b, ticks, step: st };
  }
  function timeTicks(t0, t1, maxN) {
    const span = (t1 - t0) / DAY, out = [];
    if (span > 365 * 4.5) {
      const y0 = D(t0).getUTCFullYear(), y1 = D(t1).getUTCFullYear();
      let st = 1; for (const c of [1, 2, 5, 10]) { st = c; if ((y1 - y0) / c <= maxN) break; }
      for (let y = Math.ceil(y0 / st) * st; y <= y1; y += st) { const t = Date.UTC(y, 0, 1); if (t >= t0 && t <= t1) out.push([t, String(y)]); }
      return out;
    }
    if (span < 75) {
      let st = 7; for (const c of [7, 14, 28]) { st = c; if (span / c <= maxN) break; }
      let t = t0 + ((8 - D(t0).getUTCDay()) % 7) * DAY;   // first Monday
      for (; t <= t1; t += st * DAY) out.push([t, fmtDay(t)]);
      return out;
    }
    const d = D(t0); let y = d.getUTCFullYear(), m = d.getUTCMonth() + 1; const all = [];
    for (;;) { if (m > 11) { m = 0; y++; } const t = Date.UTC(y, m, 1); if (t > t1) break; all.push([t, y, m]); m++; }
    let st = 1; for (const c of [1, 2, 3, 6, 12]) { st = c; if (all.filter(a => a[2] % c === 0).length <= maxN) break; }
    return all.filter(a => a[2] % st === 0).map(a => [a[0], a[2] === 0 ? String(a[1]) : MON[a[2]]]);
  }

  let _ctx;
  function textWidth(str, font) {
    _ctx = _ctx || document.createElement('canvas').getContext('2d');
    _ctx.font = font || '600 12.5px Inter, system-ui, sans-serif';
    return _ctx.measureText(str).width;
  }

  /* ── Shared figure chrome ────────────────────────── */
  function segmented(parent, items, current, onPick, label) {
    if (items.length > 7) {
      const w = h('label', { class: 'selwrap' }, parent);
      h('span', { class: 'ctl-label' }, w, label || 'Show');
      const sel = h('select', {}, w);
      for (const [k, lab] of items) h('option', { value: k }, sel, lab).selected = k === current;
      sel.addEventListener('change', () => onPick(sel.value));
      return w;
    }
    const g = h('div', { class: 'seg', role: 'group', 'aria-label': label || 'Range' }, parent);
    const btns = items.map(([k, lab]) => {
      const b = h('button', { type: 'button', 'aria-pressed': String(k === current) }, g, lab);
      b.addEventListener('click', () => { for (const x of btns) x.setAttribute('aria-pressed', String(x === b)); onPick(k); });
      return b;
    });
    return g;
  }

  function placeTip(tip, root, x, y, plotW) {
    tip.classList.add('on');
    const w = tip.offsetWidth, rw = root.clientWidth;
    let left = x + 16;
    if (left + w > rw) left = x - w - 16;
    if (left < 0) left = Math.max(0, Math.min(rw - w, x - w / 2));
    tip.style.left = left + 'px';
    tip.style.top = y + 'px';
  }

  /** Run fn once, when el first comes into view (immediately if IO is missing). */
  function onView(el, fn) {
    if (!('IntersectionObserver' in window)) return fn();
    const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { io.disconnect(); fn(); } }, { threshold: 0.25 });
    io.observe(el);
  }

  function animatePaths(paths) {
    if (reduce) return;
    paths.forEach((p, i) => {
      const len = p.getTotalLength();
      if (!len) return;
      p.style.strokeDasharray = len; p.style.strokeDashoffset = len;
      p.getBoundingClientRect();
      p.style.transition = `stroke-dashoffset 1100ms cubic-bezier(.3,.6,.2,1) ${i * 90}ms`;
      p.style.strokeDashoffset = 0;
      p.addEventListener('transitionend', () => { p.style.strokeDasharray = ''; p.style.transition = ''; }, { once: true });
    });
  }

  /* ── Line chart ─────────────────────────────────────
     cfg.panels: [{ h, label, series: [{id, name, t, v, color, width, dash}], fmt, yfmt,
                   base, thresholds: [{v, label}], events: [{t, v, label}], shade: [[t0, t1]] }]
     cfg.ranges: [[key, label]], cfg.range, cfg.rebase, cfg.bands: [[t0, t1]],
     cfg.height(W), cfg.endLabel(series, last, first, small)                       */
  function line(root, cfg) {
    const svg = s('svg', { class: 'chart', role: 'img', tabindex: 0, 'aria-label': cfg.aria || '' }, root);
    const tip = h('div', { class: 'tip', 'aria-hidden': 'true' }, root);
    const hidden = new Set(cfg.hidden || []);
    let range = cfg.range || 'MAX', seen = false, state = null, cursor = null;

    function visible() {
      const all = cfg.panels.flatMap(p => p.series);
      const tEnd = cfg.end || Math.max(...all.map(r => r.t[r.t.length - 1]));
      const tStart = range === 'MAX' ? Math.min(...all.map(r => r.t[0])) : anchor(tEnd, range);
      return { tEnd, tStart: Math.max(tStart, Math.min(...all.map(r => r.t[0]))) };
    }

    function slice(r, t0, t1) {
      let i0 = atOrBefore(r.t, t0); if (i0 < 0) i0 = 0;
      const i1 = atOrBefore(r.t, t1);
      if (i1 <= i0) return null;
      const t = r.t.slice(i0, i1 + 1);
      let v = r.v.slice(i0, i1 + 1);
      if (cfg.rebase) { const b = v[0]; v = v.map(x => x / b * 100); }
      return { ...r, t, v, raw: r.v.slice(i0, i1 + 1) };
    }

    function draw(animate) {
      const W = root.clientWidth; if (!W) return;
      const small = W < 560;
      const H = cfg.height ? cfg.height(W) : Math.round(Math.max(260, Math.min(420, W * 0.5)));
      svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.setAttribute('height', H); svg.textContent = '';
      const { tStart, tEnd } = visible();
      const panels = cfg.panels.map(p => ({ ...p, vis: p.series.filter(r => !hidden.has(r.id)).map(r => slice(r, tStart, tEnd)).filter(Boolean) }));

      // Right margin from the widest end label.
      const labels = panels.flatMap(p => p.vis.map(r => cfg.endLabel(r, r.v[r.v.length - 1], r.v[0], small, p)));
      const R = Math.min(W * (small ? 0.34 : 0.3), Math.max(36, ...labels.map(l => textWidth(l) + 16)));
      const PW = W - R, T = 6, B = 26, GAP = cfg.panels.some(p => p.label) ? 46 : 30;
      const t0 = tStart, t1 = tEnd;
      const x = t => (t - t0) / (t1 - t0) * PW;
      const wsum = panels.reduce((a, p) => a + (p.h || 1), 0);
      const avail = H - T - B - GAP * panels.length;

      // Recession bands sit behind everything, across every panel.
      const bandG = s('g', {}, svg);
      let y0 = T; const geo = [], paths = [], tkl = [];
      for (const p of panels) {
        const top = y0 + GAP, bot = top + avail * (p.h || 1) / wsum;
        const vs = p.vis.flatMap(r => r.v);
        if (p.base != null) vs.push(p.base);
        for (const th of p.thresholds || []) vs.push(th.v);
        const evs = (p.events || []).filter(e => P(e.t) >= t0 && P(e.t) <= t1);
        if (!vs.length) { y0 = bot; geo.push({ p, y: () => 0, top, bot }); continue; }
        let lo = Math.min(...vs), hi = Math.max(...vs);
        const pad = (hi - lo) * 0.04 || 1;
        const sc = yScale(lo - pad, hi + pad * (evs.length ? 7 : 1), Math.max(2, Math.round((bot - top) / 48)));
        const y = v => bot - (v - sc.lo) / (sc.hi - sc.lo) * (bot - top);
        if (p.label) s('text', { x: 0, y: top - 27, class: 'pl' }, svg).textContent = p.label;
        for (const sh of p.shade || []) {
          const a = Math.max(t0, sh[0]), b = Math.min(t1, sh[1]); if (b <= a) continue;
          s('rect', { x: x(a), y: top, width: Math.max(1, x(b) - x(a)), height: bot - top, style: 'fill:var(--loss);opacity:.1' }, svg);
        }
        for (const v of sc.ticks) {
          s('line', { x1: 0, x2: PW, y1: y(v), y2: y(v), style: 'stroke:var(--grid)' }, svg);
          tkl.push(s('text', { x: 0, y: y(v) - 5, class: 'tk' }, svg));
          tkl[tkl.length - 1].textContent = (p.yfmt || String)(v);
        }
        if (p.base != null) s('line', { x1: 0, x2: PW, y1: y(p.base), y2: y(p.base), style: 'stroke:var(--ink2)', 'stroke-width': 1 }, svg);
        for (const th of p.thresholds || []) {
          s('line', { x1: 0, x2: PW, y1: y(th.v), y2: y(th.v), 'stroke-dasharray': '2 4', style: 'stroke:var(--mut)' }, svg);
          s('text', { x: th.left ? 46 : PW - 4, y: y(th.v) - 5, class: 'thr', 'text-anchor': th.left ? 'start' : 'end' }, svg).textContent = th.label;
        }
        for (const r of p.vis) {
          const d = r.v.map((v, i) => (i ? 'L' : 'M') + x(r.t[i]).toFixed(1) + ',' + y(v).toFixed(1)).join('');
          // Data lines are drawn as a cased stroke: a paper halo that parts them from gridlines and
          // from each other where they cross, a thin darker edge of their own colour, then the colour.
          // Dashed reference lines (corridors, targets) stay light and uncased.
          const w = r.dash ? (r.width || 1.5) : Math.max(2.4, (r.width || 2.4) + 0.3);
          const base = { d, fill: 'none', 'stroke-linejoin': 'round', 'stroke-linecap': 'round' };
          if (!r.dash) {
            paths.push(s('path', { ...base, 'stroke-width': w + 3.4, class: 'lhalo' }, svg));
            paths.push(s('path', { ...base, 'stroke-width': w + 1.5, style: `stroke:color-mix(in oklab, var(${r.color}) 62%, var(--edge))` }, svg));
          }
          paths.push(s('path', { ...base, 'stroke-width': w, 'stroke-dasharray': r.dash, style: `stroke:var(${r.color})` }, svg));
        }
        // Event notes: a ring on the peak, the label above it, kept inside the plot.
        for (const d of p.dots || []) {
          const tt = typeof d.t === 'number' ? d.t : P(d.t); if (tt < t0 || tt > t1) continue;
          s('circle', { cx: x(tt), cy: y(d.v), r: small ? 3 : 3.6, 'stroke-width': 1.5, style: `fill:var(${d.color});stroke:var(--paper)` }, svg);
        }
        for (const e of evs) {
          const ex = x(P(e.t)), ey = y(e.v);
          s('circle', { cx: ex, cy: ey, r: 3.6, fill: 'none', 'stroke-width': 1.4, style: 'stroke:var(--ink)' }, svg);
          const txt = small ? e.short || e.label : e.label;
          const w = Math.max(textWidth(txt, '400 12px Inter'), 40);
          const lx = Math.min(Math.max(ex, w / 2 + 2), PW - w / 2 - 2);
          s('line', { x1: ex, x2: ex, y1: ey - 6, y2: ey - 14, style: 'stroke:var(--mut)' }, svg);
          const tx = s('text', { x: lx, y: ey - 34, class: 'an', 'text-anchor': 'middle' }, svg);
          s('tspan', { x: lx, dy: 0 }, tx).textContent = txt;
          s('tspan', { x: lx, dy: 14, class: 'v' }, tx).textContent = (p.fmt || String)(e.v);
        }
        // End labels: nudged apart so they never overlap.
        const ends = p.vis.map(r => ({ r, q: r.v[r.v.length - 1], yy: y(r.v[r.v.length - 1]) })).sort((a, b) => a.yy - b.yy);
        for (let i = 1; i < ends.length; i++) if (ends[i].yy - ends[i - 1].yy < 17) ends[i].yy = ends[i - 1].yy + 17;
        const over = ends.length ? ends[ends.length - 1].yy - (bot + 4) : 0;
        if (over > 0) for (const e of ends) e.yy -= over;
        for (const e of ends) {
          const ex = x(e.r.t[e.r.t.length - 1]);
          s('circle', { cx: ex, cy: y(e.q), r: small ? 4 : 4.6, style: `fill:var(${e.r.color});stroke:var(--paper)`, 'stroke-width': 2 }, svg);
          if (Math.abs(e.yy - y(e.q)) > 3) s('path', { d: `M${ex + 5},${y(e.q)} L${PW + 4},${e.yy}`, fill: 'none', style: 'stroke:var(--rule2)' }, svg);
          const tx = s('text', { x: PW + 8, y: e.yy + 4, class: 'el' }, svg);
          tx.textContent = cfg.endLabel(e.r, e.q, e.r.v[0], small, p);
        }
        geo.push({ p, y, top, bot });
        y0 = bot;
      }
      // Axis labels go on top of the lines (with a paper halo), so a line never hides one.
      for (const t of tkl) svg.appendChild(t);
      for (const b of cfg.bands || []) {
        const a = Math.max(t0, P(b[0])), c = Math.min(t1, P(b[1])); if (c <= a) continue;
        s('rect', { x: x(a), y: T + GAP - 8, width: Math.max(2, x(c) - x(a)), height: H - B - T - GAP + 8, style: 'fill:var(--c2);opacity:.22' }, bandG);
      }
      const yb = H - B;
      s('line', { x1: 0, x2: PW, y1: yb, y2: yb, style: 'stroke:var(--ink2)' }, svg);
      for (const [t, lab] of timeTicks(t0, t1, Math.max(3, Math.floor(PW / (small ? 64 : 84))))) {
        const xx = x(t); if (xx < 0 || xx > PW) continue;
        s('line', { x1: xx, x2: xx, y1: yb, y2: yb + 4, style: 'stroke:var(--ink2)' }, svg);
        s('text', { x: xx, y: yb + 18, class: 'tkx', 'text-anchor': xx < 18 ? 'start' : xx > PW - 18 ? 'end' : 'middle' }, svg).textContent = cfg.xlabel ? cfg.xlabel(t, lab) : lab;
      }

      // Crosshair
      const g = s('g', { style: 'display:none', 'pointer-events': 'none' }, svg);
      const vl = s('line', { y1: T + GAP - 8, y2: yb, style: 'stroke:var(--ink2)', 'stroke-dasharray': '3 3' }, g);
      const dots = geo.flatMap(G => G.p.vis.map(r => ({ r, G, c: s('circle', { r: 4.5, 'stroke-width': 2, style: `fill:var(--paper);stroke:var(${r.color})` }, g) })));
      const hit = s('rect', { x: 0, y: 0, width: PW, height: H, fill: 'transparent' }, svg);
      const ref = dots.length ? dots[0].r : null;
      state = { x, PW, t0, t1, dots, g, vl, ref, geo };

      const show = tm => {
        if (!dots.length) return;
        let tt = null; const rows = [];
        for (const d of dots) {
          const i = nearest(d.r.t, tm); if (tt === null || Math.abs(d.r.t[i] - tm) < Math.abs(tt - tm)) tt = d.r.t[i];
        }
        for (const d of dots) {
          const i = atOrBefore(d.r.t, tt); if (i < 0 || tt - d.r.t[i] > 6 * DAY) { d.c.style.display = 'none'; continue; }
          d.c.style.display = ''; d.c.setAttribute('cx', x(d.r.t[i])); d.c.setAttribute('cy', d.G.y(d.r.v[i]));
          rows.push({ name: d.r.name, color: d.r.color, v: d.r.v[i], raw: d.r.raw[i], p: d.G.p });
        }
        if (cfg.sortTip) rows.sort((a, b) => b.v - a.v);
        cursor = tt;
        vl.setAttribute('x1', x(tt)); vl.setAttribute('x2', x(tt)); g.style.display = '';
        tip.innerHTML = `<b>${(cfg.tipDate || fmtDate)(tt)}</b>` + rows.map(r => `<div class="r"><i style="background:var(${r.color})"></i><span>${esc(r.name)}</span><em>${(cfg.tipfmt || r.p.fmt || String)(r.v, r.raw, r.p)}</em></div>`).join('') + (cfg.tipNote ? `<div class="m">${cfg.tipNote}</div>` : '');
        placeTip(tip, root, x(tt), T + GAP, PW);
      };
      const fromEvent = ev => { const r = svg.getBoundingClientRect(); return t0 + Math.min(Math.max(ev.clientX - r.left, 0), PW) / PW * (t1 - t0); };
      hit.addEventListener('pointermove', ev => show(fromEvent(ev)));
      hit.addEventListener('pointerdown', ev => show(fromEvent(ev)));
      hit.addEventListener('pointerleave', () => { g.style.display = 'none'; tip.classList.remove('on'); cursor = null; });
      state.show = show;
      if (animate) animatePaths(paths);
    }

    svg.addEventListener('keydown', ev => {
      if (!state || !state.ref || !['ArrowLeft', 'ArrowRight', 'Home', 'End', 'Escape'].includes(ev.key)) return;
      ev.preventDefault();
      const t = state.ref.t;
      if (ev.key === 'Escape') { state.g.style.display = 'none'; tip.classList.remove('on'); cursor = null; return; }
      let i = cursor == null ? t.length - 1 : atOrBefore(t, cursor);
      const stepN = ev.shiftKey ? 20 : 1;
      if (ev.key === 'ArrowLeft') i = Math.max(0, i - stepN);
      if (ev.key === 'ArrowRight') i = Math.min(t.length - 1, i + stepN);
      if (ev.key === 'Home') i = 0;
      if (ev.key === 'End') i = t.length - 1;
      state.show(t[i]);
    });
    svg.addEventListener('blur', () => { if (state) { state.g.style.display = 'none'; tip.classList.remove('on'); cursor = null; } });

    new ResizeObserver(() => draw(false)).observe(root);
    onView(root, () => { seen = true; draw(true); });
    return {
      setRange(k) { range = k; draw(false); svg.style.opacity = 0.35; requestAnimationFrame(() => { svg.style.transition = 'opacity .25s'; svg.style.opacity = 1; }); },
      toggle(id, on) { if (on) hidden.delete(id); else hidden.add(id); draw(false); },
      set(panels) { cfg.panels = panels; draw(seen); },
      get range() { return range; },
      visible: () => visible(),
      redraw: () => draw(false),
    };
  }

  /* ── Ranked bars ─────────────────────────────────────
     rows: [{id, name, note, value, label, tip}], marks: [{v, label}].
     Rows keep their element across updates, so a new ranking slides into place. */
  function bars(root, cfg) {
    const box = h('div', { class: 'bars', role: 'list' }, root);
    const tip = h('div', { class: 'tip', 'aria-hidden': 'true' }, root);
    const els = new Map();
    let first = true, seen = false, pending = null;

    function rowEl(r) {
      if (els.has(r.id)) return els.get(r.id);
      const row = h('div', { class: 'brow', role: 'listitem', tabindex: 0 });
      const n = h('div', { class: 'n' }, row);
      const tr = h('div', { class: 'track' }, row);
      const e = { row, n, tr, zero: h('div', { class: 'zero' }, tr), bar: h('div', { class: 'bar' }, tr), val: h('div', { class: 'val' }, tr), marks: [] };
      const over = () => {
        if (!e.r || !e.r.tip) return;
        tip.innerHTML = e.r.tip;
        const rr = row.getBoundingClientRect(), base = root.getBoundingClientRect();
        tip.classList.add('on');
        const w = tip.offsetWidth;
        tip.style.left = Math.max(0, Math.min(root.clientWidth - w, rr.left - base.left + rr.width * 0.42)) + 'px';
        tip.style.top = (rr.bottom - base.top + 6) + 'px';
      };
      row.addEventListener('pointerenter', over); row.addEventListener('focus', over);
      row.addEventListener('pointerleave', () => tip.classList.remove('on'));
      row.addEventListener('blur', () => tip.classList.remove('on'));
      els.set(r.id, e);
      return e;
    }

    function update(rows, opts = {}) {
      if (!seen && !reduce) { pending = [rows, opts]; return; }
      rows = rows.filter(r => r.value != null && isFinite(r.value));
      if (!cfg.keepOrder) rows.sort((a, b) => b.value - a.value);
      const before = new Map();
      for (const [id, e] of els) if (e.row.isConnected) before.set(id, e.row.getBoundingClientRect().top);
      const keep = new Set(rows.map(r => r.id));
      for (const [id, e] of els) if (!keep.has(id)) e.row.remove();
      const vals = rows.map(r => r.value).concat((cfg.marks || []).map(m => m.v));
      const lo = Math.min(0, ...vals), hi = Math.max(0, ...vals), span = hi - lo || 1;
      const X = v => (v - lo) / span * 100;
      // Leave room for value labels only on the side they sit.
      box.classList.toggle('allpos', lo >= 0); box.classList.toggle('allneg', hi <= 0 && lo < 0);
      for (const r of rows) {
        const e = rowEl(r); e.r = r;
        e.n.innerHTML = esc(r.name) + (r.note ? `<small>${esc(r.note)}</small>` : '');
        const a = X(Math.min(0, r.value)), b = X(Math.max(0, r.value));
        const color = r.color || ((r.sign ?? r.value) >= 0 ? 'var(--gain)' : 'var(--loss)');
        e.zero.style.left = X(0) + '%';
        const startW = first && !reduce;
        e.bar.className = 'bar ' + (r.value >= 0 ? 'pos' : 'neg');
        e.bar.style.background = color;
        if (startW) { e.bar.style.transition = 'none'; e.bar.style.left = X(0) + '%'; e.bar.style.width = '0%'; }
        e.val.textContent = r.label;
        e.val.className = 'val ' + (r.color ? 'nt' : (r.sign ?? r.value) >= 0 ? 'up' : 'dn');
        const place = () => {
          e.bar.style.left = a + '%'; e.bar.style.width = Math.max(0.4, b - a) + '%';
          e.val.style.left = r.value >= 0 ? `calc(${b}% + 6px)` : `calc(${a}% - 6px)`;
          e.val.style.transform = r.value >= 0 ? 'translateY(-50%)' : 'translate(-100%,-50%)';
        };
        if (startW) { e.bar.getBoundingClientRect(); e.bar.style.transition = ''; requestAnimationFrame(place); } else place();
        // Reference marks (for example "2x a typical week").
        e.marks.forEach(m => m.remove()); e.marks = (cfg.marks || []).map(m => h('div', { class: 'mark', style: `left:${X(m.v)}%` }, e.tr));
        box.appendChild(e.row);
      }
      if (cfg.marks && cfg.marks.length) {
        let ml = box.querySelector('.brow.mh');
        if (!ml) { ml = h('div', { class: 'brow mh', 'aria-hidden': 'true' }); h('div', { class: 'n' }, ml); h('div', { class: 'track' }, ml); }
        box.insertBefore(ml, box.firstChild);
        ml.lastChild.innerHTML = cfg.marks.map(m => `<span style="left:${X(m.v)}%">${esc(m.label)}</span>`).join('');
      }
      // FLIP: slide every surviving row from its old place to its new one.
      if (!first && !reduce) for (const r of rows) {
        const e = els.get(r.id), old = before.get(r.id);
        if (old == null) { e.row.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 300 }); continue; }
        const dy = old - e.row.getBoundingClientRect().top;
        if (Math.abs(dy) > 1) e.row.animate([{ transform: `translateY(${dy}px)` }, { transform: 'none' }], { duration: 520, easing: 'cubic-bezier(.2,.7,.2,1)' });
      }
      first = false;
    }
    onView(root, () => { seen = true; if (pending) { const p = pending; pending = null; update(...p); } });
    return { update };
  }

  /* ── Columns ─────────────────────────────────────────
     cats: [{label, tip}] in order; series: [{id, name, color, v: []}] aligned to cats.
     cfg.mode 'stack' (default) or 'group'; cfg.sign colours a single series by sign;
     cfg.overlay: [{name, color, v, kind: 'dot'|'line'}]; cfg.faded(i) marks provisional
     columns; cfg.fmt(v), cfg.yfmt(v), cfg.label (unit), cfg.thresholds [{v, label}],
     cfg.tick(i, cats) → label or null, cfg.height(W). set(cats, series, overlay) redraws. */
  function columns(root, cfg) {
    const key = h('div', { class: 'ckey', 'aria-hidden': 'true' }, root);
    const svg = s('svg', { class: 'chart', role: 'img', tabindex: 0, 'aria-label': cfg.aria || '' }, root);
    function legend() {
      const items = (cfg.sign ? (cfg.signNames ? [[cfg.signNames[0], cfg.sign[0] || '--gain', 'sq'], [cfg.signNames[1], cfg.sign[1] || '--loss', 'sq']] : []) : cfg.series.length < 2 ? [] : cfg.series.map(r => [r.name, r.color, 'sq']))
        .concat((cfg.overlay || []).filter(o => cfg.series.length > 1 || cfg.legendOverlay).map(o => [o.name, o.color, o.kind === 'line' ? 'ln' : 'dot']));
      key.innerHTML = items.map(([n, c, k]) => `<span><i class="${k}" style="--c:var(${c})"></i>${esc(n)}</span>`).join('');
      key.hidden = !items.length;
    }
    legend();
    const tip = h('div', { class: 'tip', 'aria-hidden': 'true' }, root);
    let seen = false, cur = null, state = null;
    const fmt = cfg.fmt || (v => num(v, 1));

    function draw(animate) {
      const W = root.clientWidth; if (!W || !cfg.cats.length) return;
      const small = W < 560;
      const H = cfg.height ? cfg.height(W) : Math.round(Math.max(240, Math.min(380, W * 0.45)));
      svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.setAttribute('height', H); svg.textContent = '';
      const n = cfg.cats.length, ser = cfg.series, ov = cfg.overlay || [];
      const group = cfg.mode === 'group' && ser.length > 1;
      // Value range: stacked sums by sign, or each value.
      let lo = 0, hi = 0;
      for (let i = 0; i < n; i++) {
        if (group) for (const r of ser) { const v = r.v[i]; if (v != null) { lo = Math.min(lo, v); hi = Math.max(hi, v); } }
        else {
          let p = 0, q = 0;
          for (const r of ser) { const v = r.v[i]; if (v == null) continue; if (v >= 0) p += v; else q += v; }
          lo = Math.min(lo, q); hi = Math.max(hi, p);
        }
        for (const o of ov) { const v = o.v[i]; if (v != null) { lo = Math.min(lo, v); hi = Math.max(hi, v); } }
      }
      for (const th of cfg.thresholds || []) { lo = Math.min(lo, th.v); hi = Math.max(hi, th.v); }
      if (cfg.min != null) lo = Math.min(lo, cfg.min);
      if (cfg.max != null) hi = Math.max(hi, cfg.max);
      const T = cfg.label ? 30 : 10, B = 26, R = cfg.right || 4, PW = W - R;
      const sc = yScale(lo, hi + (hi - lo) * 0.04, Math.max(3, Math.round((H - T - B) / 52)));
      const y = v => H - B - (v - sc.lo) / (sc.hi - sc.lo) * (H - T - B);
      if (cfg.label) s('text', { x: 0, y: 12, class: 'pl' }, svg).textContent = cfg.label;
      for (const v of sc.ticks) {
        s('line', { x1: 0, x2: PW, y1: y(v), y2: y(v), style: 'stroke:var(--grid)' }, svg);
        s('text', { x: 0, y: y(v) - 5, class: 'tk' }, svg).textContent = (cfg.yfmt || String)(v);
      }
      const band = PW / n, bw = Math.min(band * (group ? 0.84 : 0.72), group ? 44 : 30);
      const cx = i => band * (i + 0.5);
      const g = s('g', {}, svg);
      for (let i = 0; i < n; i++) {
        const faded = cfg.faded && cfg.faded(i);
        let p = 0, q = 0;
        ser.forEach((r, k) => {
          const v = r.v[i]; if (v == null || !isFinite(v)) return;
          const color = cfg.sign ? (v >= 0 ? (cfg.sign[0] || '--gain') : (cfg.sign[1] || '--loss')) : r.color;
          let a, b, x0, w;
          if (group) { w = bw / ser.length; x0 = cx(i) - bw / 2 + k * w; a = y(Math.max(0, v)); b = y(Math.min(0, v)); w = Math.max(1, w - (w > 4 ? 1.5 : 0)); }
          else { w = bw; x0 = cx(i) - bw / 2; if (v >= 0) { a = y(p + v); b = y(p); p += v; } else { a = y(q); b = y(q + v); q += v; } }
          s('rect', { x: x0, y: a, width: w, height: Math.max(0.6, b - a), rx: w > 8 ? 1.5 : 0, style: `fill:var(${color});opacity:${faded ? 0.42 : 1}`,
            stroke: ser.length > 1 && !group ? 'var(--paper)' : null, 'stroke-width': ser.length > 1 && !group ? 0.8 : null }, g);
        });
      }
      s('line', { x1: 0, x2: PW, y1: y(0), y2: y(0), style: 'stroke:var(--ink2)' }, svg);
      for (const th of cfg.thresholds || []) {
        s('line', { x1: 0, x2: PW, y1: y(th.v), y2: y(th.v), 'stroke-dasharray': '2 4', style: 'stroke:var(--mut)' }, svg);
        s('text', { x: PW - 4, y: y(th.v) - 5, class: 'thr', 'text-anchor': 'end' }, svg).textContent = th.label;
      }
      for (const o of ov) {
        if (o.kind === 'line') {
          // A missing value breaks the line rather than bridging it.
          let dd = '', pen = false, nPts = 0;
          o.v.forEach((v, i) => { if (v == null) { pen = false; return; } dd += (pen ? 'L' : 'M') + `${cx(i).toFixed(1)},${y(v).toFixed(1)}`; pen = true; nPts++; });
          if (nPts > 1) {
            const base = { d: dd, fill: 'none', 'stroke-linejoin': 'round', 'stroke-linecap': 'round' };
            s('path', { ...base, 'stroke-width': 5.8, class: 'lhalo' }, svg);
            s('path', { ...base, 'stroke-width': 3.9, style: `stroke:color-mix(in oklab, var(${o.color}) 62%, var(--edge))` }, svg);
            s('path', { ...base, 'stroke-width': 2.4, style: `stroke:var(${o.color})` }, svg);
          }
        } else o.v.forEach((v, i) => { if (v != null) s('circle', { cx: cx(i), cy: y(v), r: small ? 3 : 3.6, style: `fill:var(${o.color});stroke:var(--paper)`, 'stroke-width': 1.5 }, svg); });
      }
      // Category ticks: thinned to fit.
      const maxN = Math.max(3, Math.floor(PW / (small ? 46 : 58)));
      const every = Math.max(1, Math.ceil(n / maxN));
      for (let i = 0; i < n; i++) {
        const lab = cfg.tick ? cfg.tick(i, cfg.cats, every) : (i % every === (n - 1) % every ? cfg.cats[i].label : null);
        if (!lab) continue;
        const xx = cx(i);
        s('text', { x: xx, y: H - B + 17, class: 'tkx', 'text-anchor': xx < 16 ? 'start' : xx > PW - 16 ? 'end' : 'middle' }, svg).textContent = lab;
      }
      const hl = s('rect', { y: T - 4, height: H - B - T + 4, width: band, style: 'fill:var(--ink);opacity:0;pointer-events:none' }, svg);
      svg.insertBefore(hl, g);
      const hit = s('rect', { x: 0, y: 0, width: PW, height: H, fill: 'transparent' }, svg);
      const show = i => {
        cur = i;
        hl.setAttribute('x', band * i); hl.style.opacity = 0.06;
        const c = cfg.cats[i];
        const rows = ser.filter(r => r.v[i] != null).map(r => [r.name, cfg.sign ? (r.v[i] >= 0 ? (cfg.sign[0] || '--gain') : (cfg.sign[1] || '--loss')) : r.color, r.v[i]])
          .concat(ov.filter(o => o.v[i] != null).map(o => [o.name, o.color, o.v[i]]));
        tip.innerHTML = cfg.tip ? cfg.tip(i) : `<b>${esc(c.tip || c.label)}</b>` + rows.map(([nm, col, v]) =>
          `<div class="r"><i style="background:var(${col})"></i><span>${esc(nm)}</span><em>${fmt(v)}</em></div>`).join('') + (c.note ? `<div class="m">${esc(c.note)}</div>` : '');
        placeTip(tip, root, cx(i), T, PW);
      };
      const idx = ev => { const r = svg.getBoundingClientRect(); return Math.min(n - 1, Math.max(0, Math.floor((ev.clientX - r.left) / band))); };
      hit.addEventListener('pointermove', ev => show(idx(ev)));
      hit.addEventListener('pointerdown', ev => show(idx(ev)));
      hit.addEventListener('pointerleave', () => { hl.style.opacity = 0; tip.classList.remove('on'); cur = null; });
      state = { show, hl, n };
      if (animate && !reduce) {
        g.style.transformOrigin = `0 ${y(0)}px`;
        g.animate([{ transform: 'scaleY(0)' }, { transform: 'scaleY(1)' }], { duration: 700, easing: 'cubic-bezier(.2,.7,.2,1)' });
      }
    }
    svg.addEventListener('keydown', ev => {
      if (!state || !['ArrowLeft', 'ArrowRight', 'Home', 'End', 'Escape'].includes(ev.key)) return;
      ev.preventDefault();
      if (ev.key === 'Escape') { state.hl.style.opacity = 0; tip.classList.remove('on'); cur = null; return; }
      let i = cur == null ? state.n - 1 : cur;
      if (ev.key === 'ArrowLeft') i = Math.max(0, i - 1);
      if (ev.key === 'ArrowRight') i = Math.min(state.n - 1, i + 1);
      if (ev.key === 'Home') i = 0;
      if (ev.key === 'End') i = state.n - 1;
      state.show(i);
    });
    svg.addEventListener('blur', () => { if (state) { state.hl.style.opacity = 0; tip.classList.remove('on'); cur = null; } });
    new ResizeObserver(() => draw(false)).observe(root);
    onView(root, () => { seen = true; draw(true); });
    return { set(cats, series, overlay) { cfg.cats = cats; cfg.series = series; if (overlay) cfg.overlay = overlay; legend(); draw(false); }, redraw: () => draw(false) };
  }

  /* ── Sparkline ───────────────────────────────────── */
  function spark(svgEl, t, v, opts = {}) {
    const W = opts.w || 110, H = opts.h || 24;
    svgEl.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svgEl.setAttribute('preserveAspectRatio', 'none');
    svgEl.textContent = '';
    const lo = Math.min(...v, opts.base ?? Infinity), hi = Math.max(...v, opts.base ?? -Infinity);
    const x = i => i / (v.length - 1) * (W - 4) + 2, y = val => H - 3 - (val - lo) / ((hi - lo) || 1) * (H - 6);
    if (opts.base != null) s('line', { x1: 0, x2: W, y1: y(opts.base), y2: y(opts.base), style: 'stroke:var(--rule2)', 'stroke-dasharray': '2 2', 'vector-effect': 'non-scaling-stroke' }, svgEl);
    const d = v.map((q, i) => (i ? 'L' : 'M') + x(i).toFixed(2) + ',' + y(q).toFixed(2)).join('');
    s('path', { d, fill: 'none', 'stroke-width': opts.width || 1.3, 'stroke-linejoin': 'round', 'vector-effect': 'non-scaling-stroke', style: `stroke:var(${opts.color || '--ink2'})` }, svgEl);
    s('circle', { cx: x(v.length - 1), cy: y(v[v.length - 1]), r: 2, style: `fill:var(${opts.color || '--ink'})` }, svgEl);
    return { x, y, W, H };
  }

  /* ── CSV ─────────────────────────────────────────── */
  function csv(name, header, rows) {
    const body = [header].concat(rows).map(r => r.map(c => {
      const t = c == null ? '' : String(c);
      return /[",\n]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t;
    }).join(',')).join('\n');
    // A framed viewer (an artifact preview) blocks downloads, so copy instead.
    if (framed) return navigator.clipboard.writeText(body);
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([body], { type: 'text/csv' }));
    a.download = name + '.csv';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    return Promise.resolve();
  }
  const framed = (() => { try { return window.self !== window.top; } catch (e) { return true; } })();

  return { s, h, esc, signed, num, level, P, fmtDate, fmtDay, fmtMonth, iso, decode, atOrBefore, nearest, anchor, change, yScale, niceStep, timeTicks, textWidth, segmented, placeTip, onView, animatePaths, line, bars, columns, spark, csv, framed, MON, DAY, MINUS, reduce };
})();
