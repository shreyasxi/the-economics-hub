/* Monetaria web edition: the About page.
   Built from about.json, which export_about.py writes from config/resources.py
   and config/analysis.py: the same words the Streamlit Research & About page
   shows. Text from those files that carries HTML (entities, emphasis) is the
   owner's own copy and is inserted as HTML; everything else is escaped.
   The page shows one thing at a time where it can: the methods of one page
   behind tabs, and the sources filtered to those used here or not. */
(() => {
  const { h, esc, fmtDate, P, segmented } = MC;
  const { section, cap } = PG;
  const D = PG.data();
  const safe = u => /^https:\/\//.test(u || '') ? u : null;
  const ext = (label, url, cls = '') => safe(url) ? `<a class="${cls}" href="${esc(url)}" target="_blank" rel="noopener">${esc(label)}<span class="ext" aria-hidden="true">↗</span></a>` : esc(label);
  const AUTHOR = 'Shreyas Urgunde';

  /* ── 01 The project ──────────────────────────────── */
  function about() {
    const grid = section('about', 'The project', '', 'Why Monetaria exists, in the author’s words');
    const prose = h('div', { class: 'c8 ab-prose' }, grid);
    prose.innerHTML = D.intro.map(p => `<p>${p}</p>`).join('');
    const card = h('aside', { class: 'c4 ab-card', 'aria-label': 'About the author' }, grid);
    const want = ['Academic website', 'LinkedIn', 'GitHub', 'System architecture', 'Source code'];
    const links = want.map(l => D.links.find(x => x.label === l)).filter(Boolean);
    const initials = AUTHOR.split(' ').map(w => w[0]).join('');
    const photo = /^data:image\/jpeg;base64,/.test(D.portrait || '')
      ? `<img class="ab-photo" src="${D.portrait}" width="400" height="500" alt="${AUTHOR}">`
      : `<div class="ab-mono" aria-hidden="true">${initials}</div>`;
    card.innerHTML = `${photo}
      <p class="ab-k">Researched and maintained by</p><p class="ab-name">${AUTHOR}</p>
      <p class="ab-cred">MSc Finance, Warwick Business School</p>
      <p class="ab-role">Beyond macroeconomics, my work focuses on empirical finance, econometrics, and applied economic analysis.</p>
      <div class="ab-links">${links.map(x => ext(x.label, x.url, 'ab-pill')).join('')}</div>`;
  }

  /* ── 02 The newsletter ───────────────────────────── */
  function newsletter() {
    const N = D.newsletter;
    const grid = section('newsletter', 'The newsletter', '',
      N.posts.length ? `${cap(PG.word(N.posts.length))} essays to start with` : 'The Economics Hub on Substack');
    const band = h('div', { class: 'c12 ab-band' }, grid);
    const posts = N.posts.map(p => {
      const url = safe(p.url); if (!url) return '';
      const cover = safe(p.cover);
      const meta = [p.new ? '<span class="ab-new">New</span>' : '', `<span>${fmtDate(P(p.date))}</span>`, p.minutes ? `<span>${p.minutes} min read</span>` : ''].filter(Boolean).join('<span aria-hidden="true">·</span>');
      return `<a class="ab-essay" href="${esc(url)}" target="_blank" rel="noopener">
        <span class="ab-cover">${cover ? `<img src="${esc(cover)}" alt="" loading="lazy">` : ''}</span>
        <span class="ab-meta">${meta}</span>
        <span class="ab-etitle">${esc(p.title)}</span>
        ${p.subtitle ? `<span class="ab-esub">${esc(p.subtitle)}</span>` : ''}</a>`;
    }).join('');
    band.innerHTML = `<div class="ab-band-top">
        <div><p class="ab-band-t"><b>The Economics Hub</b> is the newsletter that goes with Monetaria: essays on Substack that connect the data here to the themes behind it.</p></div>
        <div class="ab-cta">${ext('Subscribe on Substack', N.url, 'ab-sub')}${ext('All essays', N.archive, 'ab-more')}</div>
      </div>${posts ? `<div class="ab-shelf">${posts}</div>` : ''}`;
  }

  /* ── 03 Methods ──────────────────────────────────── */
  function methods() {
    const grid = section('methods', 'Methods', D.methods_intro, 'Inputs, calculations and timing');
    const rules = [
      ['Drawn from the data', 'Every chart is drawn in the browser from the data, not from an image: hover for exact values, change the range, and copy or download the numbers behind it.'],
      ['Words from the same numbers', 'Titles and notes that quote a number are computed from the same data the chart draws, so the words cannot disagree with the figure.'],
      ['Nothing estimated', 'Nothing is estimated or filled in. A series that fails to download is left out, and named in the page’s notes.'],
      ['One scale to a panel', 'There are no dual axes: two measures on different scales go in stacked panels that share one time axis.'],
    ];
    const pr = h('div', { class: 'c12 ab-principles' }, grid);
    pr.innerHTML = `<h3 class="ab-h3">How the charts on this site are made</h3>
      <ol>${rules.map(([t, d], i) => `<li><b>${t}</b><p>${d}</p></li>`).join('')}</ol>`;

    // Each page's sources, method and timing, one page at a time.
    const box = h('div', { class: 'c12 ab-guide' }, grid);
    h('h3', { class: 'ab-h3' }, box, 'Page by page');
    const shell = h('div', { class: 'ab-tabshell' }, box);
    const list = h('div', { class: 'ab-tabs', role: 'tablist', 'aria-label': 'Methods by page' }, shell);
    const tabs = [], panels = [];
    D.methods.forEach((m, i) => {
      const id = 'ab-m' + i;
      const b = h('button', { type: 'button', role: 'tab', id: id + '-t', 'aria-controls': id, 'aria-selected': String(!i), tabindex: i ? '-1' : '0' }, list);
      b.innerHTML = m.name;
      const p = h('div', { class: 'ab-panel', role: 'tabpanel', id, 'aria-labelledby': id + '-t' }, shell);
      p.hidden = !!i;
      p.innerHTML = `<header><h4>${m.name}</h4><span class="ab-cad">${esc(m.cadence)}</span></header>
        <dl class="ab-cols">${m.points.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl>`;
      tabs.push(b); panels.push(p);
    });
    const pick = (i, focus) => {
      tabs.forEach((b, j) => { b.setAttribute('aria-selected', String(i === j)); b.tabIndex = i === j ? 0 : -1; panels[j].hidden = i !== j; });
      if (focus) tabs[i].focus();
      tabs[i].scrollIntoView({ block: 'nearest', inline: 'nearest' });
    };
    tabs.forEach((b, i) => {
      b.addEventListener('click', () => pick(i));
      b.addEventListener('keydown', ev => {
        const n = tabs.length, to = { ArrowRight: (i + 1) % n, ArrowLeft: (i - 1 + n) % n, Home: 0, End: n - 1 }[ev.key];
        if (to != null) { ev.preventDefault(); pick(to, true); }
      });
    });
  }

  /* ── 04 Resources ────────────────────────────────── */
  function resources() {
    const used = D.sources.reduce((a, g) => a + g.items.filter(x => x.used).length, 0);
    const all = D.sources.reduce((a, g) => a + g.items.length, 0);
    const grid = section('resources', 'Resources',
      `The data portals behind Monetaria, and others worth knowing. <b>${used} of the ${all}</b> are used on this site, marked <span class="ab-tag">Used here</span>.`,
      `${used} sources used, ${all - used} more worth knowing`);
    const bar = h('div', { class: 'c12 ab-filter' }, grid);
    const wrap = h('div', { class: 'c12 ab-groups' }, grid);
    wrap.innerHTML = D.sources.map(g => {
      const n = g.items.filter(x => x.used).length;
      return `<section class="ab-group"><header><h3>${esc(g.group)}</h3><span>${n} of ${g.items.length} used here</span></header>
        <ul>${g.items.map(x => `<li data-used="${x.used ? 1 : 0}">
          <div class="ab-src">${ext(x.name, x.url)}${x.used ? '<span class="ab-tag">Used here</span>' : ''}${x.paywall ? '<span class="ab-tag pw">Subscription</span>' : ''}</div>
          <p>${esc(x.note)}</p></li>`).join('')}</ul></section>`;
    }).join('');
    const show = k => {
      for (const g of wrap.querySelectorAll('.ab-group')) {
        let any = false;
        for (const li of g.querySelectorAll('li')) {
          const on = k === 'all' || (k === 'used') === (li.dataset.used === '1');
          li.hidden = !on; any = any || on;
        }
        g.hidden = !any;
      }
    };
    segmented(bar, [['all', `All ${all}`], ['used', `Used here · ${used}`], ['more', `Worth knowing · ${all - used}`]], 'all', show, 'Show sources');
  }

  PG.theme();
  about();
  newsletter();
  methods();
  resources();
  PG.navigation();
})();
