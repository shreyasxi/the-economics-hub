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
  let figN = 0;
  const main = () => document.getElementById('sections');

  function section(id, name, note, summary) {
    const sec = h('section', { class: 'sec', id, 'aria-labelledby': id + '-h' }, main());
    const head = h('div', { class: 'sechead' }, sec);
    h('h2', { id: id + '-h' }, head, name);
    const p = h('p', { class: 'secnote' }, head);
    if (note) p.innerHTML = note;
    inside.push({ id, name, summary });
    const grid = h('div', { class: 'figgrid' }, sec);
    grid.note = html => { p.innerHTML = html; };
    grid.summary = text => { inside.find(x => x.id === id).summary = text; };
    return grid;
  }

  /* "About this chart": each figure's description sits behind an (i) button beside
     the title. Hovering shows it on a desktop; a click or tap pins it open, and a
     second click, a click elsewhere or Escape closes it. One is open at a time. */
  let openInfo = null;
  function setInfo(btn, box, on, pin) {
    if (on && openInfo && openInfo.btn !== btn) setInfo(openInfo.btn, openInfo.box, false);
    btn.setAttribute('aria-expanded', String(on));
    box.classList.toggle('on', on);
    if (on) openInfo = { btn, box, pin: !!pin };
    else if (openInfo && openInfo.btn === btn) openInfo = null;
  }
  document.addEventListener('click', ev => {
    if (openInfo && !openInfo.box.contains(ev.target) && !openInfo.btn.contains(ev.target)) setInfo(openInfo.btn, openInfo.box, false);
  });
  document.addEventListener('keydown', ev => {
    if (ev.key !== 'Escape' || !openInfo) return;
    const b = openInfo.btn; setInfo(b, openInfo.box, false); b.focus();
  });
  const hoverable = matchMedia('(hover: hover) and (pointer: fine)').matches;
  const INFO_ICON = '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.9" fill="none" stroke="currentColor" stroke-width="1.3"/><circle cx="8" cy="4.85" r=".95" fill="currentColor"/><path d="M8 7.3v4.4" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>';

  function figure(grid, o) {
    figN++;
    const f = h('figure', { class: `fx ${o.span || 'c12'} reveal`, id: o.id || 'figure-' + figN }, grid);
    const head = h('figcaption', { class: 'fhead' }, f);
    h('a', { class: 'fnum', href: '#' + f.id }, head, 'Figure ' + figN);
    const trow = h('div', { class: 'ftrow' }, head);
    const title = h('h3', { class: 'ftitle' }, trow, o.title || '');
    let sub = null;
    if (o.sub) {
      const id = f.id + '-about';
      const btn = h('button', { class: 'finfo', type: 'button', 'aria-label': 'About this chart', 'aria-expanded': 'false', 'aria-controls': id }, trow);
      btn.innerHTML = INFO_ICON;
      const box = h('div', { class: 'fabout', id, role: 'note' }, head);
      h('p', { class: 'fablab' }, box, 'About this chart');
      sub = h('div', { class: 'fabody' }, box);
      sub.innerHTML = o.sub;
      f.setAttribute('aria-describedby', id);
      btn.addEventListener('click', ev => {
        ev.stopPropagation();
        const pinned = openInfo && openInfo.btn === btn && openInfo.pin;
        setInfo(btn, box, !pinned, true);
      });
      if (hoverable) {
        let timer;
        const mine = () => openInfo && openInfo.btn === btn;
        const enter = () => { clearTimeout(timer); if (!mine()) setInfo(btn, box, true, false); };
        const leave = () => { clearTimeout(timer); timer = setTimeout(() => { if (mine() && !openInfo.pin) setInfo(btn, box, false); }, 180); };
        btn.addEventListener('pointerenter', enter); btn.addEventListener('pointerleave', leave);
        box.addEventListener('pointerenter', () => clearTimeout(timer)); box.addEventListener('pointerleave', leave);
      }
    }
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
    for (const c of [].concat(o.change)) h('div', { class: 'c' }, el).innerHTML = c;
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
    // The notes sit closed behind their heading; a link to #notes opens them.
    const n = document.getElementById('method-count'), box = document.getElementById('method-box');
    if (n) n.textContent = String(m.children.length);
    const openIf = () => { if (box && location.hash === '#notes') box.open = true; };
    openIf(); window.addEventListener('hashchange', openIf);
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
    // The small wordmark shows once the nameplate scrolls away, and always on a page without one.
    const plate = document.querySelector('.nameplate');
    if (plate) new IntersectionObserver(es => bar.classList.toggle('past', !es[0].isIntersecting), { rootMargin: '-60px 0px 0px 0px' }).observe(plate);
    else bar.classList.add('past');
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
