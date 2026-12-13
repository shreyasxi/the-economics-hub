/* Monetaria web edition: the About page.
   Built from about.json, which export_about.py writes from config/resources.py
   and config/analysis.py: the same words the Streamlit Research & About page
   shows. Text from those files that carries HTML (entities, emphasis) is the
   owner's own copy and is inserted as HTML; everything else is escaped. */
(() => {
  const { h, esc, fmtDate, P } = MC;
  const { section, cap } = PG;
  const D = PG.data();
  const safe = u => /^https:\/\//.test(u || '') ? u : null;
  const ext = (label, url, cls = '') => safe(url) ? `<a class="${cls}" href="${esc(url)}" target="_blank" rel="noopener">${esc(label)}<span class="ext" aria-hidden="true">↗</span></a>` : esc(label);

  /* ── 01 About Monetaria ──────────────────────────── */
  function about() {
    const grid = section('about', 'The project', '', 'Why Monetaria exists, in the author’s words');
    const prose = h('div', { class: 'c8 prose' }, grid);
    prose.innerHTML = D.intro.map(p => `<p>${p}</p>`).join('');
    const card = h('aside', { class: 'c4 author', 'aria-label': 'About the author' }, grid);
    const want = ['Academic website', 'LinkedIn', 'GitHub', 'System architecture', 'Source code'];
    const links = want.map(l => D.links.find(x => x.label === l)).filter(Boolean);
    card.innerHTML = `<p class="alab">Researched and maintained by</p><p class="aname">Shreyas Urgunde</p>
      <p class="adesc">Builds and runs Monetaria, from the data pipeline to the charts, and writes The Economics Hub newsletter on Substack.</p>
      <ul class="alinks">${links.map(x => `<li>${ext(x.label, x.url)}</li>`).join('')}</ul>`;
  }

  /* ── 02 The newsletter ───────────────────────────── */
  function newsletter() {
    const N = D.newsletter;
    const grid = section('newsletter', 'The newsletter',
      '<b>The Economics Hub</b> is the newsletter that goes with Monetaria: essays on Substack that connect the data here to the themes behind it.',
      N.posts.length ? `${cap(PG.word(N.posts.length))} essays to start with` : 'The Economics Hub on Substack');
    const bar = h('div', { class: 'c12 nlbar' }, grid);
    bar.innerHTML = `${ext('Subscribe on Substack', N.url, 'subbtn')} ${ext('All essays', N.archive, 'nlall')}`;
    if (!N.posts.length) return;
    const shelf = h('div', { class: 'c12 essays' }, grid);
    shelf.innerHTML = N.posts.map(p => {
      const url = safe(p.url); if (!url) return '';
      const cover = safe(p.cover);
      const meta = [p.new ? '<span class="enew">New</span>' : '', `<span>${fmtDate(P(p.date))}</span>`, p.minutes ? `<span>${p.minutes} min read</span>` : ''].filter(Boolean).join('');
      return `<a class="essay" href="${esc(url)}" target="_blank" rel="noopener">
        <span class="ecover">${cover ? `<img src="${esc(cover)}" alt="" loading="lazy">` : ''}</span>
        <span class="emeta">${meta}</span>
        <span class="etitle">${esc(p.title)}</span>
        ${p.subtitle ? `<span class="esub">${esc(p.subtitle)}</span>` : ''}</a>`;
    }).join('');
  }

  /* ── 03 Methods ──────────────────────────────────── */
  function methods() {
    const grid = section('methods', 'Methods', D.methods_intro, 'Inputs, calculations and timing');
    const rules = h('div', { class: 'c12 mrules' }, grid);
    rules.innerHTML = `<h3>How the charts on this site are made</h3><ul>
      <li>Every chart is drawn in the browser from the data, not from an image: hover for exact values, change the range, and copy or download the numbers behind it.</li>
      <li>Titles and notes that quote a number are computed from the same data the chart draws, so the words cannot disagree with the figure.</li>
      <li>Nothing is estimated or filled in. A series that fails to download is left out, and named in the page’s notes.</li>
      <li>There are no dual axes: two measures on different scales go in stacked panels that share one time axis.</li></ul>`;
    for (const m of D.methods) {
      const b = h('article', { class: 'c6 mblock' }, grid);
      b.innerHTML = `<h3>${m.name}</h3><p class="mcad">${esc(m.cadence)}</p>
        <dl>${m.points.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl>`;
    }
  }

  /* ── 04 Resources ────────────────────────────────── */
  function resources() {
    const used = D.sources.reduce((a, g) => a + g.items.filter(x => x.used).length, 0);
    const all = D.sources.reduce((a, g) => a + g.items.length, 0);
    const grid = section('resources', 'Resources',
      `The data portals behind Monetaria, and others worth knowing. <b>${used} of the ${all}</b> are used on this site, marked <span class="used">Used here</span>.`,
      `${used} sources used, ${all - used} more worth knowing`);
    for (const g of D.sources) {
      const b = h('div', { class: 'c6 rgroup' }, grid);
      b.innerHTML = `<h3>${esc(g.group)}</h3><ul>${g.items.map(x => `<li>
        <div class="rname">${ext(x.name, x.url)}${x.used ? '<span class="used">Used here</span>' : ''}${x.paywall ? '<span class="pw">Subscription</span>' : ''}</div>
        <p>${esc(x.note)}</p></li>`).join('')}</ul>`;
    }
  }

  PG.theme();
  about();
  newsletter();
  methods();
  resources();
  PG.navigation();
})();
