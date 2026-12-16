/* Monetaria web edition: the India page.
   Built from india.json, which the export reads through the India dashboard's
   own loaders. Every title and note that quotes a number is computed here from
   the data the figure draws. */
(() => {
  const { h, esc, signed, num, P, fmtDate, fmtDay, fmtMonth, iso, decode, atOrBefore, anchor, change,
    segmented, line, bars, columns, spark, csv, MON, DAY } = MC;
  const { MONTHS, word, cap, ofN, OfN, list, longDate, monthName, pct, pp, bp, ym, section, figure, chips } = PG;
  const D = PG.data();
  const CONTENT = PG.content();     // the written headline and standfirst, when there is one

  /* ── Data helpers ────────────────────────────────── */
  const dec = r => (r && r.d0 ? decode(r) : null);
  const S = {};
  for (const k in D.monthly || {}) if (D.monthly[k] && D.monthly[k].d0) S[k] = decode(D.monthly[k]);
  const last = r => r.v[r.v.length - 1];
  const prev = r => r.v[r.v.length - 2];
  const lastT = r => r.t[r.t.length - 1];
  const mon = t => MONTHS[new Date(t).getUTCMonth()];
  const mon3 = t => MON[new Date(t).getUTCMonth()];
  const kv = (k, v) => `<div class="r"><i></i><span>${esc(k)}</span><em>${v}</em></div>`;
  const p1 = v => num(v, 1) + '%';
  const p2 = v => num(v, 2) + '%';
  const cr = v => '₹' + num(v, 0) + ' cr';
  const lcr = v => '₹' + num(Math.abs(v), 2) + ' lakh cr';
  const usd = v => '$' + num(v, 1) + 'bn';
  const ord = n => { const k = Math.round(n), t = k % 100; return k + (t > 10 && t < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][k % 10] || 'th'); };
  const monthCats = ts => ts.map(t => { const d = new Date(t); return { label: d.getUTCMonth() === 0 ? String(d.getUTCFullYear()) : MON[d.getUTCMonth()], tip: fmtMonth(t) }; });
  const between = (a, b) => a > b ? 'above' : 'below';
  // The latest value against history: the last earlier observation at least as high (or low).
  const since = (r, higher) => { const n = r.v.length - 1, x = r.v[n]; for (let i = n - 1; i >= 0; i--) if (higher ? r.v[i] >= x : r.v[i] <= x) return r.t[i]; return null; };
  const ALL = [['1Y', '1Y'], ['3Y', '3Y'], ['5Y', '5Y'], ['MAX', 'Max']];
  // Daily columns: label the first column of each month, thinned to quarters or years over long spans.
  const monthTick = (i, c) => {
    const d = new Date(c[i].t), m = d.getUTCMonth();
    if (i && new Date(c[i - 1].t).getUTCMonth() === m) return null;
    const span = (c[c.length - 1].t - c[0].t) / DAY, step = span > 1500 ? 12 : span > 700 ? 6 : span > 400 ? 3 : 1;
    if (m % step || (i === 0 && d.getUTCDate() > 8)) return null;
    return m === 0 ? String(d.getUTCFullYear()) : MON[m];
  };

  function lineFig(grid, o) {
    const F = figure(grid, {
      span: o.span, title: o.title, sub: o.sub, source: o.source,
      csv: () => csv(o.file, ['series', 'date', 'value'], o.panels.flatMap(p => p.series.flatMap(r => r.t.map((t, i) => [r.name, iso(t), r.v[i]])))),
    });
    const L = line(F.plot, {
      panels: o.panels, range: o.range || 'MAX', height: o.height || (o.panels.length > 1 ? (W => Math.round(Math.max(350, Math.min(470, W * 0.85)))) : undefined),
      endLabel: o.endLabel || ((r, q, f, small, p) => `${small ? r.short || r.name : r.name} ${((p && p.fmt) || o.fmt || String)(q)}`),
      sortTip: o.sortTip, xlabel: o.xlabel, tipDate: o.tipDate, hidden: o.hidden, aria: o.title,
    });
    if (o.ranges) segmented(F.controls, o.ranges, o.range || 'MAX', k => L.setRange(k), 'Range');
    if (o.chips) chips(F.controls, o.chips, (id, on) => L.toggle(id, on));
    return { F, L };
  }

  function colFig(grid, o) {
    const F = figure(grid, { span: o.span, title: o.title, sub: o.sub, source: o.source, csv: o.csv });
    const C = columns(F.plot, { ...o, aria: o.title });
    return { F, C };
  }

  /* ── Lead ────────────────────────────────────────── */
  const repo = dec(D.money && D.money.repo);
  let move = null;
  if (repo) for (let i = repo.v.length - 1; i > 0; i--) if (repo.v[i] !== repo.v[i - 1]) { move = { t: repo.t[i], d: Math.round((repo.v[i] - repo.v[i - 1]) * 100), v: repo.v[i] }; break; }

  function lead() {
    const parts = [];
    const c = S.cpi;
    if (c) {
      // The RBI's band is 2% to 6%. Crossing either edge is the news of the month.
      const a = +last(c).toFixed(1), b = +prev(c).toFixed(1), to = `to ${num(a, 1)}%`;
      parts.push(a > 6 && b <= 6 ? `Inflation rises above the RBI’s 6% limit, ${to}` : a <= 6 && b > 6 ? `Inflation falls back inside the RBI’s band, ${to}`
        : a < 2 && b >= 2 ? `Inflation falls below the RBI’s 2% floor, ${to}` : a >= 2 && b < 2 ? `Inflation climbs back inside the RBI’s band, ${to}`
          : a > b ? `Inflation rises ${to}` : a < b ? `Inflation eases ${to}` : `Inflation holds at ${num(a, 1)}%`);
    }
    // The RBI's decision for two weeks after a meeting; otherwise the week's news from the markets.
    const dc = (D.bonds && D.bonds.decisions) || [], d1 = dc[dc.length - 1], d0 = dc[dc.length - 2];
    const wk = ((D.flows && D.flows.weekly) || []).filter(r => r.complete), f = wk[wk.length - 1];
    const usual = wk.length > 8 ? Math.sqrt(wk.slice(0, -1).reduce((s, r) => s + r.fpi * r.fpi, 0) / (wk.length - 1)) : Infinity;
    const nifty = D.rotation && (D.rotation.rows || []).find(r => r.name === 'NIFTY 50');
    if (d1 && d0 && repo && lastT(repo) - P(d1.t) < 14 * DAY) parts.push(d1.v === d0.v ? `the RBI holds its repo rate at ${num(d1.v, 2)}%` : `the RBI ${d1.v > d0.v ? 'raises' : 'cuts'} its repo rate to ${num(d1.v, 2)}%`);
    else if (f && Math.abs(f.fpi) >= usual) parts.push(`foreign investors ${f.fpi > 0 ? 'buy' : 'sell'} a net ₹${num(Math.abs(f.fpi), 0)} crore of equities in a week`);
    else if (nifty && nifty.w != null) parts.push(`the Nifty 50 ${nifty.w >= 0 ? 'rises' : 'falls'} ${num(Math.abs(nifty.w), 1)}% in a week`);
    else if (repo) parts.push(`the repo rate stays at ${num(last(repo), 2)}%`);
    if (parts.length && !CONTENT.headline) {
      const head = cap(parts.join('; '));
      document.getElementById('headline').textContent = head;
      document.title = `${head} | Monetaria India`;
    }
    const sf = [];
    if (c) sf.push(`Consumer prices rose ${p1(last(c))} in the year to ${mon(lastT(c))}, against ${p1(prev(c))} in ${mon(c.t[c.t.length - 2])}` +
      (S.cpi_food && lastT(S.cpi_food) === lastT(c) ? `; food prices rose ${p1(last(S.cpi_food))}.` : '.'));
    const g = dec(D.iip && D.iip.growth);
    const pmi = S.pmi_comp;
    if (g && pmi) sf.push(`Industrial output grew ${p1(last(g))} from a year earlier in ${mon(lastT(g))}, and the composite PMI was ${num(last(pmi), 1)} in ${mon(lastT(pmi))}.`);
    const res = dec(D.external && D.external.reserves);
    if (res) sf.push(`Foreign-exchange reserves stood at ${usd(last(res))} on ${longDate(lastT(res))}.`);
    if (!CONTENT.standfirst) document.querySelector('.standfirst').textContent = sf.join(' ');
  }

  /* ── Key figures ─────────────────────────────────── */
  function keyFigures() {
    const box = document.getElementById('kfigs');
    const yearOf = (r, n) => { const i0 = Math.max(0, r.v.length - n); return { t: r.t.slice(i0), v: r.v.slice(i0) }; };
    const monthly = (label, r, fmt, diffFmt, n = 24) => {
      if (!r || r.v.length < 2) return;
      const d = last(r) - prev(r);
      PG.tile(box, { label: `${label}, ${mon3(lastT(r))}`, ...yearOf(r, n), fmt, when: fmtMonth,
        change: PG.changeLine(d >= 0 ? 'up' : 'dn', diffFmt(d), 'from ' + mon3(r.t[r.t.length - 2])) });
    };
    monthly('CPI inflation', S.cpi, p1, v => pp(v));
    monthly('Industrial output', dec(D.iip && D.iip.growth), p1, v => pp(v));
    monthly('Composite PMI', S.pmi_comp, v => num(v, 1), v => signed(v, 1));
    if (repo) {
      const i0 = Math.max(0, atOrBefore(repo.t, anchor(lastT(repo), '2Y')));
      PG.tile(box, { label: 'Repo rate', t: repo.t.slice(i0), v: repo.v.slice(i0), fmt: p2,
        change: move ? PG.changeLine(move.d >= 0 ? 'up' : 'dn', bp(move.d), 'on ' + fmtDay(move.t)) : '<em>unchanged</em>' });
    }
    const call = dec(D.money && D.money.call);
    if (call && repo) {
      const i0 = Math.max(0, atOrBefore(call.t, anchor(lastT(call), '1Y')));
      const gap = Math.round((last(call) - repo.v[atOrBefore(repo.t, lastT(call))]) * 100);
      PG.tile(box, { label: 'Call rate', t: call.t.slice(i0), v: call.v.slice(i0), fmt: p2,
        change: `<em>${bp(gap)} against repo, ${fmtDay(lastT(call))}</em>` });
    }
    const res = dec(D.external && D.external.reserves);
    if (res) {
      const c = change(res, '1W');
      const i0 = Math.max(0, atOrBefore(res.t, anchor(lastT(res), '1Y')));
      PG.tile(box, { label: 'Forex reserves', t: res.t.slice(i0), v: res.v.slice(i0), fmt: usd,
        change: c ? PG.changeLine(c.diff >= 0 ? 'up' : 'dn', (c.diff >= 0 ? '+' : '−') + '$' + num(Math.abs(c.diff), 1) + 'bn', 'week to ' + fmtDay(lastT(res))) : '' });
    }
    const nifty = dec(D.vol && D.vol.nifty);
    if (nifty) {
      const c = change(nifty, '1W'), d = change(nifty, '1D');
      const i0 = Math.max(0, atOrBefore(nifty.t, anchor(lastT(nifty), '1Y')));
      PG.tile(box, { label: 'Nifty 50', t: nifty.t.slice(i0), v: nifty.v.slice(i0), fmt: v => num(v, 0),
        change: [...(d ? [PG.changeLine(d.pct >= 0 ? 'up' : 'dn', pct(d.pct), '1D')] : []), c ? PG.changeLine(c.pct >= 0 ? 'up' : 'dn', pct(c.pct), '1W') : ''] });
    }
  }

  /* ── The RBI's monthly briefing: quoted, never summarised ─ */
  function briefing() {
    const B = D.rbi_briefing;
    if (!B) return;
    const month = m => MONTHS[+m.slice(5, 7) - 1];
    const grid = section('rbi-briefing', 'RBI monthly briefing',
      `RBI staff’s <b>State of the Economy</b> for ${monthName(ym(B.month))}, published on ${longDate(P(B.published))}. Every sentence is quoted from the article; its views are its authors’, not the RBI’s.`,
      `${month(B.month)} Bulletin`);
    const block = (span, title) => {
      const el = h('div', { class: `fx brief ${span}` }, grid);
      h('h3', { class: 'ftitle' }, h('div', { class: 'fhead' }, el), title);
      return el;
    };
    const two = B.changes && B.changes.length;
    const a = block(two ? 'c5' : 'c12', 'The month in brief');
    h('blockquote', { class: 'brief-q', cite: B.url }, a, B.summary);
    if (B.conclusion && B.conclusion.length) {
      const more = h('details', { class: 'brief-more' }, a);
      h('summary', {}, more, 'Read its conclusion');
      for (const t of B.conclusion) h('p', {}, more, t);
    }
    if (/^https:\/\/([\w-]+\.)*rbi\.org\.in\//i.test(B.url)) {
      h('a', { class: 'docl', href: B.url, target: '_blank', rel: 'noopener' }, a).innerHTML = 'Read the full article on rbi.org.in <span aria-hidden="true">↗</span>';
    }
    if (!two) return;
    // One topic open at a time, this month beside last; the others keep this month's opening lines in view.
    const now = month(B.month), was = month(B.compared_with);
    const figures = t => esc(t).replace(/(?:US\$ ?|₹ ?)?\d[\d,]*(?:\.\d+)? (?:per cent|basis points|bps|(?:lakh )?crore|million|billion|trillion)/g, '<b>$&</b>');
    const b = block('c7', `Topic by topic, compared with ${was}`);
    const box = h('div', { class: 'bt' }, b);
    box.innerHTML = B.changes.map((c, i) => `<div class="bt-item">
      <h4><button type="button" id="bt-${i}" aria-controls="bt-${i}-text"><span class="bt-t">${esc(c.topic)}</span><span class="bt-p" aria-hidden="true">${esc(c.now)}</span><svg class="bt-x" viewBox="0 0 12 12" aria-hidden="true"><path d="M2.2 4.2 6 8l3.8-3.8"/></svg></button></h4>
      <div class="bt-body" id="bt-${i}-text" role="region" aria-labelledby="bt-${i}"><div class="bt-in">
        <div class="now"><span class="bt-m">${now}</span><p>${figures(c.now)}</p></div>
        <div class="was"><span class="bt-m">${was}</span><p>${figures(c.before)}</p></div>
      </div></div></div>`).join('');
    const items = [...box.children];
    const open = k => items.forEach((el, i) => {
      el.classList.toggle('on', i === k);
      el.querySelector('button').setAttribute('aria-expanded', String(i === k));
    });
    items.forEach((el, i) => el.querySelector('button').addEventListener('click', ev => {
      // In one column a taller topic may close above this one: hold the chosen row where it was on screen.
      const btn = ev.currentTarget, y = btn.getBoundingClientRect().top;
      const hold = () => { const d = btn.getBoundingClientRect().top - y; if (Math.abs(d) > 1) window.scrollBy({ top: d, behavior: 'instant' }); };
      open(el.classList.contains('on') ? -1 : i);
      if (matchMedia('(max-width: 900px)').matches) { hold(); requestAnimationFrame(hold); }
    }));
    open(0);
  }

  /* ── 01 Growth and activity ───────────────────────── */
  function growth() {
    const grid = section('growth', 'Growth and activity', '', '');
    const notes = [];
    if (S.pmi_mfg && S.pmi_svc) {
      const m = last(S.pmi_mfg), v = last(S.pmi_svc), t = lastT(S.pmi_mfg);
      const title = m > 50 && v > 50 ? `Factories and services both expanded in ${mon(t)}: PMIs of ${num(m, 1)} and ${num(v, 1)}`
        : m < 50 && v < 50 ? `Factories and services both shrank in ${mon(t)}` : `${m > 50 ? 'Factories' : 'Services'} grew in ${mon(t)} while ${m > 50 ? 'services' : 'factories'} shrank`;
      lineFig(grid, {
        span: 'c7', title, file: 'india-pmi', fmt: v => num(v, 1),
        sub: 'S&P Global purchasing managers’ indices, monthly. Above 50, more firms reported growth than decline.',
        source: 'S&P Global', ranges: [['1Y', '1Y'], ['MAX', 'Max']],
        panels: [{ fmt: v => num(v, 1), thresholds: [{ v: 50, label: '50 = no change' }], series: [
          { id: 'm', name: 'Manufacturing', short: 'Mfg', t: S.pmi_mfg.t, v: S.pmi_mfg.v, color: '--s1' },
          { id: 's', name: 'Services', short: 'Svc', t: S.pmi_svc.t, v: S.pmi_svc.v, color: '--s2' },
        ] }],
      });
      notes.push(`the PMIs were ${num(m, 1)} (manufacturing) and ${num(v, 1)} (services) in ${mon(t)}`);
    }
    const g = dec(D.iip && D.iip.growth);
    if (g) {
      const x = last(g), t = lastT(g), up = x > prev(g), hi = since(g, true);
      const title = `Industrial output grew ${p1(x)} from a year earlier in ${mon(t)}` + (up ? (hi ? `, the fastest since ${fmtMonth(hi)}` : ', the fastest in this series') : `, after ${p1(prev(g))} in ${mon(g.t[g.t.length - 2])}`);
      colFig(grid, {
        span: 'c5', title, sub: `General index of industrial production, % change from a year earlier, base ${esc(D.iip.base)}.`,
        source: 'MoSPI, index of industrial production', cats: monthCats(g.t), series: [{ name: 'Growth', v: g.v }], sign: true, fmt: p1, yfmt: v => v + '%',
        csv: () => csv('india-iip', ['month', 'yoy_pct'], g.t.map((t, i) => [iso(t).slice(0, 7), g.v[i]])),
      });
      notes.push(`industrial output grew ${p1(x)} in ${mon(t)}`);
    }
    if (D.iip_industries) iipTable(grid, D.iip_industries);
    if (D.gva) {
      const rows = D.gva.rows, r = rows[rows.length - 1];
      const parts = [['services', r.tertiary], ['industry', r.secondary], ['agriculture', r.primary]].sort((a, b) => b[1] - a[1]);
      colFig(grid, {
        span: 'c7', title: `Real GVA grew ${p1(r.total)} in the ${['first', 'second', 'third', 'fourth'][r.fq - 1]} quarter of ${r.fy}; ${parts[0][0]} added ${num(parts[0][1], 1)} points`,
        sub: `Contribution of each sector to growth in real gross value added, percentage points, from a year earlier. Dots show total growth. Constant prices, base ${esc(D.gva.base)}. Primary is agriculture and mining; secondary, manufacturing, utilities and construction; tertiary, services.`,
        source: `MoSPI, national accounts · released ${fmtDate(P(D.gva.release))}`,
        cats: rows.map(x => ({ label: `Q${x.fq} ${x.fy.slice(2, 4)}-${x.fy.slice(-2)}`, tip: `Q${x.fq} ${x.fy} (quarter to ${fmtDate(P(x.q))})` })),
        series: [{ name: 'Primary', color: '--s5', v: rows.map(x => x.primary) }, { name: 'Secondary', color: '--s2', v: rows.map(x => x.secondary) }, { name: 'Tertiary', color: '--s1', v: rows.map(x => x.tertiary) }],
        overlay: [{ name: 'Total', color: '--ink', v: rows.map(x => x.total) }], fmt: v => num(v, 1), yfmt: v => v + '%',
        tick: (i, c, every) => (i % every === (c.length - 1) % every ? c[i].label : null),
        csv: () => csv('india-gva-contributions', ['quarter', 'fiscal_year', 'primary_pp', 'secondary_pp', 'tertiary_pp', 'total_pct'], rows.map(x => [x.q, x.fy, x.primary, x.secondary, x.tertiary, x.total])),
      });
      grid.summary(`GVA +${num(r.total, 1)}% in Q${r.fq} ${r.fy}`);
    }
    const inv = dec(D.investment);
    if (inv) {
      const x = last(inv), pk = Math.max(...inv.v), pkT = inv.t[inv.v.indexOf(pk)];
      lineFig(grid, {
        span: 'c5', title: x >= pk ? `Investment is at a record ${p1(x)} of GDP` : `Investment is ${p1(x)} of GDP, below its ${new Date(pkT).getUTCFullYear()} peak of ${p1(pk)}`,
        sub: 'Gross fixed capital formation as a share of GDP, yearly.', source: 'Global Macro Database', file: 'india-investment-rate',
        fmt: p1, tipDate: t => String(new Date(t).getUTCFullYear()), endLabel: (r, q) => p1(q),
        panels: [{ fmt: p1, yfmt: v => v + '%', series: [{ id: 'i', name: 'Investment', t: inv.t, v: inv.v, color: '--s1' }] }],
      });
    }
    grid.note(notes.length ? cap(list(notes)) + '.' : '');
    if (!grid.summaryText && g) grid.summary(`Industrial output +${num(last(g), 1)}% in ${mon3(lastT(g))}`);
  }

  function iipTable(grid, X) {
    const F = figure(grid, {
      span: 'c12', title: `${X.breadth.expanding === X.breadth.total ? `All ${X.breadth.total}` : `${cap(word(X.breadth.expanding))} of ${X.breadth.total}`} manufacturing industries grew from a year earlier in ${monthName(ym(X.latest))}`,
      sub: `Output by industry, % change from a year earlier. Rows are sorted by the latest month; read across a row to tell steady growth from a one-month jump. Base ${esc(X.base)}; the latest month is a ${esc(String(X.status).toLowerCase())}. Click a month to sort by it.`,
      source: 'MoSPI, index of industrial production by industry',
      csv: () => csv('india-iip-industries', ['industry', 'nic', ...X.months], X.rows.map(r => [r.name, r.nic, ...r.v])),
    });
    const wrap = h('div', { class: 'mxwrap' }, F.plot);
    const tbl = h('table', { class: 'mx heat' }, wrap);
    const hr = h('tr', {}, h('thead', {}, tbl));
    h('th', { scope: 'col' }, hr, 'Industry');
    let sortI = X.months.length - 1;
    const ths = X.months.map((m, i) => {
      const th = h('th', { scope: 'col' }, hr);
      const b = h('button', { type: 'button' }, th, `${MON[+m.slice(5, 7) - 1]} ${m.slice(2, 4)}`);
      b.addEventListener('click', () => { sortI = i; draw(); });
      return th;
    });
    const tb = h('tbody', {}, tbl);
    function draw() {
      ths.forEach((th, i) => i === sortI ? th.setAttribute('aria-sort', 'descending') : th.removeAttribute('aria-sort'));
      const rows = X.rows.slice().sort((a, b) => (b.v[sortI] ?? -1e9) - (a.v[sortI] ?? -1e9));
      tb.innerHTML = rows.map(r => `<tr class="m"><td><span class="nm">${esc(r.name)}</span></td>` + r.v.map((v, i) => v == null ? '<td class="h">–</td>'
        : `<td class="h${i === sortI ? ' colsel' : ''}" style="--heat:color-mix(in srgb, var(${v >= 0 ? '--gain' : '--loss'}) ${(Math.min(1, Math.abs(v) / 20) * 42).toFixed(0)}%, transparent)" title="${esc(r.name)}, ${MON[+X.months[i].slice(5, 7) - 1]} ${X.months[i].slice(0, 4)}: ${signed(v, 1)}%"><span>${signed(v, 1)}</span></td>`).join('') + '</tr>').join('');
    }
    draw();
  }

  /* ── 02 Inflation ─────────────────────────────────── */
  function inflation() {
    const grid = section('inflation', 'Inflation', '', '');
    const c = S.cpi;
    if (c) {
      const a = last(c), t = lastT(c);
      const where = a > 6 ? 'above the RBI’s 6% upper limit' : a > 4 ? 'above the 4% target' : a >= 2 ? 'below the 4% target' : 'below the 2% lower limit';
      // The headline's highest and lowest readings, marked unless one is the latest month.
      const hiI = c.v.indexOf(Math.max(...c.v)), loI = c.v.indexOf(Math.min(...c.v)), n = c.v.length - 1;
      const at = i => `${p1(c.v[i])}, ${mon3(c.t[i])} ${String(new Date(c.t[i]).getUTCFullYear()).slice(2)}`;
      const dots = [hiI !== n && { t: c.t[hiI], v: c.v[hiI], color: '--s1', label: `High ${at(hiI)}` },
        loI !== n && { t: c.t[loI], v: c.v[loI], color: '--s1', label: `Low ${at(loI)}`, below: true }].filter(Boolean);
      lineFig(grid, {
        span: 'c7', title: `Inflation was ${p1(a)} in ${mon(t)}, ${where}`, file: 'india-cpi', fmt: p2, tipDate: fmtMonth,
        sub: 'Consumer prices, % change from a year earlier. Headline and food use base 2012 to December 2025 and base 2024 from January 2026; food is the Food and beverages group, and core leaves out food and fuel. The green band is the RBI’s tolerance range of 2% to 6% around its 4% target; red marks the months headline inflation broke above it.',
        source: 'MoSPI, consumer price index', ranges: [['1Y', '1Y'], ['2Y', '2Y'], ['MAX', 'Max']],
        height: W => Math.round(Math.max(330, Math.min(450, W * 0.64))),
        panels: [{ fmt: p2, yfmt: v => v + '%', dots, label: 'Shaded: RBI band, 2–6%; dashed: 4% target',
          zones: [{ lo: 2, hi: 6, color: '--x3', opacity: 0.1 }],
          thresholds: [{ v: 4, label: '' }], series: [
          S.cpi_food && { id: 'f', name: 'Food', t: S.cpi_food.t, v: S.cpi_food.v, color: '--s2', width: 1.8, thin: true },
          S.cpi_core && { id: 'c', name: 'Core', t: S.cpi_core.t, v: S.cpi_core.v, color: '--s3', width: 1.8, thin: true },
          { id: 'h', name: 'Headline', t: c.t, v: c.v, color: '--s1', width: 2.6, fill: ['--loss', null], fillBase: 6, fillOpacity: 0.28 },
        ].filter(Boolean) }],
      });
      grid.note(`<b>Consumer prices rose ${p1(a)} in the year to ${mon(t)}</b>, ${a > prev(c) ? 'up' : 'down'} from ${p1(prev(c))} a month earlier.`);
      grid.summary(`CPI ${num(a, 1)}% in ${mon3(t)}`);
    }
    const K = D.cpi_contrib;
    if (K) {
      const r = K.rows[K.rows.length - 1];
      const top = K.buckets.map((b, i) => [b, r.b[i]]).sort((a, b) => b[1] - a[1])[0];
      colFig(grid, {
        span: 'c5', title: `${top[0]} accounted for ${num(top[1], 1)} of the ${num(r.headline, 1)} points of inflation in ${mon(ym(r.m))}`,
        sub: 'Contribution of each group to headline inflation, percentage points, from base-2024 indices and weights. Dots show published headline inflation.',
        source: 'MoSPI, CPI base 2024', cats: K.rows.map(x => ({ label: MON[+x.m.slice(5) - 1], tip: monthName(ym(x.m)) })),
        series: K.buckets.map((b, i) => ({ name: b, color: ['--s2', '--s1', '--s3', '--s4', '--s5', '--s6'][i], v: K.rows.map(x => x.b[i]) })),
        overlay: [{ name: 'Headline', color: '--ink', v: K.rows.map(x => x.headline) }], fmt: v => num(v, 2), yfmt: v => v + '',
        csv: () => csv('india-cpi-contributions', ['month', ...K.buckets, 'headline'], K.rows.map(x => [x.m, ...x.b, x.headline])),
      });
    }
    const E = D.expectations;
    if (E) {
      const cur = decode(E.current), m3 = decode(E.three_month), y1 = decode(E.one_year);
      const i0 = atOrBefore(y1.t, anchor(lastT(y1), '1Y') + 20 * DAY);
      lineFig(grid, {
        span: 'c7', title: `Households expect inflation of ${p1(last(y1))} a year ahead, against ${p1(y1.v[i0])} a year earlier`,
        sub: 'Median inflation households perceive now, and expect three months and one year ahead, from the RBI’s Inflation Expectations Survey of Households.',
        source: `RBI, Inflation Expectations Survey of Households · round ${esc(E.round)}`, file: 'india-inflation-expectations', fmt: p1, tipDate: fmtMonth,
        ranges: [['3Y', '3Y'], ['5Y', '5Y'], ['10Y', '10Y'], ['MAX', 'Max']], range: '5Y',
        panels: [{ fmt: p1, yfmt: v => v + '%', series: [
          { id: 'c', name: 'Now', t: cur.t, v: cur.v, color: '--s3' },
          { id: 'm', name: '3 months ahead', short: '3M', t: m3.t, v: m3.v, color: '--s2' },
          { id: 'y', name: '1 year ahead', short: '1Y', t: y1.t, v: y1.v, color: '--s1', width: 2.3 },
        ] }],
      });
    }
    const PC = D.price_categories;
    if (PC) {
      const top = PC.rows.slice().sort((a, b) => b.y1 - a.y1)[0];
      colFig(grid, {
        span: 'c5', mode: 'group', title: `${top.name}: ${num(top.y1, 0)}% of households expect prices to rise within a year`,
        sub: 'Share of households expecting prices of each category to increase, three months and one year ahead.',
        source: `RBI, Inflation Expectations Survey of Households · ${monthName(P(PC.date))}`,
        cats: PC.rows.map(r => ({ label: r.name.replace('Household durables', 'Durables'), tip: r.name })),
        series: [{ name: '3 months ahead', color: '--s2', v: PC.rows.map(r => r.m3) }, { name: '1 year ahead', color: '--s1', v: PC.rows.map(r => r.y1) }],
        fmt: v => num(v, 1) + '%', yfmt: v => v + '%', tick: (i, c) => c[i].label,
        csv: () => csv('india-price-expectations-by-category', ['category', 'three_month_pct', 'one_year_pct'], PC.rows.map(r => [r.name, r.m3, r.y1])),
      });
    }
    const I = D.cpi_items;
    if (I) {
      const item = r => ({ id: r.item, name: r.item, note: r.div === 'Food and beverages' ? null : r.div, value: r.v, label: pct(r.v, 1),
        tip: `<b>${esc(r.item)}</b>` + kv('Group', esc(r.class || r.div || '')) + kv(`Change to ${MON[+I.month.slice(5) - 1]} ${I.month.slice(0, 4)}`, pct(r.v, 1)) });
      const up = I.up[0], dn = I.down[0];
      for (const [list_, title, file] of [[I.up, `${up.item} prices rose ${num(up.v, 0)}% in a year, the most of any item`, 'india-cpi-items-rises'],
        [I.down, `${dn.item} prices fell ${num(Math.abs(dn.v), 0)}%, the steepest fall`, 'india-cpi-items-falls']]) {
        const F = figure(grid, {
          span: 'c6', title, sub: `Items in the CPI basket with the largest price changes from a year earlier, ${monthName(ym(I.month))}. Base ${esc(I.base)}.`,
          source: 'MoSPI, CPI item indices', csv: () => csv(file, ['item', 'group', 'yoy_pct'], list_.map(r => [r.item, r.class, r.v])),
        });
        bars(F.plot, { keepOrder: true }).update(list_.map(item));
      }
    }
  }

  /* ── 03 Money and liquidity ───────────────────────── */
  function money() {
    const grid = section('money', 'Money and liquidity', '', '');
    const M = D.money;
    if (M) {
      const call = decode(M.call), treps = decode(M.treps), mrepo = decode(M.mrepo), rp = decode(M.repo);
      const vs = r => Math.round((last(r) - rp.v[atOrBefore(rp.t, lastT(r))]) * 100);
      const side = g => `${Math.abs(g)} bp ${g < 0 ? 'below' : g > 0 ? 'above' : 'at'}`.replace('0 bp at', 'level with');
      const t = lastT(call), gap = vs(call);
      const rng = [['3M', '3M'], ['6M', '6M'], ['1Y', '1Y'], ['MAX', 'Max']];
      const repoLine = { id: 'repo', name: 'Repo rate', short: 'Repo', t: rp.t, v: rp.v, color: '--ink', width: 1.5, dash: '6 3' };
      lineFig(grid, {
        span: 'c6', title: `The overnight call rate was ${side(gap)} the repo rate on ${longDate(t)}`,
        sub: 'The weighted average call rate, daily: what banks pay to borrow from each other overnight without collateral. The RBI steers it to the repo rate; it runs below repo when banks have cash to spare and above it when cash is short.',
        source: 'RBI, money market operations', file: 'india-call-rate', fmt: p2, ranges: rng, range: '6M',
        panels: [{ fmt: p2, yfmt: v => num(v, 2) + '%', series: [repoLine,
          { id: 'call', name: 'Call rate', short: 'Call', t: call.t, v: call.v, color: '--s1', width: 2.4 }] }],
      });
      const gt = vs(treps), gm = vs(mrepo);
      lineFig(grid, {
        span: 'c6', title: `Secured overnight money cost ${Math.abs(gt) === Math.abs(gm) && Math.sign(gt) === Math.sign(gm) ? side(gt) + ' repo' : `${side(gt)} repo through TREPS and ${side(gm)} in market repo`} on ${longDate(lastT(treps))}`,
        sub: 'Overnight rates on borrowing against government securities, daily: TREPS (tri-party repo on the Clearing Corporation of India) and market repo between banks and other lenders. Most overnight money now trades here, so these show where funding really costs, against the repo rate.',
        source: 'RBI, money market operations', file: 'india-secured-overnight', fmt: p2, ranges: rng, range: '6M',
        panels: [{ fmt: p2, yfmt: v => num(v, 2) + '%', series: [repoLine,
          { id: 'treps', name: 'TREPS', t: treps.t, v: treps.v, color: '--s2', width: 2.2 },
          { id: 'mrepo', name: 'Market repo', short: 'Mkt repo', t: mrepo.t, v: mrepo.v, color: '--s3', width: 2.2 }] }],
      });
      const pair = D.liq_ops ? h('div', { class: 'matched' }, grid) : grid;
      const twin = liquidityTwin(M);
      liquidity(pair, M, twin);
      liquidityOps(pair, twin);
      grid.summary(`Call rate ${bp(gap)} against repo`);
    }
    if (S.credit && S.deposits) {
      const c = last(S.credit), d = last(S.deposits), t = lastT(S.credit), asof = D.monthly.credit_asof && P(D.monthly.credit_asof);
      lineFig(grid, {
        span: 'c6', title: `Bank credit grew ${p1(c)} in the year to ${asof ? longDate(asof).replace(/ \d{4}$/, '') : mon(t)}, ${c > d ? 'outpacing' : 'lagging'} deposits at ${p1(d)}`,
        sub: 'Year-on-year growth of scheduled commercial banks’ credit and aggregate deposits, at the last reporting date of each month. Each date is compared with the nearest one a year earlier, as the RBI does. When credit grows faster than deposits for long, banks have to raise money elsewhere, for instance by selling certificates of deposit.',
        source: `RBI, Database on Indian Economy and Weekly Statistical Supplement${asof ? ` · to ${fmtDate(asof)}` : ''}`,
        file: 'india-credit-deposits', fmt: p1, tipDate: fmtMonth, ranges: ALL, range: '5Y',
        panels: [{ fmt: p1, yfmt: v => v + '%', series: [
          { id: 'c', name: 'Credit', t: S.credit.t, v: S.credit.v, color: '--s1', width: 2.2 },
          { id: 'd', name: 'Deposits', t: S.deposits.t, v: S.deposits.v, color: '--s2' },
        ] }],
      });
    }
    shortFunding(grid);
    bondFigures(grid);
    const TB = D.tbills;
    if (TB && TB['91'] && repo) {
      const b91 = decode(TB['91']), b182 = TB['182'] && decode(TB['182']), b364 = TB['364'] && decode(TB['364']);
      const gap = Math.round((last(b91) - repo.v[atOrBefore(repo.t, lastT(b91))]) * 100);
      lineFig(grid, {
        span: 'c5', title: `The 91-day bill yielded ${p2(last(b91))} on ${fmtDay(lastT(b91))}, ${Math.abs(gap)} bp ${gap >= 0 ? 'above' : 'below'} repo`,
        sub: 'Yields at the RBI’s weekly Treasury bill auctions, by tenor, with the repo rate.', source: 'RBI, Treasury bill auction results',
        file: 'india-tbill-yields', fmt: p2, ranges: [['1Y', '1Y'], ['MAX', 'Max']], range: '1Y',
        panels: [{ fmt: p2, yfmt: v => num(v, 1) + '%', series: [
          { id: 'r', name: 'Repo', t: repo.t, v: repo.v, color: '--ink', width: 1.4, dash: '6 3' },
          { id: '91', name: '91-day', short: '91d', t: b91.t, v: b91.v, color: '--s1' },
          b182 && { id: '182', name: '182-day', short: '182d', t: b182.t, v: b182.v, color: '--s2' },
          b364 && { id: '364', name: '364-day', short: '364d', t: b364.t, v: b364.v, color: '--s3' },
        ].filter(Boolean) }],
      });
    }
  }

  /* ── Bonds: the 10-year against the repo rate and the 91-day bill ── */
  function bondFigures(grid) {
    const B = D.bonds;
    if (!B) return;
    const g10 = decode(B.g10), b91 = decode(B.b91), rp = decode(B.repo);
    const repoOn = t => rp.v[atOrBefore(rp.t, t)];
    const mean = a => a.reduce((x, y) => x + y, 0) / a.length;
    const y0 = new Date(g10.t[0]).getUTCFullYear();
    const spr = { t: g10.t, v: g10.v.map((v, i) => Math.round((v - repoOn(g10.t[i])) * 100)) };
    const t = lastT(g10), x = last(g10), s = last(spr), avg = mean(spr.v);
    const rThen = repoOn(t), rNow = last(rp);
    const after = rNow !== rThen ? `; the RBI has since ${rNow > rThen ? 'raised' : 'cut'} the repo to ${p2(rNow)}` : '';
    const rng = [['3Y', '3Y'], ['5Y', '5Y'], ['MAX', `Since ${y0}`]];
    const bpF = v => signed(v, 0) + ' bp';
    lineFig(grid, {
      span: 'c7', title: `The 10-year yield was ${p2(x)} on ${longDate(t)}, ${s} bp above the repo rate and ${s >= avg ? 'wider' : 'narrower'} than its ${num(avg, 0)} bp average since ${y0}${after}`,
      sub: `The 10-year government bond yield (FBIL’s benchmark) and the 91-day Treasury bill’s yield at the RBI’s weekly auction, with the repo rate, which steps on the day of each MPC decision. The lower panel is the 10-year less the repo rate: the extra yield the bond market asks to lend to the government for ten years rather than overnight. It widens when investors expect rates to rise or worry about government borrowing, and narrows when they expect cuts. The dashed line is its average since ${y0}.`,
      source: `RBI DBIE and Weekly Statistical Supplement (FBIL 10-year, 91-day bill auctions); RBI MPC decisions · weekly, to ${fmtDate(t)}`,
      file: 'india-10y-repo-91d', fmt: p2, ranges: rng, range: 'MAX', tipDate: fmtDate,
      panels: [
        { h: 1.5, label: 'Yields and the repo rate', fmt: p2, yfmt: v => num(v, 1) + '%', series: [
          { id: 'r', name: 'Repo rate', short: 'Repo', t: rp.t, v: rp.v, color: '--ink', width: 1.4, dash: '6 3' },
          { id: 'b', name: '91-day bill', short: '91d', t: b91.t, v: b91.v, color: '--s3' },
          { id: 'g', name: '10-year', short: '10Y', t: g10.t, v: g10.v, color: '--s1', width: 2.2 }] },
        { h: 1, label: `10-year less repo, bp; dashed, the average since ${y0}`, fmt: bpF, yfmt: String,
          thresholds: [{ v: avg, label: '' }],
          series: [{ id: 's', name: 'Spread', t: spr.t, v: spr.v, color: '--s4' }] },
      ],
      endLabel: (r, q, f, small, p) => `${small ? r.short || r.name : r.name} ${p.fmt(q)}`,
    });
  }

  /* ── Reserves in months of imports ─────────────────── */
  function importCover(grid, res) {
    const m = S.imports;
    if (!m) return false;
    const out = { t: [], v: [] };
    for (let i = 11; i < m.t.length; i++) {
      const a = new Date(m.t[i - 11]), b = new Date(m.t[i]);
      if ((b.getUTCFullYear() - a.getUTCFullYear()) * 12 + b.getUTCMonth() - a.getUTCMonth() !== 11) continue;
      const end = Date.UTC(b.getUTCFullYear(), b.getUTCMonth() + 1, 0);
      const j = atOrBefore(res.t, end);
      if (j < 0 || end - res.t[j] > 10 * DAY) continue;
      out.t.push(end); out.v.push(res.v[j] / (m.v.slice(i - 11, i + 1).reduce((x, y) => x + y, 0) / 12));
    }
    if (out.t.length < 13) return false;
    const c = last(out), t = lastT(out), c12 = out.v[atOrBefore(out.t, t - 360 * DAY)], low = since(out, false);
    const tail = c < c12 && low && low < t - 365 * DAY ? `, the least since ${fmtMonth(low)}` : '';
    lineFig(grid, {
      span: 'c5', title: `Reserves covered ${num(c, 1)} months of imports in ${mon(t)}, against ${num(c12, 1)} a year earlier${tail}`,
      sub: 'Foreign-exchange reserves at the end of each month, divided by average monthly goods imports over the past twelve months. The traditional rule of thumb asks for three months. Cover falls when reserves are spent defending the rupee or when imports grow faster than reserves.',
      source: 'RBI, Weekly Statistical Supplement; RBI and Ministry of Commerce trade data', file: 'india-import-cover', fmt: v => num(v, 1) + ' months',
      tipDate: fmtMonth, ranges: [['3Y', '3Y'], ['5Y', '5Y'], ['MAX', 'Max']], range: 'MAX',
      panels: [{ fmt: v => num(v, 1) + ' months', yfmt: v => num(v, 0), series: [{ id: 'c', name: 'Import cover', short: 'Cover', t: out.t, v: out.v, color: '--s3' }] }],
      endLabel: (r, q) => num(q, 1) + ' months',
    });
    return true;
  }

  /* ── The rupee against its emerging-market peers ───── */
  function rupeePeers(grid) {
    const RE = D.rupee_em;
    if (!RE) return false;
    const ru = decode(RE.rupee), bk = decode(RE.basket);
    if (ru.t.length !== bk.t.length || ru.t.some((t, i) => t !== bk.t[i])) return false;
    const rel = { t: ru.t, v: ru.v.map((v, i) => v / bk.v[i]) };
    const tEnd = lastT(ru), i0 = Math.max(0, atOrBefore(ru.t, anchor(tEnd, '3Y')));
    const chg = r => (last(r) / r.v[i0] - 1) * 100;
    const a = chg(ru), b = chg(bk), c = chg(rel);
    const lostGained = v => `${v < 0 ? 'lost' : 'gained'} ${num(Math.abs(v), 1)}%`;
    const tail = a < 0 && c < 0 && Math.abs(b) < Math.abs(a) / 3 ? ': the weakness is the rupee’s own'
      : a < 0 && b < 0 && c > -1 ? ': the dollar’s strength, not the rupee’s own weakness' : '';
    const names = list(RE.peers.map(p => p.name));
    const pc = (r, q) => `${r.short || r.name} ${signed(q - 100, 1)}%`;
    lineFig(grid, {
      span: 'c7', title: `Over three years the rupee has ${lostGained(a)} against the dollar, and its emerging-market peers ${lostGained(b)} on average${tail}`,
      sub: `The rupee and an equal-weighted basket of eight emerging-market currencies (${names}), each valued in US dollars and indexed to 100 at the start of the range. The lower panel divides one by the other: a falling line is the rupee losing ground to its peers, not just to the dollar. Equal weights keep the managed yuan from dominating, as it would under GDP weights. On ${longDate(tEnd)} a dollar cost ₹${num(RE.per_usd, 2)}.`,
      source: `Federal Reserve H.10 noon buying rates via FRED · daily, to ${fmtDate(tEnd)}`,
      file: 'india-rupee-em-peers', fmt: v => num(v, 1), ranges: [['1Y', '1Y'], ['3Y', '3Y'], ['5Y', '5Y'], ['10Y', '10Y'], ['MAX', 'Max']], range: '3Y', tipDate: fmtDate,
      panels: [
        { h: 1.4, label: 'Value in US dollars, start of range = 100', rebase: true, fmt: v => num(v, 1), yfmt: v => num(v, 0), series: [
          { id: 'b', name: 'EM peers', short: 'Peers', t: bk.t, v: bk.v, color: '--s1' },
          { id: 'r', name: 'Rupee', t: ru.t, v: ru.v, color: '--s2', width: 2.2 }] },
        { h: 1, label: 'Rupee against its peers, start of range = 100', rebase: true, base: 100, fmt: v => num(v, 1), yfmt: v => num(v, 0), series: [
          { id: 'x', name: 'Rupee against peers', short: 'vs peers', t: rel.t, v: rel.v, color: '--s4', fill: ['--gain', '--loss'] }] },
      ],
      endLabel: pc,
    });
    return true;
  }

  /* ── Nifty valuations: earnings against re-rating; the mid/small-cap premium ── */
  function niftyValuation(grid) {
    const NV = D.nifty_val;
    if (!NV) return null;
    const basis = fmtDate(P(NV.basis_change));
    const pn = decode(NV.pe.n), pm = decode(NV.pe.m), ps = decode(NV.pe.s);
    const N = new Map(pn.t.map((t, i) => [t, pn.v[i]]));
    const prem = r => { const t = r.t.filter(x => N.has(x)); return { t, v: t.map(x => (r.v[r.t.indexOf(x)] / N.get(x) - 1) * 100) }; };
    const mp = prem(pm), sp = prem(ps);
    if (mp.t.length < 12 || sp.t.length < 12) return null;
    const mean = a => a.reduce((x, y) => x + y, 0) / a.length;
    const one = (name, r) => { const v = last(r), a = mean(r.v); return { name, v, a, d: v - a }; };
    const items = [one('Smallcaps', sp), one('Midcaps', mp)].sort((a, b) => Math.abs(b.d) - Math.abs(a.d));
    const pd = v => `a ${num(Math.abs(v), 0)}% ${v >= 0 ? 'premium' : 'discount'}`;
    const [f, s2] = items;
    const tLast = lastT(pn);
    return lineFig(grid, {
      span: 'c5', title: `${f.name} trade at ${pd(f.v)} to the Nifty 50, against ${num(f.a, 0)}% on average since 2021; ${s2.name.toLowerCase()} at ${num(s2.v, 0)}%, ${s2.v >= s2.a ? 'above' : 'below'} their ${num(s2.a, 0)}% average`,
      sub: `Price to trailing four-quarter earnings as NSE publishes it, at each month-end and on ${fmtDate(tLast)}. The premium is each index’s P/E over the Nifty 50’s, less one. The chart starts on ${basis}, when NSE moved to consolidated earnings (standalone where a company publishes none). Before that, on standalone earnings, the mid- and small-cap P/Es were erratic, at times above 100.`,
      source: `NSE month-end index files · to ${fmtDate(tLast)}`,
      file: 'india-mid-small-premium', fmt: v => num(v, 1), tipDate: fmtDate,
      ranges: [['1Y', '1Y'], ['3Y', '3Y'], ['MAX', 'Since 2021']], range: 'MAX',
      panels: [
        { h: 1, label: 'P/E', fmt: v => num(v, 1), yfmt: v => num(v, 0), domain: vs => [Math.floor(Math.min(...vs) * 0.9 / 5) * 5, Math.ceil(Math.max(...vs) * 1.05 / 5) * 5], series: [
          { id: 's', name: 'Smallcap 250', short: 'Small', t: ps.t, v: ps.v, color: '--s3' },
          { id: 'm', name: 'Midcap 150', short: 'Mid', t: pm.t, v: pm.v, color: '--s2' },
          { id: 'n', name: 'Nifty 50', short: 'N50', t: pn.t, v: pn.v, color: '--s1', width: 2.2 }] },
        { h: 1.4, label: 'Premium to the Nifty 50', base: 0, fmt: v => signed(v, 0) + '%', yfmt: v => num(v, 0) + '%', domain: vs => [Math.min(0, Math.floor((Math.min(...vs) - 5) / 10) * 10), Math.ceil((Math.max(...vs) + 5) / 10) * 10], series: [
          { id: 'sp', name: 'Smallcap premium', short: 'Small', t: sp.t, v: sp.v, color: '--s3' },
          { id: 'mp', name: 'Midcap premium', short: 'Mid', t: mp.t, v: mp.v, color: '--s2' }] },
      ],
      height: W => Math.round(Math.max(400, Math.min(500, W * 1.05))),
      endLabel: (r, q, f0, small, p) => `${small ? r.short || r.name : r.name.replace(' premium', '')} ${p.fmt(q)}`,
    });
  }

  /* ── Drawdowns: four indices, one at a time ───────── */
  function drawdownFig(grid) {
    const X = D.drawdowns;
    if (!X) return null;
    const keys = ['n50', 'nn50', 'm150', 's250'].filter(k => X.series[k]);
    if (!keys.length) return null;
    const color = { n50: '--s1', nn50: '--s2', m150: '--s3', s250: '--s4' };
    const short = { n50: 'Nifty 50', nn50: 'Next 50', m150: 'Midcap', s250: 'Smallcap' };
    const R = {}; for (const k of keys) R[k] = decode(X.series[k].dd);
    const k0 = keys[0];
    const titleFor = k => {
      const r = R[k], d = last(r), name = X.series[k].name;
      const worst = Math.min(...r.v), wT = r.t[r.v.indexOf(worst)];
      const deep = worst < d - 1 ? `; its deepest fall since ${fmtMonth(r.t[0])} was ${num(Math.abs(worst), 1)}%, in ${fmtMonth(wT)}` : '';
      return (d > -0.5 ? `The ${name} closed at or near its 52-week high` : `The ${name} is ${num(Math.abs(d), 1)}% below its 52-week high`) + deep;
    };
    const fmt = v => num(v, 1) + '%';
    const out = lineFig(grid, {
      span: 'c7', title: titleFor(k0),
      sub: 'Each index’s fall from its highest close of the past 252 trading sessions, daily; zero is a new high. Pick an index with the buttons: smaller companies tend to fall further in a sell-off and take longer to recover. Drawn from NSE’s gross total-return indices, so dividends count; the first year of the stored history only seeds the 52-week high.',
      source: `NSE gross total-return indices · daily, to ${fmtDate(lastT(R[k0]))}`,
      file: 'india-index-drawdowns', fmt, tipDate: fmtDate,
      ranges: [['6M', '6M'], ['1Y', '1Y'], ['3Y', '3Y'], ['MAX', 'Max']], range: '1Y', hidden: keys.slice(1),
      height: W => Math.round(Math.max(320, Math.min(460, W * 0.66))),
      panels: [{ fmt, yfmt: v => v + '%', base: 0, series: keys.map(k => ({ id: k, name: short[k], t: R[k].t, v: R[k].v, color: color[k], width: 2.2, fill: [null, color[k]], fillOpacity: 0.16 })) }],
      endLabel: (r, q) => `${fmt(q)}`,
    });
    const seg = segmented(out.F.controls, keys.map(k => [k, short[k]]), k0, k => {
      for (const j of keys) out.L.toggle(j, j === k);
      out.F.title.textContent = titleFor(k);
    }, 'Index');
    out.F.controls.prepend(seg);
    return out;
  }

  /* ── NIFTY downside skew ──────────────────────────── */
  function skewFig(grid) {
    const K = D.skew;
    if (!K) return null;
    const sk = decode(K.skew);
    // The Nifty 50's drawdown on the skew dates, from the same total-return series as the drawdown chart.
    const N50 = D.drawdowns && D.drawdowns.series.n50 && decode(D.drawdowns.series.n50.dd);
    const dd = N50 && { t: sk.t, v: sk.t.map(tt => { const i = atOrBefore(N50.t, tt); return i >= 0 && tt - N50.t[i] < 7 * DAY ? N50.v[i] : null; }) };
    const ddOk = dd && dd.v.every(v => v != null);
    const srt = sk.v.slice().sort((a, b) => a - b);
    const q = f => { const i = (srt.length - 1) * f, lo = Math.floor(i); return srt[lo] + (srt[Math.ceil(i)] - srt[lo]) * (i - lo); };
    const med = q(0.5), q25 = q(0.25), q75 = q(0.75);
    const s = last(sk), from = fmtMonth(sk.t[0]);
    const ppF = v => signed(v, 1) + ' pp';
    const where = s > q75 ? 'above its usual range' : s < q25 ? 'below its usual range' : 'within its usual range';
    const title = Math.abs(s) < 0.25 ? `Nifty puts and calls cost about the same: the downside skew is ${ppF(s)}, against a median of ${ppF(med)} since ${from}`
      : s > 0 ? `Nifty puts cost ${num(s, 1)} volatility points more than calls, ${where}; the median since ${from} is ${ppF(med)}`
      : `Nifty calls cost more than puts: the downside skew is ${ppF(s)}, ${where}; the median since ${from} is ${ppF(med)}`;
    return lineFig(grid, {
      span: 'c6', title,
      sub: `How much more traders pay to insure against a fall than to bet on a rise: the 30-day implied volatility of Nifty put options 25 delta out of the money, less that of calls as far out, at each week’s last session. A higher reading means more fear of a fall; below zero, calls cost more. The shaded band is the middle half of readings since ${from} and the dashed line their median.${ddOk ? ' The lower panel is the Nifty 50’s fall from its 52-week high on the same dates, as in the drawdown chart.' : ''}`,
      source: `NSE F&O bhavcopies, volatility solved from daily closes; NSE Nifty 50 closes · weekly, to ${fmtDate(lastT(sk))}`,
      file: 'india-nifty-downside-skew', fmt: ppF, tipDate: fmtDate,
      ranges: [['1Y', '1Y'], ['2Y', '2Y'], ['MAX', '3Y']], range: 'MAX',
      panels: [
        { h: 1.6, label: 'Put less call implied volatility, points', fmt: ppF, yfmt: v => (v > 0 ? '+' : '') + v, base: 0,
          hband: { lo: q25, hi: q75 }, thresholds: [{ v: med, label: '' }],
          series: [{ id: 's', name: 'Skew', t: sk.t, v: sk.v, color: '--s5', width: 2.2 }] },
        ddOk && { h: 1, label: 'Nifty 50 below its 52-week high', fmt: v => num(v, 1) + '%', yfmt: v => v + '%', base: 0,
          series: [{ id: 'd', name: 'Drawdown', t: dd.t, v: dd.v, color: '--s1', fill: [null, '--s1'], fillOpacity: 0.14 }] },
      ].filter(Boolean),
      height: W => Math.round(Math.max(340, Math.min(440, W * 0.78))),
      endLabel: (r, q, f0, small, p) => p.fmt(q),
    });
  }

  // Net liquidity and the RBI's daily operations are drawn as a matched pair: the same days, height and scale,
  // with cash taken in above zero. (The RBI publishes the net figure with the opposite sign.)
  const turned = r => { const d = decode(r); return { ...d, v: d.v.map(v => -v) }; };
  // Labels that would run into a neighbour are dropped: a month with only a few days showing, and every
  // other month where the plot is narrow (`every` is the kit's spacing between labels, in days).
  const pairTick = (i, c, every) => !i || c.length - i < c.length * 0.045 || (every > 45 && new Date(c[i].t).getUTCMonth() % 2) ? null : monthTick(i, c);
  const pairHeight = W => Math.round(Math.max(310, Math.min(420, W * 0.7)));
  const PAIR_LABEL = 'Taken in from banks (+), lent to banks (−), ₹ lakh crore';
  function liquidityTwin(M) {
    const L = turned(M.liq), O = D.liq_ops && Object.fromEntries(['sdf', 'vrrr', 'vrr', 'msf', 'net'].map(k => [k, decode(D.liq_ops[k])]));
    const t = Math.max(lastT(L), O ? lastT(O.net) : 0);
    return k => {
      const from = k === 'MAX' ? L.t[0] : anchor(t, k) + DAY, days = [];
      for (let d = from; d <= t; d += DAY) days.push(d);
      const inside = r => r.v.filter((_, i) => r.t[i] >= from);
      const taken = O ? O.sdf.t.map((d, i) => d >= from ? O.sdf.v[i] + O.vrrr.v[i] : 0) : [], lent = O ? O.vrr.t.map((d, i) => d >= from ? O.vrr.v[i] + O.msf.v[i] : 0) : [];
      const net = O ? inside(O.net) : [];
      return { days, min: Math.min(0, ...inside(L), ...net, ...lent.map(v => -v)), max: Math.max(...inside(L), ...net, ...taken) };
    };
  }
  function liquidity(grid, M, twin) {
    const L = turned(M.liq), A = turned(M.liq_avg);
    const at = new Map(L.t.map((t, i) => [t, L.v[i]])), avgAt = new Map(A.t.map((t, i) => [t, A.v[i]]));
    const x = last(L), t = lastT(L);
    // Under ₹0.15 lakh crore is less than the figure's usual move from one day to the next: neither a surplus nor a shortage.
    const title = Math.abs(x) < 0.15 ? `Banks’ cash was close to balance on ${longDate(t)}: the RBI ${x > 0 ? 'absorbed' : 'injected'} a net ${cr(Math.abs(x) * 1e5)}`
      : x > 0 ? `Banks had surplus cash: the RBI absorbed ${lcr(x)} on ${longDate(t)}` : `Banks were short of cash: the RBI injected ${lcr(x)} on ${longDate(t)}`;
    const F = figure(grid, {
      span: 'c6', title,
      sub: 'Whether banks have more cash than they need or less, read from what the RBI does about it each day: it absorbs a surplus (above the line) and injects cash to meet a shortage (below it). The figure counts every operation still running, not only that day’s. The line is the average of 20 weekdays.',
      source: 'RBI, money market operations',
      csv: () => csv('india-banking-liquidity', ['date', 'net_absorption_lakh_cr', 'avg_20_weekdays'], L.t.map((tt, i) => [iso(tt), L.v[i], avgAt.get(tt) ?? ''])),
    });
    const cut = k => {
      const { days, min, max } = twin(k);
      return [days.map(d => ({ t: d, label: fmtDay(d), tip: fmtDate(d) })), [{ name: 'Net', v: days.map(d => at.get(d) ?? null) }],
        [{ name: '20-weekday average', color: '--s1', kind: 'line', v: days.map(d => avgAt.get(d) ?? null) }], { min, max }];
    };
    const [c0, s0, o0, scale] = cut('1Y');
    const C = columns(F.plot, { cats: c0, series: s0, overlay: o0, ...scale, packed: true, sign: ['--s3', '--s4'], signNames: ['Net taken in: cash surplus', 'Net lent: cash shortage'], legendOverlay: true, fmt: v => (v >= 0 ? '+' : '−') + num(Math.abs(v), 2), yfmt: v => num(v, 0), label: PAIR_LABEL,
      height: pairHeight, tick: pairTick });
    segmented(F.controls, [['3M', '3M'], ['6M', '6M'], ['1Y', '1Y'], ['MAX', 'Max']], '1Y', k => C.set(...cut(k)), 'Range');
  }

  /* ── What the RBI used each day: cash taken in above the line, cash lent below ── */
  function liquidityOps(grid, twin) {
    const O = D.liq_ops;
    if (!O) return;
    const net = decode(O.net), t = lastT(net);
    const kinds = [
      { id: 'sdf', name: 'Standing deposit facility (SDF)', key: 'Deposit facility (SDF)', color: '--s3', dir: 1 },
      { id: 'vrrr', name: 'Variable rate reverse repo (VRRR)', key: 'Reverse repo (VRRR)', color: '--s1', dir: 1 },
      { id: 'vrr', name: 'Variable rate repo (VRR)', key: 'Repo (VRR)', color: '--s4', dir: -1 },
      { id: 'msf', name: 'Marginal standing facility (MSF)', key: 'Marginal facility (MSF)', color: '--s2', dir: -1 },
    ].map(k => { const r = decode(O[k.id]); return { ...k, at: new Map(r.t.map((tt, i) => [tt, r.v[i]])) }; });
    const netAt = new Map(net.t.map((tt, i) => [tt, net.v[i]]));
    // Every calendar day, so a day the RBI did not publish shows as a gap.
    const days = [];
    for (let d = net.t[0]; d <= t; d += DAY) days.push(d);

    const fortnight = days.slice(-14).filter(d => netAt.has(d));
    const used = id => fortnight.map(d => kinds.find(k => k.id === id).at.get(d));
    const avg = id => used(id).reduce((a, b) => a + b, 0) / fortnight.length;
    const on = id => used(id).filter(v => v > 0).length;
    const span = id => `on ${word(on(id))} of the ${fortnight.length} days to ${longDate(t)}`;
    const parked = `${lcr(avg('sdf'))} a day`;
    const title = avg('vrr') > avg('vrrr') && on('vrr') >= 3 ? `The RBI lent to banks at repo auctions ${span('vrr')}, while banks parked ${parked} with it`
      : avg('vrrr') > avg('vrr') && on('vrrr') >= 3 ? `The RBI drained cash through reverse repo auctions ${span('vrrr')}, on top of the ${parked} banks parked with it`
      : `Banks parked ${parked} with the RBI in the two weeks to ${longDate(t)}, and its auctions were little used`;
    const amount = v => (v < 0 ? '−' : '+') + num(Math.abs(v), 2);
    const F = figure(grid, {
      span: 'c6', title,
      sub: `Which tools the RBI uses to steer banks’ cash, day by day. The net figure says whether banks have too much cash or too little; the tools say how the RBI is answering, and whether some banks are short while others have plenty.
        <ol><li><b>SDF</b>: banks leave spare cash with the RBI overnight, at their own choice.</li>
        <li><b>VRRR</b>: the RBI takes in more cash at auction.</li>
        <li><b>VRR</b>: the RBI lends cash at auction.</li>
        <li><b>MSF</b>: banks borrow overnight at a penalty rate, usually as a last resort.</li></ol>
        Cash taken in is drawn above the line and cash lent below it. Each day shows that day’s operations only, so an auction that runs over several days counts once, on the day it was held; the net liquidity chart also counts those still running. The black line is the RBI’s own net figure. It includes outright bond purchases and sales and the RBI’s standing liquidity facilities, so on some days it differs from the sum of the colours.`,
      source: `RBI Weekly Statistical Supplement, issue of ${fmtDate(P(O.release))}`,
      csv: () => csv('india-rbi-liquidity-operations', ['date', ...kinds.map(k => `${k.id}_lakh_cr`), 'net_absorption_lakh_cr'],
        net.t.map((tt, i) => [iso(tt), ...kinds.map(k => k.at.get(tt)), net.v[i]])),
    });
    let shown = [];
    const cut = k => {
      const { days: ds, min, max } = twin(k);
      shown = ds;
      return [shown.map(d => ({ t: d, label: fmtDay(d), tip: fmtDate(d) })),
        kinds.map(q => ({ id: q.id, name: q.key, color: q.color, v: shown.map(d => q.at.has(d) ? q.dir * q.at.get(d) : null) })),
        [{ name: 'Net', color: '--ink', kind: 'line', thin: true, v: shown.map(d => netAt.get(d) ?? null) }], { min, max }];
    };
    const [cats, series, overlay, scale] = cut('1Y');
    const row = (color, name, v) => `<div class="r"><i style="background:var(${color})"></i><span>${esc(name)}</span><em>${amount(v)}</em></div>`;
    const C = columns(F.plot, {
      cats, series, overlay, ...scale, packed: true, aria: title, tick: pairTick, yfmt: v => num(v, 0),
      label: PAIR_LABEL, height: pairHeight,
      tip: i => {
        const d = shown[i];
        if (!netAt.has(d)) return `<b>${fmtDate(d)}</b><div class="m">${d > t ? 'Not published yet' : 'Not published'}</div>`;
        return `<b>${fmtDate(d)}</b>` + kinds.filter(k => k.at.get(d) >= 0.005).map(k => row(k.color, k.name, k.dir * k.at.get(d))).join('') + row('--ink', 'Net', netAt.get(d));
      },
    });
    segmented(F.controls, [['3M', '3M'], ['6M', '6M'], ['1Y', '1Y']], '1Y', k => C.set(...cut(k)), 'Range');
  }

  /* ── Who is borrowing short: what each raised in the month, and the change on a year over it ── */
  function shortFunding(grid) {
    const X = D.funding;
    if (!X) return;
    const who = [
      { k: 'tb', name: 'Government T-bills', end: 'Government', short: 'T-bills', say: 'the government', color: '--s1', dash: '0.1 7.5' },
      { k: 'cd', name: 'Bank CDs', end: 'Banks', short: 'CDs', say: 'banks', color: '--s2', dash: '9 8.5' },
      { k: 'cp', name: 'Corporate CP', end: 'Companies', short: 'CP', say: 'companies', color: '--s3' },
    ].map(w => {
      const raised = decode(X[w.k].raised), yoy = decode(X[w.k].yoy), at = r => new Map(r.t.map((t, i) => [t, r.v[i]]));
      return { ...w, yoy, raisedAt: at(raised), yoyAt: at(yoy), first: raised.t[0] };
    });
    const t = Math.max(...who.map(w => lastT(w.yoy)));
    const months = (a, b) => { const out = []; for (let d = new Date(a); d <= b; d = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 1))) out.push(+d); return out; };

    const [a, b, c] = who.slice().sort((x, y) => Math.abs(last(y.yoy)) - Math.abs(last(x.yoy)));
    const by = w => { const n = Math.round(Math.abs(last(w.yoy))); return n ? `${n}% ${last(w.yoy) > 0 ? 'more' : 'less'}` : 'the same'; };
    const title = `${cap(a.say)} ${a.k === 'tb' ? 'is' : 'are'} raising ${by(a).replace('the same', 'as much')} short-term money ${by(a) === 'the same' ? 'as' : 'than'} a year ago, ${b.say} ${by(b)} and ${c.say} ${by(c)}`;
    const ends = [...new Set(who.map(w => lastT(w.yoy)))].sort().map(e => `${list(who.filter(w => lastT(w.yoy) === e).map(w => w.short))} to ${fmtMonth(e)}`);
    const F = figure(grid, {
      span: 'c6', title,
      sub: `Who is borrowing for less than a year, and whether they are raising more than they were. Banks tend to sell more CDs when deposits fall short of lending, and companies more commercial paper when it costs less than a bank loan.
        <ol><li><b>Treasury bills</b>: sold by the government at weekly auctions, for 91, 182 and 364 days.</li>
        <li><b>Certificates of deposit (CDs)</b>: tradable deposits sold by banks.</li>
        <li><b>Commercial paper (CP)</b>: short-term notes sold by companies, finance companies included.</li></ol>
        The lines are the change on a year earlier, on the left scale; the pale bars are what each raised in the month, on the right. Each line takes the latest three months together, because single months jump about: issuance surges at quarter-ends, and three months always hold exactly one. Some of the money only replaces paper falling due. Both scales share the zero line.`,
      source: `RBI Bulletin, weekly supplement and bill auctions · ${ends.join(', ')}`,
      csv: () => csv('india-short-term-funding', ['month', ...who.map(w => `${w.k}_raised_lakh_cr`), ...who.map(w => `${w.k}_3m_change_on_year_pct`)],
        months(Math.min(...who.map(w => w.first)), t).map(m => [iso(m).slice(0, 7), ...who.map(w => w.raisedAt.get(m) ?? ''), ...who.map(w => w.yoyAt.get(m) ?? '')])),
    });
    let shown = [];
    const tight = () => window.innerWidth < 560;     // a phone: short names
    const cut = k => {
      const all = months(Math.min(...who.map(w => w.yoy.t[0])), t);
      shown = k === 'MAX' ? all : all.slice(-12);
      const pick = at => shown.map(m => at.get(m) ?? null);
      return [monthCats(shown), who.map(w => ({ name: w.name, color: w.color, v: pick(w.raisedAt) })), null,
        { lines: { label: 'Lines: change on a year', yfmt: v => num(v, 0) + '%', end: (r, q) => `${tight() ? r.short : r.end} ${pct(q, 0)}`,
          series: who.map(w => ({ end: w.end, short: w.short, color: w.color, dash: w.dash, v: pick(w.yoyAt) })) } }];
    };
    const [cats, series, , more] = cut('1Y');
    const C = columns(F.plot, {
      cats, series, ...more, mode: 'group', aria: title, label: 'Bars: ₹ lakh crore', yfmt: v => String(+v.toFixed(2)),
      height: W => Math.round(Math.max(310, Math.min(420, W * 0.7))),
      tip: i => `<b>${fmtMonth(shown[i])}</b>` + who.filter(w => w.raisedAt.has(shown[i])).map(w => {
        const q = w.yoyAt.get(shown[i]);
        return `<div class="r"><i style="background:var(${w.color})"></i><span>${esc(w.name)}</span><em>₹${num(w.raisedAt.get(shown[i]), 2)}${q == null ? '' : ` · ${pct(q, 0)}`}</em></div>`;
      }).join('') + '<div class="m">₹ lakh crore in the month · three-month change on a year</div>',
    });
    segmented(F.controls, [['1Y', '1Y'], ['MAX', 'Max']], '1Y', k => C.set(...cut(k)), 'Range');
  }

  /* ── 04 External sector ───────────────────────────── */
  function external() {
    const grid = section('external', 'The rupee and the external sector', '', '');
    const X = D.external;
    if (!X) return;
    const res = decode(X.reserves), x = last(res), pk = Math.max(...res.v), pkT = res.t[res.v.indexOf(pk)];
    const RF = lineFig(grid, {
      span: 'c7', title: x >= pk ? `Foreign-exchange reserves reached a record ${usd(x)}` : `Reserves were ${usd(x)} on ${fmtDay(lastT(res))}, ${usd(pk - x)} below their peak of ${fmtMonth(pkT)}`,
      sub: 'The RBI’s total foreign-exchange reserves, US$ billion, weekly.', source: `RBI, Weekly Statistical Supplement · released ${fmtDate(P(X.reserves_release))}`,
      file: 'india-forex-reserves', fmt: usd, ranges: ALL, range: '3Y',
      panels: [{ fmt: usd, yfmt: v => '$' + v, series: [{ id: 'r', name: 'Reserves', t: res.t, v: res.v, color: '--s1' }] }], endLabel: (r, q) => usd(q),
    });
    if (!importCover(grid, res)) RF.F.f.classList.replace('c7', 'c12');
    const peersOk = rupeePeers(grid);
    const reer = decode(X.reer), rv = last(reer);
    const prov = new Set(X.reer_provisional.map(d => P(d)));
    lineFig(grid, {
      span: peersOk ? 'c5' : 'c12', title: `The rupee’s real effective rate is ${num(rv, 1)}, ${num(Math.abs(rv - 100), 1)}% ${rv < 100 ? 'below' : 'above'} its 2015–16 level`,
      sub: 'Real effective exchange rate against 40 currencies, trade-weighted and adjusted for consumer prices, 2015–16 = 100. Below 100, the rupee is cheaper than in the base year. Recent months are provisional.',
      source: 'RBI Bulletin', file: 'india-reer', fmt: v => num(v, 2), tipDate: t => fmtMonth(t) + (prov.has(t) ? ' (provisional)' : ''),
      panels: [{ fmt: v => num(v, 2), base: 100, series: [{ id: 'r', name: 'REER', t: reer.t, v: reer.v, color: '--s2' }] }], endLabel: (r, q) => num(q, 1),
    });
    if (S.exports && S.imports && S.trade_deficit) {
      const d = last(S.trade_deficit), t = lastT(S.trade_deficit), hi = since(S.trade_deficit, true);
      lineFig(grid, {
        span: 'c7', title: `The merchandise trade deficit was ${usd(d)} in ${mon(t)}` + (d > prev(S.trade_deficit) ? (hi ? `, the widest since ${fmtMonth(hi)}` : ', the widest on record here') : ''),
        sub: 'Goods exports and imports, US$ billion a month, and the gap between them.', source: 'RBI, Database on Indian Economy; Ministry of Commerce releases',
        file: 'india-trade', fmt: usd, tipDate: fmtMonth, ranges: ALL, range: '3Y',
        panels: [
          { h: 1.6, label: 'Exports and imports, $bn', fmt: usd, yfmt: v => v, series: [
            { id: 'x', name: 'Exports', t: S.exports.t, v: S.exports.v, color: '--s1' },
            { id: 'm', name: 'Imports', t: S.imports.t, v: S.imports.v, color: '--s2' }] },
          { h: 1, label: 'Deficit, $bn', fmt: usd, yfmt: v => v, series: [{ id: 'd', name: 'Deficit', t: S.trade_deficit.t, v: S.trade_deficit.v, color: '--s4' }] },
        ],
      });
    }
    const cab = decode(X.cab), std = decode(X.std);
    const q = t => { const d = new Date(t); const fyq = Math.floor(((d.getUTCMonth() + 9) % 12) / 3) + 1; const fy = d.getUTCMonth() >= 3 ? d.getUTCFullYear() : d.getUTCFullYear() - 1; return `Q${fyq} ${fy}-${String(fy + 1).slice(2)}`; };
    lineFig(grid, {
      span: 'c5', title: `The current account ${last(cab) < 0 ? 'deficit' : 'surplus'} was ${num(Math.abs(last(cab)), 1)}% of GDP in ${q(lastT(cab))}; short-term debt was ${p1(last(std))} of reserves at end-${mon(lastT(std))}`,
      sub: 'Current-account balance as a share of quarterly GDP, and external debt due within a year (original maturity) as a share of reserves.',
      source: 'RBI; Department of Economic Affairs', file: 'india-external-vulnerability', tipDate: t => `Quarter to ${fmtDate(t)}`, ranges: [['5Y', '5Y'], ['MAX', 'Max']],
      panels: [
        { label: 'Current account, % of GDP', fmt: p1, yfmt: v => v + '%', base: 0, series: [{ id: 'c', name: 'Current account', short: 'CAB', t: cab.t, v: cab.v, color: '--s1' }] },
        { label: 'Short-term debt, % of reserves', fmt: p1, yfmt: v => v + '%', series: [{ id: 's', name: 'Short-term debt', short: 'ST debt', t: std.t, v: std.v, color: '--s4' }] },
      ], endLabel: (r, v) => p1(v),
    });
    grid.note(`<b>Reserves were ${usd(x)}</b> in the week to ${longDate(lastT(res))}, and the rupee’s real effective rate was ${num(rv, 1)} in ${monthName(lastT(reer))}.`);
    grid.summary(`Reserves ${usd(x)}`);
  }

  /* ── 05 Equity markets ────────────────────────────── */
  function equities() {
    const grid = section('equities', 'Equity markets', '', '');
    if (D.matrix) matrix(grid, D.matrix);
    const R = D.rotation;
    if (R) {
      const bench = R.rows.find(r => /NIFTY 50/i.test(r.name));
      const rows = R.rows.filter(r => r !== bench);
      const kv = (k, v) => `<div class="r"><i></i><span>${esc(k)}</span><em>${v}</em></div>`;
      const fri = new Date(P(R.asof)).getUTCDay() === 5;
      const HZ = { d: ['Day', 'on the day'], w: ['Week', fri ? 'this week' : 'over the past week'], y: ['Past year', 'over the year'] };
      const val = (r, k) => (k === 'y' ? r.v : r[k]);
      const have = Object.keys(HZ).filter(k => rows.every(r => val(r, k) != null) && (!bench || val(bench, k) != null));
      let k = have.includes('y') ? 'y' : have[0];
      const title = k => {
        const v = rows.slice().sort((a, b) => val(b, k) - val(a, k)), hi = v[0], lo = v[v.length - 1];
        const beat = bench ? v.filter(r => val(r, k) > val(bench, k)).length : null;
        return `${hi.name} led the sectors ${HZ[k][1]}, ${pct(val(hi, k), 1)}; ${lo.name} trailed, ${pct(val(lo, k), 1)}` + (beat != null ? `. ${cap(word(beat))} of ${word(v.length)} beat the Nifty 50` : '');
      };
      const cfg = { marks: [] };
      const setMark = k => { cfg.marks = bench ? [{ v: val(bench, k), label: `Nifty 50 ${pct(val(bench, k), 1)}` }] : []; };
      const F = figure(grid, {
        span: 'c5', title: title(k),
        sub: `Price change of the NSE sector indices, dividends excluded, ${have.includes('d') ? 'on the day against the previous close, ' : ''}${have.includes('w') ? `over the week from ${fmtDate(P(R.week_from))} and ` : ''}over the year from ${fmtDate(P(R.from))}, to ${fmtDate(P(R.asof))}. The mark shows the Nifty 50, so bars to its right beat the index. Pick a horizon to re-rank.`,
        source: `NSE · to ${fmtDate(P(R.asof))}`, csv: () => csv('india-sector-rotation', ['index', 'day_pct', 'week_pct', 'year_pct', 'last'], R.rows.map(r => [r.name, r.d ?? '', r.w ?? '', r.v, r.last])),
      });
      const rowsAt = k => rows.map(r => ({ id: r.name, name: r.name, value: val(r, k), label: pct(val(r, k), 1),
        tip: `<b>${esc(r.name)}</b>` + have.map(j => kv(HZ[j][0], pct(val(r, j), 2))).join('') + kv('Last', num(r.last, 2)) }));
      setMark(k);
      const B = bars(F.plot, cfg);
      if (have.length > 1) segmented(F.controls, have.map(j => [j, HZ[j][0]]), k, x => { k = x; setMark(k); B.update(rowsAt(k)); F.title.textContent = title(k); }, 'Horizon');
      B.update(rowsAt(k));
    }
    const V = D.valuations;
    if (V) {
      const b = V.rows.find(r => /NIFTY 50/i.test(r.name)), rest = V.rows.filter(r => r !== b);
      const rich = rest.slice().sort((a, c) => c.pct - a.pct)[0];
      const F = figure(grid, {
        span: 'c7', title: b ? `The Nifty 50’s P/E of ${num(b.now, 1)} sits at the ${ord(b.pct)} percentile of its history; ${rich.name} is the dearest sector` : `${rich.name} is the dearest sector against its own history`,
        sub: 'Each index’s current valuation ranked against its own month-end history: 0 is the cheapest it has been, 100 the dearest, 50 the median. Bars right of the line are dearer than usual. Sectors are measured on P/E, or P/B where that is the approved metric.',
        source: `NSE index valuations · ${fmtDate(P(V.rows[0].asof))}`,
        csv: () => csv('india-sector-valuations', ['index', 'metric', 'current', 'percentile', 'history_from', 'history_to', 'months'], V.rows.map(r => [r.name, r.metric, r.now, r.pct, r.from, r.to, r.n])),
      });
      bars(F.plot, { marks: [{ v: 0, label: 'Median' }] }).update(V.rows.map(r => ({ id: r.name, name: r.name === 'NIFTY 50' ? 'Nifty 50' : r.name, note: `${r.metric} ${num(r.now, 1)}`,
        value: r.pct - 50, sign: r.pct - 50, color: r.pct >= 50 ? 'var(--s2)' : 'var(--s1)', label: ord(r.pct),
        tip: `<b>${esc(r.name)}</b>` + kv(r.metric, num(r.now, 2)) + kv('Percentile', ord(r.pct)) + kv('History', `${monthName(ym(r.from))} to ${monthName(ym(r.to))}, ${r.n} months`) })));
    }
    // Drawdowns (c7) beside the mid- and small-cap premium (c5); either alone takes the row.
    const DDF = drawdownFig(grid), PRM = niftyValuation(grid);
    if (DDF && !PRM) DDF.F.f.classList.replace('c7', 'c12');
    if (PRM && !DDF) PRM.F.f.classList.replace('c5', 'c12');
    const FL = D.flows;
    if (FL) {
      const w = FL.weekly, lw = w[w.length - 1];
      const verb = v => v >= 0 ? 'bought' : 'sold';
      colFig(grid, {
        span: 'c7', mode: 'group', title: `Domestic institutions ${verb(lw.dii)} ${cr(Math.abs(lw.dii))} of shares in the week to ${fmtDay(P(lw.w))}; foreign investors ${verb(lw.fpi)} ${cr(Math.abs(lw.fpi))}`,
        sub: 'Net purchases of shares in the cash market by foreign portfolio investors and domestic institutions, ₹ crore, weeks to Friday. Provisional NSE data; pale weeks are missing a session.',
        source: 'NSE, provisional institutional flows', cats: w.map(r => ({ label: fmtDay(P(r.w)), tip: `Week to ${fmtDate(P(r.w))}`, note: r.complete ? null : 'A trading session is missing from this week.' })),
        series: [{ name: 'Foreign investors', color: '--s1', v: w.map(r => r.fpi) }, { name: 'Domestic institutions', color: '--s2', v: w.map(r => r.dii) }],
        faded: i => !w[i].complete, fmt: v => cr(v).replace('₹-', '−₹'), yfmt: v => num(v / 1000, 0) + 'k', label: '₹ crore',
        csv: () => csv('india-institutional-flows-weekly', ['week_ending', 'fpi_net_cr', 'dii_net_cr', 'sessions'], w.map(r => [r.w, r.fpi, r.dii, r.n])),
      });
    }
    const fpi = S.fpi_nsdl;
    if (fpi) {
      const mtd = D.monthly.fpi_mtd;
      const ts = fpi.t.slice(), vs = fpi.v.slice();
      if (mtd && ym(mtd.month) > lastT(fpi)) { ts.push(ym(mtd.month)); vs.push(mtd.value); }
      const n = ts.length, full = mtd && ym(mtd.month) > lastT(fpi) ? n - 2 : n - 1;
      const cats = monthCats(ts); if (n - 1 > full) cats[n - 1].note = `Month to date, to ${fmtDate(P(mtd.asof))}`;
      colFig(grid, {
        span: 'c5', title: `Foreign portfolio investors ${vs[full] >= 0 ? 'put in' : 'took out'} a net ${cr(Math.abs(vs[full]))} in ${mon(ts[full])}` + (n - 1 > full ? `; ${cr(Math.abs(vs[n - 1]))} ${vs[n - 1] >= 0 ? 'in' : 'out'} so far in ${mon(ts[n - 1])}` : ''),
        sub: 'Net foreign portfolio investment in India, ₹ crore a month. The pale column is the month to date.', source: 'NSDL',
        cats, series: [{ name: 'Net FPI', v: vs }], sign: true, faded: i => i > full, fmt: v => (v < 0 ? '−' : '') + cr(Math.abs(v)), yfmt: v => num(v / 1000, 0) + 'k', label: '₹ crore',
        csv: () => csv('india-fpi-monthly', ['month', 'net_inr_crore'], ts.map((t, i) => [iso(t).slice(0, 7), vs[i]])),
      });
    }
    const VO = D.vol;
    if (VO) {
      const vix = decode(VO.vix), rv = decode(VO.rv);
      const shade = []; let st = null;
      for (let i = 0; i < rv.t.length; i++) {
        const above = rv.v[i] > vix.v[i];
        if (above && st == null) st = rv.t[i];
        if (!above && st != null) { shade.push([st, rv.t[i]]); st = null; }
      }
      if (st != null) shade.push([st, lastT(rv)]);
      const a = last(vix), b = last(rv);
      const VF = lineFig(grid, {
        span: 'c6', title: a < b ? `Options price less volatility than the market has shown: India VIX ${num(a, 1)} against realised ${num(b, 1)}` : `Options price more volatility than the market has shown: India VIX ${num(a, 1)} against realised ${num(b, 1)}`,
        sub: 'India VIX, the volatility implied by Nifty options, against the Nifty 50’s realised volatility over the past 30 calendar days, annualised. Shaded where realised ran above implied.',
        source: 'NSE', file: 'india-vix-realised', ranges: [['6M', '6M'], ['1Y', '1Y'], ['MAX', '2Y']], range: '1Y',
        height: W => Math.round(Math.max(300, Math.min(420, W * 0.74))),
        panels: [{ fmt: v => num(v, 1), yfmt: String, shade, series: [
          { id: 'v', name: 'India VIX', short: 'VIX', t: vix.t, v: vix.v, color: '--s2' },
          { id: 'r', name: 'Realised', t: rv.t, v: rv.v, color: '--s1' }] }],
      });
      if (!skewFig(grid)) VF.F.f.classList.replace('c6', 'c12');
      grid.note(`<b>India VIX was ${num(a, 1)}</b> on ${longDate(lastT(vix))}, against realised volatility of ${num(b, 1)}%.`);
    }
    if (D.matrix) grid.summary(grid.summaryText || 'Indices, sectors, flows');
  }

  function matrix(grid, X) {
    const HK = ['1D', '1W', '1M', 'YTD', '1Y', '3Y', '5Y'].filter(k => k !== '1D' || X.groups.some(g => g.rows.some(r => r.returns['1D'] != null)));
    const rows = X.groups.flatMap(g => g.rows.map(r => ({ ...r, label: r.label.replace(/^NIFTY /, 'Nifty '), gl: g.label, st: r.st.map(P) })));
    const y1 = rows.filter(r => r.returns['1Y'] != null), up = y1.filter(r => r.returns['1Y'] > 0).length;
    const best = y1.slice().sort((a, b) => b.returns['1Y'] - a.returns['1Y'])[0];
    const F = figure(grid, {
      span: 'c12', title: `${OfN(up, y1.length)} NSE indices gave positive total returns over the year; ${best.label} led with ${pct(best.returns['1Y'], 1)}`,
      sub: `Total returns in rupees, % (3Y and 5Y a year, compounded). Off high: distance from the highest close of the past five years. Click a horizon to rank by it; click again to reverse, a third time to regroup.`,
      source: `NSE gross total-return indices · to ${fmtDate(P(X.asof))}`,
      csv: () => csv('india-equity-matrix', ['group', 'index', ...HK, 'off_5y_high'], rows.map(r => [r.gl, r.label, ...HK.map(k => r.returns[k]), r.off_high])),
    });
    const wrap = h('div', { class: 'mxwrap' }, F.plot);
    const tbl = h('table', { class: 'mx' }, wrap);
    const hr = h('tr', {}, h('thead', {}, tbl));
    h('th', { scope: 'col' }, hr, 'Index'); h('th', { scope: 'col' }, hr, '52 weeks');
    let sortK = null, sortDir = -1;
    const ths = [];
    for (const k of [...HK, 'off']) {
      const th = h('th', { scope: 'col' }, hr); th.dataset.k = k; ths.push(th);
      h('button', { type: 'button' }, th, k === 'off' ? 'Off high' : k).addEventListener('click', () => {
        if (sortK !== k) { sortK = k; sortDir = -1; } else if (sortDir === -1) sortDir = 1; else sortK = null;
        draw();
      });
    }
    const scale = {};
    for (const k of HK) { const a = rows.map(r => Math.abs(r.returns[k])).filter(v => v != null && isFinite(v)).sort((x, y) => x - y); scale[k] = a[Math.floor(a.length * 0.8)] || 1; }
    const tb = h('tbody', {}, tbl);
    const val = r => sortK === 'off' ? r.off_high : r.returns[sortK];
    function draw() {
      for (const th of ths) th.dataset.k === sortK ? th.setAttribute('aria-sort', sortDir < 0 ? 'descending' : 'ascending') : th.removeAttribute('aria-sort');
      tb.innerHTML = '';
      const groups = sortK ? [{ label: `Ranked by ${sortK === 'off' ? 'distance from high' : sortK}`, rows: rows.filter(r => val(r) != null).sort((a, b) => sortDir * (val(a) - val(b))) }]
        : X.groups.map(g => ({ label: g.label, rows: rows.filter(r => r.gl === g.label) }));
      for (const g of groups) {
        h('th', { colspan: HK.length + 3, scope: 'rowgroup' }, h('tr', { class: 'g' }, tb), g.label);
        for (const r of g.rows) {
          const tr = h('tr', { class: 'm nolink' }, tb);
          tr.innerHTML = `<td><span class="nm">${esc(r.label)}</span></td><td class="sp"><svg aria-hidden="true"></svg></td>` + HK.map(k => {
            const v = r.returns[k];
            if (v == null) return '<td class="h">–</td>';
            const a = Math.min(1, Math.abs(v) / scale[k]) * 30;
            return `<td class="h${sortK === k ? ' colsel' : ''}" style="--heat:color-mix(in srgb, var(${v >= 0 ? '--gain' : '--loss'}) ${a.toFixed(0)}%, transparent)"><span>${signed(v, 1)}</span></td>`;
          }).join('') + `<td class="${sortK === 'off' ? 'colsel' : ''}">${r.off_high == null ? '–' : signed(r.off_high, 1)}</td>`;
          if (r.sv.length > 1) spark(tr.querySelector('svg'), r.st, r.sv, { base: 100, color: '--ink2' });
        }
      }
    }
    draw();
  }

  /* ── 06 Public finances ───────────────────────────── */
  function publicFinances() {
    const grid = section('fiscal', 'Public finances', '', '');
    const X = D.fiscal;
    if (!X) return;
    const G = X.gst;
    if (G && G.length) {
      const r = G[G.length - 1];
      colFig(grid, {
        span: 'c6', mode: 'group', title: `Gross GST revenue ${r.gross_yoy >= 0 ? 'rose' : 'fell'} ${num(Math.abs(r.gross_yoy), 1)}% from a year earlier in ${mon(ym(r.m))}, to ₹${num(r.gross / 1e5, 2)} lakh crore`,
        sub: 'Year-on-year growth of gross GST revenue and net revenue after refunds, excluding compensation cess.', source: 'GST Council and GSTN monthly revenue reports',
        cats: G.map(x => ({ label: MON[+x.m.slice(5) - 1], tip: monthName(ym(x.m)) })), series: [{ name: 'Gross', color: '--s1', v: G.map(x => x.gross_yoy) }, { name: 'Net of refunds', color: '--s2', v: G.map(x => x.net_yoy) }],
        fmt: p1, yfmt: v => v + '%',
        tip: i => `<b>${monthName(ym(G[i].m))}</b>` + kv('Gross', `₹${num(G[i].gross, 0)} cr · ${pct(G[i].gross_yoy, 1)}`) + kv('Net', `₹${num(G[i].net, 0)} cr · ${pct(G[i].net_yoy, 1)}`),
        csv: () => csv('india-gst', ['month', 'gross_crore', 'net_crore', 'gross_yoy_pct', 'net_yoy_pct'], G.map(x => [x.m, x.gross, x.net, x.gross_yoy, x.net_yoy])),
      });
    }
    const CAG = X.cag, fys = Object.keys(CAG).sort();
    const cur = fys[fys.length - 1], recent = fys.slice(-4);
    const FM = ['Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'Jan', 'Feb', 'Mar'];
    const ft = k => Date.UTC(2001, 3 + k, 1);                     // fiscal month k on a dummy April–March year
    const fx = t => FM[(new Date(t).getUTCMonth() + 9) % 12];
    const full = m => MONTHS[(FM.indexOf(m) + 3) % 12];            // "Oct" → "October"
    const fyShort = fy => fy.slice(2, 4) + '–' + fy.slice(-2);
    // This year bold and shaded; last year in a second colour; earlier years in greys behind them.
    const STYLE = [{ color: '--c2', width: 1.4 }, { color: '--c1', width: 1.4 }, { color: '--s2', width: 1.9 }, { color: '--s1', width: 2.8 }];
    const fySeries = (key, scale) => recent.map((fy, j) => {
      const c = CAG[fy]; const v = c[key].map((x, i) => scale(x, c)).filter(x => x != null);
      const st = STYLE[j + 4 - recent.length], now = fy === cur;
      return { id: fy, name: fy, short: fyShort(fy), t: c.months.slice(0, v.length).map(m => ft(FM.indexOf(m))), v, ...st, thin: !now && j < recent.length - 2,
        ...(now ? { fill: ['--s1', null], fillOpacity: 0.1 } : {}) };
    }).filter(r => r.v.length);
    const fyEnd = (r, q, f0, small, p) => `${small ? r.short : r.name} ${p.fmt(q)}`;
    const cc = CAG[cur], k = cc.capex.length - 1, latestM = full(cc.months[k]);
    const prevFy = CAG[fys[fys.length - 2]];
    const fyHeight = W => Math.round(Math.max(320, Math.min(420, W * 0.66)));

    const I = X.interest;
    if (I && I.length) {
      const b = I[I.length - 1], a = I.find(r => r.fy === '2014-15') || I[0];
      colFig(grid, {
        span: 'c6', title: `Interest takes ${num(b.share, 1)}% of revenue receipts in the ${b.fy} ${b.status === 'Budget' ? 'budget' : 'accounts'}, against ${num(a.share, 1)}% in ${a.fy}`,
        sub: 'Central government interest payments as a share of revenue receipts, by fiscal year. Pale columns are provisional or budget figures.',
        source: 'Controller General of Accounts; Union Budget', cats: I.map(r => ({ label: r.fy.slice(2, 4) + '-' + r.fy.slice(-2), tip: `${r.fy} (${r.status.toLowerCase()})` })),
        series: [{ name: 'Interest share', color: '--s1', v: I.map(r => r.share) }], faded: i => I[i].status !== 'Actual', fmt: p1, yfmt: v => v + '%',
        tick: (i, c, every) => (i % every === (c.length - 1) % every ? c[i].label : null),
        csv: () => csv('india-interest-share', ['fiscal_year', 'status', 'interest_share_pct'], I.map(r => [r.fy, r.status, r.share])),
      });
    }

    // Capital spending against the budget, and as a share of all spending.
    if (cc.capex_be) {
      const share = cc.capex[k] / cc.capex_be * 100;
      const prevShare = prevFy && prevFy.capex_be && prevFy.capex[k] != null ? prevFy.capex[k] / prevFy.capex_be * 100 : null;
      const pace = { id: 'pace', name: 'Even pace', short: 'Even', t: FM.map((m, i) => ft(i)), v: FM.map((m, i) => (i + 1) / 12 * 100), color: '--mut', width: 1.2, dash: '4 4', noEnd: true };
      lineFig(grid, {
        span: 'c6', title: `By ${latestM} the government had spent ${num(share, 0)}% of its capital budget` + (prevShare != null ? `, against ${num(prevShare, 0)}% a year earlier` : ''),
        sub: `Central government capital expenditure so far in each fiscal year, as a share of that year’s budget estimate, ${recent[0]} to ${cur}. The dashed line is an even pace, a twelfth of the budget each month; spending usually lags it and catches up in the last quarter.`,
        source: 'Controller General of Accounts, monthly accounts', file: 'india-capex-progress', fmt: v => num(v, 0) + '%',
        xlabel: t => fx(t), tipDate: t => fx(t) + ', so far this fiscal year', height: fyHeight,
        panels: [{ fmt: v => num(v, 0) + '%', yfmt: v => v + '%', thresholds: [{ v: 100, label: 'Full budget', left: true }],
          series: [pace, ...fySeries('capex', (x, c) => c.capex_be ? x / c.capex_be * 100 : null)] }],
        endLabel: fyEnd,
      });
    }
    {
      // Monthly spending is the change in each year's cumulative accounts; a month whose
      // predecessor is missing cannot be differenced and is left out.
      const mrows = [];
      for (const fy of fys) {
        const c = CAG[fy];
        c.months.forEach((m, i) => {
          const j = FM.indexOf(m);
          if (i ? FM.indexOf(c.months[i - 1]) !== j - 1 : j !== 0) return;
          if (c.capex[i] == null || c.revex[i] == null) return;
          mrows.push({ fy, m, yr: +fy.slice(0, 4) + (j >= 9 ? 1 : 0), cap: c.capex[i] - (i ? c.capex[i - 1] : 0), rev: c.revex[i] - (i ? c.revex[i - 1] : 0) });
        });
      }
      const M12 = mrows.slice(-12);
      const ytd = c => c && c.capex[k] != null && c.revex[k] != null && c.months[k] === cc.months[k] ? c.capex[k] / (c.capex[k] + c.revex[k]) * 100 : null;
      const s = ytd(cc), ps = ytd(prevFy);
      if (M12.length >= 6 && s != null) {
        const sh = r => r.cap / (r.cap + r.rev) * 100;
        colFig(grid, {
          span: 'c6', title: `Capital spending made up ${num(s, 1)}% of central government spending from April to ${latestM}` + (ps != null ? `, ${s > ps + 0.05 ? 'up' : s < ps - 0.05 ? 'down' : 'unchanged'} from ${num(ps, 1)}% a year earlier` : ''),
          sub: 'Central government spending each month, ₹ lakh crore, split into capital expenditure (roads, railways, defence equipment and other assets that last) and revenue expenditure (salaries, subsidies, interest and other running costs). A larger capital share is spending of better quality: it adds to the economy’s capacity. Monthly figures are the change in the cumulative accounts; spending bunches in March, the last month of the fiscal year.',
          source: 'Controller General of Accounts, monthly accounts', label: '₹ lakh crore',
          cats: M12.map(r => ({ label: r.m, tip: `${full(r.m)} ${r.yr} (${r.fy})` })),
          series: [{ name: 'Capital', color: '--s1', v: M12.map(r => r.cap) }, { name: 'Revenue', color: '--c2', v: M12.map(r => r.rev) }],
          fmt: v => '₹' + num(v, 2) + ' lakh cr', yfmt: v => num(v, 0),
          tip: i => { const r = M12[i]; return `<b>${full(r.m)} ${r.yr}</b>` + kv('Capital', '₹' + num(r.cap, 2) + ' lakh cr') + kv('Revenue', '₹' + num(r.rev, 2) + ' lakh cr') + kv('Capital share', num(sh(r), 1) + '%'); },
          height: W => Math.round(Math.max(300, Math.min(400, W * 0.62))),
          csv: () => csv('india-expenditure-quality', ['fiscal_year', 'month', 'capital_lakh_cr', 'revenue_lakh_cr', 'capital_share_pct'], M12.map(r => [r.fy, r.m, r.cap, r.rev, sh(r)])),
        });
      }
    }

    // The deficit against the budget, and how it is financed.
    if (cc.fd_be) {
      const share = cc.fd[k] / cc.fd_be * 100;
      const prevShare = prevFy && prevFy.fd_be && prevFy.fd[k] != null ? prevFy.fd[k] / prevFy.fd_be * 100 : null;
      lineFig(grid, {
        span: 'c6', title: `The fiscal deficit reached ${lcr(cc.fd[k])} by ${latestM}, ${num(share, 0)}% of the ${cur} budget` + (prevShare != null ? `, against ${num(prevShare, 0)}% a year earlier` : ''),
        sub: `Central government fiscal deficit so far in each fiscal year, ₹ lakh crore, ${recent[0]} to ${cur}, against this year’s budget estimate. The deficit is what the government borrows to cover spending beyond its receipts; it builds through the year and jumps in March.`,
        source: 'Controller General of Accounts, monthly accounts', file: 'india-fiscal-deficit-ytd', fmt: v => '₹' + num(v, 2) + 'L cr',
        xlabel: t => fx(t), tipDate: t => fx(t) + ', so far this fiscal year', height: fyHeight,
        panels: [{ fmt: v => '₹' + num(v, 2) + 'L cr', yfmt: v => (v < 0 ? '−₹' : '₹') + Math.abs(v) + 'L', thresholds: [{ v: cc.fd_be, label: `${cur} budget, ${lcr(cc.fd_be)}`, left: true }], series: fySeries('fd', x => x) }],
        endLabel: fyEnd,
      });
    }
    const FI = X.financing;
    if (FI && FI.months.length) {
      const rowsF = FI.months.concat(FI.budget ? [FI.budget] : []), nb = FI.months.length, Lm = FI.months[nb - 1];
      const mb = Lm.parts[0] / Lm.deficit * 100, bm = FI.budget ? FI.budget.parts[0] / FI.budget.deficit * 100 : null;
      const cash = Lm.parts[3];
      const COLS = ['--s1', '--s3', '--s5', '--c1', '--s6'];
      colFig(grid, {
        span: 'c6', title: `Market borrowing financed ${num(mb, 0)}% of the deficit to ${full(Lm.m)}` + (bm != null ? `, against ${num(bm, 0)}% in the budget` : '')
          + (cash < -0.05 ? `; the government also built up ${lcr(cash)} of cash` : cash > 0.05 ? `; it also drew down ${lcr(cash)} of cash` : ''),
        sub: `How the ${FI.fy} fiscal deficit is financed, so far this year at each month and in the full-year budget (the pale column), ₹ lakh crore. Market borrowing is dated securities and Treasury bills; small savings are the National Small Savings Fund and the securities issued against it; other domestic sources include state provident funds and deposits. Sources stack above zero; a build-up of the government’s cash stacks below it. The dots are the deficit itself.`,
        source: 'Controller General of Accounts, monthly accounts (sources of financing)', label: '₹ lakh crore',
        cats: rowsF.map((r, i) => ({ label: i === nb ? 'Budget' : r.m, tip: i === nb ? `${FI.fy} budget, full year` : `April to ${full(r.m)}, ${FI.fy}` })),
        series: FI.groups.map((g, j) => ({ name: g, color: COLS[j], v: rowsF.map(r => r.parts[j]) })),
        overlay: [{ name: 'Fiscal deficit', color: '--ink', v: rowsF.map(r => r.deficit) }], legendOverlay: true,
        faded: i => i === nb, fmt: v => (v < 0 ? '−' : '') + '₹' + num(Math.abs(v), 2) + ' lakh cr', yfmt: v => num(v, 0),
        tip: i => { const r = rowsF[i]; return `<b>${esc(i === nb ? FI.fy + ' budget, full year' : 'April to ' + full(r.m) + ', ' + FI.fy)}</b>`
          + FI.groups.map((g, j) => `<div class="r"><i style="background:var(${COLS[j]})"></i><span>${esc(g)}</span><em>${(r.parts[j] < 0 ? '−' : '') + '₹' + num(Math.abs(r.parts[j]), 2)}</em></div>`).join('')
          + kv('Fiscal deficit', '₹' + num(r.deficit, 2) + ' lakh cr'); },
        height: W => Math.round(Math.max(300, Math.min(400, W * 0.62))),
        csv: () => csv('india-deficit-financing', ['fiscal_year', 'period', ...FI.groups, 'fiscal_deficit'], rowsF.map((r, i) => [FI.fy, i === nb ? 'Budget estimate' : 'April to ' + full(r.m), ...r.parts, r.deficit])),
      });
    }
    grid.note(`<b>Capital spending reached ${lcr(cc.capex[k])}</b> in the first ${word(k + 1)} months of ${cur}` + (cc.capex_be ? `, ${num(cc.capex[k] / cc.capex_be * 100, 0)}% of the budget.` : '.'));
    grid.summary(`Capex ${cc.capex_be ? num(cc.capex[k] / cc.capex_be * 100, 0) + '% of budget' : lcr(cc.capex[k])}`);
  }

  /* ── 07 Consumer confidence ───────────────────────── */
  function consumers() {
    const grid = section('consumers', 'Households and consumers', '', '');
    const C = D.consumer;
    if (!C) return;
    const ser = g => ({ t: C.series[g].t.map(P), csi: C.series[g].csi, fei: C.series[g].fei });
    const U = ser('Urban'), R = ser('Rural');
    const cu = last({ v: U.csi }), fu = last({ v: U.fei });
    lineFig(grid, {
      span: 'c7', title: `Urban households are ${cu < 100 ? 'gloomy about today' : 'upbeat about today'} but ${fu > 100 ? 'hopeful about the year ahead' : 'gloomy about the year ahead'}: indices of ${num(cu, 1)} and ${num(fu, 1)}`,
      sub: 'RBI consumer confidence surveys. The current situation index compares conditions with a year ago; the future expectations index looks a year ahead. 100 is neutral: above it, optimists outnumber pessimists.',
      source: 'RBI, urban and rural consumer confidence surveys', file: 'india-consumer-confidence', tipDate: fmtMonth,
      panels: [
        { label: 'Current situation', fmt: v => num(v, 1), base: 100, series: [
          { id: 'uc', name: 'Urban', t: U.t, v: U.csi, color: '--s1' }, { id: 'rc', name: 'Rural', t: R.t, v: R.csi, color: '--s2' }] },
        { label: 'Year ahead', fmt: v => num(v, 1), base: 100, series: [
          { id: 'uf', name: 'Urban', t: U.t, v: U.fei, color: '--s1' }, { id: 'rf', name: 'Rural', t: R.t, v: R.fei, color: '--s2' }] },
      ],
    });
    const SP = C.spending;
    if (SP && SP.Urban) {
      const u = SP.Urban, r = SP.Rural, un = u.now[u.now.length - 1];
      lineFig(grid, {
        span: 'c5', title: `A net ${num(Math.abs(un), 0)}% of urban households report ${un >= 0 ? 'more' : 'less'} non-essential spending than a year ago`,
        sub: 'Share of households reporting higher spending on non-essential items minus the share reporting lower, now against a year ago and expected a year ahead.',
        source: 'RBI, consumer confidence surveys', file: 'india-discretionary-spending', fmt: v => signed(v, 1), tipDate: fmtMonth,
        panels: [{ fmt: v => signed(v, 1), series: [
          { id: 'un', name: 'Urban, now', short: 'Urban', t: u.t.map(P), v: u.now, color: '--s1', width: 2.2 },
          { id: 'ua', name: 'Urban, year ahead', short: 'Urban 1Y', t: u.t.map(P), v: u.ahead, color: '--s1', dash: '5 4' },
          r && { id: 'rn', name: 'Rural, now', short: 'Rural', t: r.t.map(P), v: r.now, color: '--s2', width: 2.2 },
          r && { id: 'ra', name: 'Rural, year ahead', short: 'Rural 1Y', t: r.t.map(P), v: r.ahead, color: '--s2', dash: '5 4' },
        ].filter(Boolean) }],
      });
    }
    const CO = C.components;
    if (CO && CO.length) {
      const names = [...new Set(CO.map(c => c.name))];
      const get = (geo, hz, n) => (CO.find(c => c.geo === geo && c.h === hz && c.name === n) || {}).net;
      const worst = names.map(n => [n, get('Urban', 'current', n)]).filter(x => x[1] != null && x[0] !== 'Prices').sort((a, b) => a[1] - b[1])[0];
      const F = figure(grid, {
        span: 'c12', title: worst ? `Leaving prices aside, urban households are gloomiest about ${worst[0].toLowerCase()} today, at a net ${signed(worst[1], 1)}` : 'What households say, by topic',
        sub: `Net balance of optimistic over pessimistic answers, as the RBI reports it, ${monthName(P(C.latest))} survey. For prices, rising prices count as pessimism, so a deeply negative balance means most households see prices going up.`,
        source: 'RBI, consumer confidence surveys',
        csv: () => csv('india-consumer-components', ['geography', 'horizon', 'component', 'net_balance'], CO.map(c => [c.geo, c.h, c.name, c.net])),
      });
      const wrap = h('div', { class: 'mxwrap' }, F.plot);
      const t = h('table', { class: 'mx comp' }, wrap);
      t.innerHTML = '<thead><tr><th>Topic</th><th>Urban, now</th><th>Urban, year ahead</th><th>Rural, now</th><th>Rural, year ahead</th></tr></thead>';
      const cell = v => v == null ? '<td class="h">–</td>' : `<td class="h" style="--heat:color-mix(in srgb, var(${v >= 0 ? '--gain' : '--loss'}) ${(Math.min(1, Math.abs(v) / 60) * 34).toFixed(0)}%, transparent)"><span>${signed(v, 1)}</span></td>`;
      h('tbody', {}, t).innerHTML = names.map(n => `<tr class="m"><td><span class="nm">${esc(n)}</span></td>${cell(get('Urban', 'current', n))}${cell(get('Urban', 'ahead', n))}${cell(get('Rural', 'current', n))}${cell(get('Rural', 'ahead', n))}</tr>`).join('');
    }
    grid.note(`<b>The urban current situation index was ${num(cu, 1)}</b> in the ${monthName(P(C.latest))} survey, and the year-ahead index ${num(fu, 1)}.`);
    grid.summary(`Urban confidence ${num(cu, 1)} now, ${num(fu, 1)} ahead`);
  }

  /* ── Notes ───────────────────────────────────────── */
  function method() {
    PG.notes([
      ...(D.rbi_briefing ? ['The RBI briefing quotes the article’s opening paragraph, its conclusion and the first sentence of each section. Only pointers to its charts are removed, and words the RBI’s page splits with a stray hyphen are rejoined. Figures are put in bold here, not in the article. The article is written by RBI staff and says that its views are theirs and do not represent the RBI’s.'] : []),
      'Every figure reads the same stored, validated official data as the India dashboard, through its own loaders. Nothing is estimated or filled in: a gap in a source stays a gap.',
      'Inflation: headline and food use the official published rates, base 2012 to December 2025 and base 2024 from January 2026, and only months the India database marks as official or checked; its unmarked headline rows for March to December 2023 are not MoSPI’s year-on-year rates and are left out. The contribution chart uses its own verified base-2024 store, so its total can differ slightly from the published rate.',
      'Industrial production is MoSPI’s General index, base 2022–23, published from April 2023; earlier figures on a different base are not joined to it.',
      'Banking liquidity is the RBI’s net figure turned round, so that absorption, which takes up a surplus, is above zero and injection, which meets a shortage, is below. The average uses 20 weekdays and is left blank where a weekday is missing.',
      ...(D.liq_ops ? ['RBI liquidity operations are the daily amounts in Table 8 of its Weekly Statistical Supplement, with its net figure turned round in the same way.'] : []),
      ...(D.funding ? ['Short-term funding is gross issuance in months reported in full, and the lines compare the latest three months with the same three a year earlier. Until November 2025 the RBI reported CDs by fortnights ending on alternate Fridays, which do not add up to calendar months, so the change for CDs compares the amount raised per day covered. The RBI published CDs for both 12 and 15 December 2025, which overlap, and only the second is counted.'] : []),
      'Bank credit and deposits take the last reporting date of each month and compare it with the nearest reporting date a year earlier, as the RBI does in its own growth rates. The levels come from the RBI’s Database on Indian Economy and, for dates it has not been updated to, from the Weekly Statistical Supplement.',
      'Equity returns: the index table uses NSE gross total-return indices in rupees; sector rotation uses price indices, without dividends. Valuation percentiles use completed month-ends only.',
      'Bonds: the 10-year yield (FBIL) and the 91-day bill’s primary-auction yield come from the weekly sheet of the RBI’s DBIE workbook, which is refreshed by hand, and, for the weeks after it, from the RBI’s Weekly Statistical Supplement, to two decimals; the two are checked against each other where they overlap. The repo rate steps on each MPC decision date from the RBI Sentinel archive, and the RBI’s own weekly repo column is checked against it.',
      'Import cover divides month-end reserves (the last weekly reading of the month) by the average of the past twelve months of goods imports, and is left out for any month without twelve consecutive months of imports.',
      'The rupee and its peers use the Federal Reserve’s H.10 noon buying rates, on days every rate is published. The peer basket is the geometric mean of eight currencies’ values in dollars, equally weighted.',
      'Mid- and small-cap valuations use NSE’s daily index files, the last of each month. NSE moved index P/Es from standalone to consolidated earnings on 31 March 2021 (press release of 23 February 2021), so the premium chart starts on that date.',
      'Drawdowns use the same stored NSE gross total-return histories as the index table, with its checks; the 52-week high is the highest close of the past 252 sessions, so the first 251 sessions of each history only seed it.',
      'Downside skew is the dashboard’s own calculation from NSE’s daily F&O bhavcopies: for the last session of each week, implied volatility is solved from each option’s close with Black–Scholes (6% interest, 1.2% dividend yield), put and call volatility are read at 25 delta and interpolated to a constant 30 days, and the call is taken from the put. Only weeks with an official Nifty 50 close count.',
      'Public finances come from the Controller General of Accounts’ monthly accounts and the Union Budget; budget-year figures are estimates, not outturns.',
    ], D.problems);
  }

  PG.theme();
  lead();
  keyFigures();
  briefing();
  growth();
  inflation();
  money();
  external();
  equities();
  publicFinances();
  consumers();
  method();
  PG.navigation();
})();
