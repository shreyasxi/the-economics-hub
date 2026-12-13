/* Monetaria web edition: the page kit every edition shares (global PG).
   Sections, numbered figures, chips, key-figure tiles, notes, the section
   navigation and the theme switch. Each edition's own script builds its
   content with these, so the three pages read as one publication. */
const PG = (() => {
  const { s, h, esc, signed, num, fmtDate, onView, csv, iso, spark } = MC;

  /* ── Words ───────────────────────────────────────── */
  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  const MON3 = MONTHS.map(m => m.slice(0, 3));
  const WORDS = ['none', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve'];
  const word = n => n < WORDS.length ? WORDS[n] : String(n);
  const cap = t => t.charAt(0).toUpperCase() + t.slice(1);
  const ofN = (k, n) => k === n ? `all ${word(n)}` : k === 0 ? `none of the ${word(n)}` : `${word(k)} of ${word(n)}`;
  const OfN = (k, n) => cap(ofN(k, n));
  const list = a => a.length <= 1 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1];
  const longDate = t => { const d = new Date(t); return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`; };
  const longDay = t => { const d = new Date(t); return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`; };
  const monthName = t => { const d = new Date(t); return `${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`; };
  const monShort = t => { const d = new Date(t); return `${MON3[d.getUTCMonth()]} ${d.getUTCFullYear()}`; };
  const pct = (v, dp = 1) => signed(v, dp) + '%';
  const pp = (v, dp = 1) => signed(v, dp) + ' pp';
  const bp = v => signed(v, 0) + ' bp';
  const ym = m => Date.UTC(+m.slice(0, 4), +m.slice(5, 7) - 1, 1);       // "2026-10" → ms

  /* ── Scaffolding ─────────────────────────────────── */
  const inside = [];
  let figN = 0, secN = 0;
  const main = () => document.getElementById('sections');

  function section(id, name, note, summary) {
    secN++;
    const sec = h('section', { class: 'sec', id, 'aria-labelledby': id + '-h' }, main());
    const head = h('div', { class: 'sechead' }, sec);
    h('div', { class: 'secnum' }, head, String(secN).padStart(2, '0'));
    h('h2', { id: id + '-h' }, head, name);
    const p = h('p', { class: 'secnote' }, head);
    if (note) p.innerHTML = note;
    inside.push({ id, name, summary });
    const grid = h('div', { class: 'figgrid' }, sec);
    grid.note = html => { p.innerHTML = html; };
    grid.summary = text => { inside.find(x => x.id === id).summary = text; };
    return grid;
  }

  function figure(grid, o) {
    figN++;
    const f = h('figure', { class: `fx ${o.span || 'c12'} reveal`, id: o.id || 'figure-' + figN }, grid);
    const head = h('figcaption', { class: 'fhead' }, f);
    h('a', { class: 'fnum', href: '#' + f.id }, head, 'Figure ' + figN);
    const title = h('h3', { class: 'ftitle' }, head, o.title || '');
    const sub = o.sub ? h('p', { class: 'fsub' }, head) : null;
    if (sub) sub.innerHTML = o.sub;
    const controls = h('div', { class: 'controls' }, f);
    const plot = h('div', { class: 'plot' }, f);
    const foot = h('div', { class: 'ffoot' }, f);
    const src = h('span', { class: 'src' }, foot);
    src.innerHTML = o.source || '';
    if (o.csv) {
      const label = MC.framed ? 'Copy CSV' : 'Download CSV';
      const b = h('button', { class: 'act', type: 'button' }, foot, label);
      const flash = msg => { b.textContent = msg; setTimeout(() => { b.textContent = label; }, 1800); };
      b.addEventListener('click', () => {
        let done;
        try { done = Promise.resolve(o.csv()); } catch (e) { done = Promise.reject(e); }
        done.then(() => { if (MC.framed) flash('Copied'); }, () => flash(MC.framed ? 'Copy blocked' : 'Download failed'));
      });
    }
    foot.insertAdjacentHTML('beforeend', '<svg class="wm" viewBox="0 0 88.458 17.68" role="img" aria-label="The Economics Hub"><use href="#wm"/></svg>');
    onView(f, () => f.classList.add('in'));
    return { f, title, sub, controls, plot, src };
  }

  function chips(parent, items, onToggle) {
    const box = h('div', { class: 'chips' }, parent);
    for (const it of items) {
      const b = h('button', { class: 'chip', type: 'button', 'aria-pressed': String(!it.off) }, box);
      b.innerHTML = `<i style="background:var(${it.color})"></i>${esc(it.name)}`;
      b.addEventListener('click', () => {
        const on = b.getAttribute('aria-pressed') !== 'true';
        b.setAttribute('aria-pressed', String(on));
        onToggle(it.id, on);
      });
    }
    return box;
  }

  const seriesCsv = (name, list_, valueName = 'value') => () => csv(name, ['series', 'date', valueName],
    list_.flatMap(r => r.t.map((t, i) => [r.name, iso(t), r.v[i]])));

  /* A key-figure tile: label, value, change line, and a sparkline whose scrub
     shows the value on any date. `fmt` formats a value, `when` a date. */
  function tile(box, o) {
    const el = h('div', { class: 'kf' }, box);
    h('div', { class: 'l' }, el).innerHTML = `<span>${esc(o.label)}</span>`;
    const last = o.v.length - 1;
    const v = h('div', { class: 'v' }, el, o.fmt(o.v[last]));
    const cl = h('div', { class: 'c' }, el);
    cl.innerHTML = o.change;
    if (o.v.length < 2) return el;
    const sv = s('svg', { 'aria-hidden': 'true' }, el);
    const geo = spark(sv, o.t, o.v, { w: 200, h: 36, color: '--ink2', base: o.base });
    const g = s('g', { style: 'display:none' }, sv);
    const vl = s('line', { y1: 0, y2: geo.H, style: 'stroke:var(--mut)', 'stroke-dasharray': '2 2', 'vector-effect': 'non-scaling-stroke' }, g);
    const dot = s('circle', { r: 2.6, style: 'fill:var(--ink)' }, g);
    const when = o.when || fmtDate;
    const scrub = ev => {
      const b = sv.getBoundingClientRect();
      const i = Math.round(Math.min(Math.max((ev.clientX - b.left) / b.width, 0), 1) * last);
      g.style.display = ''; vl.setAttribute('x1', geo.x(i)); vl.setAttribute('x2', geo.x(i));
      dot.setAttribute('cx', geo.x(i)); dot.setAttribute('cy', geo.y(o.v[i]));
      v.textContent = o.fmt(o.v[i]); cl.innerHTML = `<em>${esc(when(o.t[i]))}</em>`;
    };
    sv.addEventListener('pointermove', scrub); sv.addEventListener('pointerdown', scrub);
    sv.addEventListener('pointerleave', () => { g.style.display = 'none'; v.textContent = o.fmt(o.v[last]); cl.innerHTML = o.change; });
    return el;
  }
  const changeLine = (dir, text, note) => `<span class="tri ${dir}">${text}</span> <em>${note}</em>`;

  /* ── Notes, navigation, theme ────────────────────── */
  function notes(items, problems) {
    const m = document.getElementById('method-list');
    m.innerHTML = items.map(t => `<li>${t}</li>`).join('') +
      (problems && problems.length ? `<li class="problems">Left out this edition: ${problems.map(esc).join('; ')}.</li>` : '');
  }

  function navigation() {
    const ol = document.getElementById('inside-list');
    ol.innerHTML = inside.map(x => `<li><a href="#${x.id}"><b>${esc(x.name)}</b><span>${esc(x.summary || '')}</span></a></li>`).join('');
    const nav = document.getElementById('secnav');
    nav.innerHTML = inside.map(x => `<a href="#${x.id}">${esc(x.name)}</a>`).join('');
    const links = [...nav.querySelectorAll('a')];
    const io = new IntersectionObserver(es => {
      for (const e of es) if (e.isIntersecting) {
        for (const a of links) a.setAttribute('aria-current', String(a.getAttribute('href') === '#' + e.target.id));
        const cur = links.find(a => a.getAttribute('aria-current') === 'true');
        if (cur) cur.scrollIntoView({ block: 'nearest', inline: 'nearest' });
      }
    }, { rootMargin: '-30% 0px -60% 0px' });
    for (const x of inside) io.observe(document.getElementById(x.id));
    const bar = document.getElementById('topbar');
    const plateIO = new IntersectionObserver(es => bar.classList.toggle('past', !es[0].isIntersecting), { rootMargin: '-60px 0px 0px 0px' });
    plateIO.observe(document.querySelector('.nameplate'));
  }

  function theme() {
    const btn = document.getElementById('theme');
    const root = document.documentElement;
    let saved = null;
    try { saved = localStorage.getItem('monetaria-theme'); } catch (e) { /* storage may be off */ }
    const set = t => { root.dataset.theme = t; btn.setAttribute('aria-label', t === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'); };
    set(saved || root.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));
    btn.addEventListener('click', () => {
      const t = root.dataset.theme === 'dark' ? 'light' : 'dark';
      set(t);
      try { localStorage.setItem('monetaria-theme', t); } catch (e) { /* ignore */ }
    });
  }

  const data = () => JSON.parse(document.getElementById('page-data').textContent);
  const content = () => JSON.parse(document.getElementById('edition-content').textContent || '{}');

  return { MONTHS, MON3, word, cap, ofN, OfN, list, longDate, longDay, monthName, monShort, pct, pp, bp, ym,
    section, figure, chips, seriesCsv, tile, changeLine, notes, navigation, theme, data, content, num };
})();
