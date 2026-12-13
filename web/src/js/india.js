/* Monetaria web edition: the India page.
   Built from india.json, which the export reads through the India dashboard's
   own loaders. Every title and note that quotes a number is computed here from
   the data the figure draws. */
(() => {
  const { h, esc, signed, num, P, fmtDate, fmtDay, fmtMonth, iso, decode, atOrBefore, anchor, change,
    segmented, line, bars, columns, spark, csv, MON, DAY } = MC;
  const { MONTHS, word, cap, ofN, OfN, list, longDate, monthName, pct, pp, bp, ym, section, figure, chips } = PG;
  const D = PG.data();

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
      const a = last(c), b = prev(c);
      parts.push(`Inflation ${a > b + 0.05 ? 'rises' : a < b - 0.05 ? 'eases' : 'holds'} at ${num(a, 1)}%`.replace('rises at', 'rises to').replace('eases at', 'eases to'));
    }
    if (move && lastT(repo) - move.t < 75 * DAY) parts.push(`the RBI ${move.d > 0 ? 'raises' : 'cuts'} its repo rate to ${num(move.v, 2)}%`);
    else if (repo) parts.push(`the repo rate stays at ${num(last(repo), 2)}%`);
    if (parts.length) {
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
    document.querySelector('.standfirst').textContent = sf.join(' ');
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
    if (D.iip_industries) iipBreadth(grid, D.iip_industries);
    if (D.youth) {
      const y = dec(D.youth['15–29']), a = dec(D.youth['15+']);
      if (y) lineFig(grid, {
        span: 'c6',
        title: `Urban youth unemployment was ${p1(last(y))} in ${mon(lastT(y))}, ${last(y) > prev(y) ? 'up' : last(y) < prev(y) ? 'down' : 'unchanged'} from ${p1(prev(y))}`,
        sub: 'Unemployment rate in towns and cities by current weekly status, from the monthly Periodic Labour Force Survey: people aged 15 to 29, and everyone aged 15 and over.',
        source: 'MoSPI, Periodic Labour Force Survey', file: 'india-urban-unemployment', fmt: p1, tipDate: fmtMonth,
        panels: [{ fmt: p1, yfmt: v => v + '%', series: [{ id: 'y', name: 'Aged 15–29', t: y.t, v: y.v, color: '--s4' }].concat(a ? [{ id: 'a', name: 'Aged 15+', t: a.t, v: a.v, color: '--s1' }] : []) }],
      });
    }
    grid.note(notes.length ? cap(list(notes)) + '.' : '');
    if (!grid.summaryText && g) grid.summary(`Industrial output +${num(last(g), 1)}% in ${mon3(lastT(g))}`);
  }

  /* How many industries grew each month, counted from the same industry table. */
  function iipBreadth(grid, X) {
    const up = X.months.map((m, i) => X.rows.filter(r => r.v[i] != null && r.v[i] > 0).length);
    const dn = X.months.map((m, i) => X.rows.filter(r => r.v[i] != null && r.v[i] < 0).length);
    const n = X.months.length - 1, lo = Math.min(...up), loI = up.indexOf(lo);
    colFig(grid, {
      span: 'c6', title: `${cap(word(up[n]))} of ${X.rows.length} industries grew in ${monthName(ym(X.months[n]))}, against ${word(up[n - 1])} a month earlier` + (loI !== n ? `; the low was ${word(lo)}, in ${monthName(ym(X.months[loI]))}` : ''),
      sub: 'Manufacturing industries whose output rose (up) or fell (down) from a year earlier, each month. A broad recovery shows as more industries growing, not just a higher headline.',
      source: 'MoSPI, index of industrial production by industry',
      cats: X.months.map(m => ({ label: MON[+m.slice(5) - 1], tip: monthName(ym(m)) })),
      series: [{ name: 'Growing', color: '--s1', v: up }, { name: 'Shrinking', color: '--s2', v: dn.map(v => -v) }],
      fmt: v => num(Math.abs(v), 0), yfmt: v => String(Math.abs(v)),
      csv: () => csv('india-iip-breadth', ['month', 'industries_growing', 'industries_shrinking', 'industries'], X.months.map((m, i) => [m, up[i], dn[i], X.rows.length])),
    });
  }

  function iipTable(grid, X) {
    const F = figure(grid, {
      span: 'c12', title: `${cap(word(X.breadth.expanding))} of ${X.breadth.total} manufacturing industries grew from a year earlier in ${monthName(ym(X.latest))}`,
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
      lineFig(grid, {
        span: 'c7', title: `Inflation was ${p1(a)} in ${mon(t)}, ${where}`, file: 'india-cpi', fmt: p2, tipDate: fmtMonth,
        sub: 'Consumer prices, % change from a year earlier. Headline and food use base 2012 to December 2025 and base 2024 from January 2026; food is the Food and beverages group. The RBI targets 4%, with a band of 2% to 6%.',
        source: 'MoSPI, consumer price index', ranges: [['1Y', '1Y'], ['MAX', 'Max']],
        panels: [{ fmt: p2, yfmt: v => v + '%', thresholds: [{ v: 4, label: '4% target', left: true }, { v: 6, label: '6% upper limit', left: true }], series: [
          { id: 'h', name: 'Headline', t: c.t, v: c.v, color: '--s1', width: 2.3 },
          S.cpi_food && { id: 'f', name: 'Food', t: S.cpi_food.t, v: S.cpi_food.v, color: '--s2' },
          S.cpi_core && { id: 'c', name: 'Core', t: S.cpi_core.t, v: S.cpi_core.v, color: '--s3' },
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
      const call = decode(M.call), treps = decode(M.treps), mrepo = decode(M.mrepo), sdf = decode(M.sdf), msf = decode(M.msf), rp = decode(M.repo);
      const t = lastT(call), gap = Math.round((last(call) - rp.v[atOrBefore(rp.t, t)]) * 100);
      lineFig(grid, {
        span: 'c6', title: `The overnight call rate was ${Math.abs(gap)} bp ${gap < 0 ? 'below' : 'above'} the repo rate on ${longDate(t)}`,
        sub: 'India’s overnight money-market rates, daily: the weighted average call rate, TREPS and market repo. They move inside a corridor whose floor is the standing deposit facility and ceiling the marginal standing facility; the repo rate sits between.',
        source: 'RBI, money market operations', file: 'india-overnight-rates', fmt: p2,
        ranges: [['3M', '3M'], ['6M', '6M'], ['1Y', '1Y'], ['MAX', 'Max']], range: '6M',
        panels: [{ fmt: p2, yfmt: v => num(v, 2) + '%', series: [
          { id: 'msf', name: 'MSF (ceiling)', short: 'MSF', t: msf.t, v: msf.v, color: '--c1', width: 1.2, dash: '4 3' },
          { id: 'repo', name: 'Repo', t: rp.t, v: rp.v, color: '--ink', width: 1.6, dash: '6 3' },
          { id: 'sdf', name: 'SDF (floor)', short: 'SDF', t: sdf.t, v: sdf.v, color: '--c1', width: 1.2, dash: '4 3' },
          { id: 'call', name: 'Call rate', short: 'Call', t: call.t, v: call.v, color: '--s1', width: 2.2 },
          { id: 'treps', name: 'TREPS', t: treps.t, v: treps.v, color: '--s2' },
          { id: 'mrepo', name: 'Market repo', short: 'Mkt repo', t: mrepo.t, v: mrepo.v, color: '--s3' },
        ] }],
        chips: [{ id: 'treps', name: 'TREPS', color: '--s2' }, { id: 'mrepo', name: 'Market repo', color: '--s3' }],
      });
      liquidity(grid, M);
      grid.summary(`Call rate ${bp(gap)} against repo`);
    }
    if (S.credit && S.deposits) {
      const c = last(S.credit), d = last(S.deposits), t = lastT(S.credit);
      lineFig(grid, {
        span: 'c7', title: `Bank credit grew ${p1(c)} in the year to ${mon(t)}, ${c > d ? 'outpacing' : 'lagging'} deposits at ${p1(d)}`,
        sub: 'Year-on-year growth of scheduled commercial banks’ credit and aggregate deposits.', source: 'RBI, Database on Indian Economy',
        file: 'india-credit-deposits', fmt: p1, tipDate: fmtMonth, ranges: ALL, range: '5Y',
        panels: [{ fmt: p1, yfmt: v => v + '%', series: [
          { id: 'c', name: 'Credit', t: S.credit.t, v: S.credit.v, color: '--s1', width: 2.2 },
          { id: 'd', name: 'Deposits', t: S.deposits.t, v: S.deposits.v, color: '--s2' },
        ] }],
      });
    }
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

  function liquidity(grid, M) {
    const L = decode(M.liq), A = decode(M.liq_avg);
    const avgAt = new Map(A.t.map((t, i) => [t, A.v[i]]));
    const x = last(L), t = lastT(L);
    const F = figure(grid, {
      span: 'c6', title: x < 0 ? `Banks had surplus cash: the RBI absorbed ${lcr(x)} on ${longDate(t)}` : `Banks were short of cash: the RBI injected ${lcr(x)} on ${longDate(t)}`,
      sub: 'Net liquidity the RBI added (+) or absorbed (−) through its operations, ₹ lakh crore, daily. Injection meets a shortage of cash in the banking system; absorption takes up a surplus. The line is the average of 20 weekdays.',
      source: 'RBI, money market operations',
      csv: () => csv('india-banking-liquidity', ['date', 'net_injection_lakh_cr', 'avg_20_weekdays'], L.t.map((tt, i) => [iso(tt), L.v[i], avgAt.get(tt) ?? ''])),
    });
    const cut = k => {
      const i0 = k === 'MAX' ? 0 : Math.max(0, atOrBefore(L.t, anchor(t, k)) + 1);
      const ts = L.t.slice(i0);
      return [ts.map(tt => ({ t: tt, label: fmtDay(tt), tip: fmtDate(tt) })), [{ name: 'Net injection', v: L.v.slice(i0) }], [{ name: '20-weekday average', color: '--s1', kind: 'line', v: ts.map(tt => avgAt.get(tt) ?? null) }]];
    };
    const [c0, s0, o0] = cut('6M');
    const C = columns(F.plot, { cats: c0, series: s0, overlay: o0, sign: ['--s4', '--s3'], signNames: ['Injection: cash shortage', 'Absorption: cash surplus'], legendOverlay: true, fmt: v => (v >= 0 ? '+' : '−') + num(Math.abs(v), 2), yfmt: v => num(v, 1), label: '₹ lakh crore',
      tick: monthTick });
    segmented(F.controls, [['3M', '3M'], ['6M', '6M'], ['1Y', '1Y'], ['MAX', 'Max']], '6M', k => C.set(...cut(k)), 'Range');
  }

  /* ── 04 External sector ───────────────────────────── */
  function external() {
    const grid = section('external', 'The rupee and the external sector', '', '');
    const X = D.external;
    if (!X) return;
    const res = decode(X.reserves), x = last(res), pk = Math.max(...res.v), pkT = res.t[res.v.indexOf(pk)];
    lineFig(grid, {
      span: 'c7', title: x >= pk ? `Foreign-exchange reserves reached a record ${usd(x)}` : `Reserves were ${usd(x)} on ${fmtDay(lastT(res))}, ${usd(pk - x)} below their peak of ${fmtMonth(pkT)}`,
      sub: 'The RBI’s total foreign-exchange reserves, US$ billion, weekly.', source: `RBI, Weekly Statistical Supplement · released ${fmtDate(P(X.reserves_release))}`,
      file: 'india-forex-reserves', fmt: usd, ranges: ALL, range: '3Y',
      panels: [{ fmt: usd, yfmt: v => '$' + v, series: [{ id: 'r', name: 'Reserves', t: res.t, v: res.v, color: '--s1' }] }], endLabel: (r, q) => usd(q),
    });
    const reer = decode(X.reer), rv = last(reer);
    const prov = new Set(X.reer_provisional.map(d => P(d)));
    lineFig(grid, {
      span: 'c5', title: `The rupee’s real effective rate is ${num(rv, 1)}, ${num(Math.abs(rv - 100), 1)}% ${rv < 100 ? 'below' : 'above'} its 2015–16 level`,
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
      span: 'c5', title: `The current account ${last(cab) < 0 ? 'deficit' : 'surplus'} was ${num(Math.abs(last(cab)), 1)}% of GDP in ${q(lastT(cab))}; short-term debt is ${p1(last(std))} of reserves`,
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
      const vix = decode(VO.vix), rv = decode(VO.rv), dd = decode(VO.dd);
      const shade = []; let st = null;
      for (let i = 0; i < rv.t.length; i++) {
        const above = rv.v[i] > vix.v[i];
        if (above && st == null) st = rv.t[i];
        if (!above && st != null) { shade.push([st, rv.t[i]]); st = null; }
      }
      if (st != null) shade.push([st, lastT(rv)]);
      const a = last(vix), b = last(rv);
      lineFig(grid, {
        span: 'c6', title: a < b ? `Options price less volatility than the market has shown: India VIX ${num(a, 1)} against realised ${num(b, 1)}` : `Options price more volatility than the market has shown: India VIX ${num(a, 1)} against realised ${num(b, 1)}`,
        sub: 'India VIX, the volatility implied by Nifty options, against the Nifty 50’s realised volatility over the past 30 calendar days, annualised. Shaded where realised ran above implied.',
        source: 'NSE', file: 'india-vix-realised', ranges: [['6M', '6M'], ['1Y', '1Y'], ['MAX', '2Y']], range: '1Y',
        panels: [{ fmt: v => num(v, 1), yfmt: String, shade, series: [
          { id: 'v', name: 'India VIX', short: 'VIX', t: vix.t, v: vix.v, color: '--s2' },
          { id: 'r', name: 'Realised', t: rv.t, v: rv.v, color: '--s1' }] }],
      });
      const d = last(dd), worst = Math.min(...dd.v), wT = dd.t[dd.v.indexOf(worst)];
      lineFig(grid, {
        span: 'c6', title: d > -0.5 ? `The Nifty 50 closed at or near its 52-week high` : `The Nifty 50 is ${num(Math.abs(d), 1)}% below its 52-week high` + (worst < d - 1 ? `; the deepest fall in this window was ${num(Math.abs(worst), 1)}%, in ${fmtMonth(wT)}` : ''),
        sub: 'The Nifty 50’s fall from its highest close of the past 252 sessions, daily. Zero is a new high.',
        source: 'NSE', file: 'india-nifty-drawdown', ranges: [['6M', '6M'], ['1Y', '1Y'], ['MAX', '2Y']], range: '1Y',
        panels: [{ fmt: v => num(v, 1) + '%', yfmt: v => v + '%', base: 0, series: [{ id: 'd', name: 'Drawdown', t: dd.t, v: dd.v, color: '--s4' }] }],
      });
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
    const COL = ['--s5', '--s3', '--s2', '--s1'];
    const fySeries = (key, scale) => recent.map((fy, j) => {
      const c = CAG[fy]; const v = c[key].map((x, i) => scale(x, c)).filter(x => x != null);
      return { id: fy, name: fy, t: c.months.slice(0, v.length).map(m => ft(FM.indexOf(m))), v, color: COL[j + 4 - recent.length], width: fy === cur ? 2.4 : 1.5 };
    }).filter(r => r.v.length);
    const cc = CAG[cur], k = cc.capex.length - 1;
    if (cc.capex_be) {
      const share = cc.capex[k] / cc.capex_be * 100, prevFy = CAG[fys[fys.length - 2]];
      const prevShare = prevFy && prevFy.capex_be ? prevFy.capex[k] / prevFy.capex_be * 100 : null;
      lineFig(grid, {
        span: 'c6', title: `By ${MONTHS[(FM.indexOf(cc.months[k]) + 3) % 12]} the government had spent ${num(share, 0)}% of its capital budget` + (prevShare != null ? `, against ${num(prevShare, 0)}% a year earlier` : ''),
        sub: 'Central government capital expenditure so far in each fiscal year, as a share of that year’s budget estimate.', source: 'Controller General of Accounts, monthly accounts',
        file: 'india-capex-progress', fmt: v => num(v, 1) + '%', xlabel: t => fx(t), tipDate: t => fx(t) + ', cumulative',
        panels: [{ fmt: v => num(v, 1) + '%', yfmt: v => v + '%', thresholds: [{ v: 100, label: 'Budget' }], series: fySeries('capex', (x, c) => c.capex_be ? x / c.capex_be * 100 : null) }],
      });
    }
    if (cc.fd_be) {
      const share = cc.fd[k] / cc.fd_be * 100;
      lineFig(grid, {
        span: 'c6', title: `The fiscal deficit reached ${lcr(cc.fd[k])} by ${MONTHS[(FM.indexOf(cc.months[k]) + 3) % 12]}, ${num(share, 0)}% of the ${cur} budget`,
        sub: 'Central government fiscal deficit so far in each fiscal year, ₹ lakh crore, against this year’s budget estimate.', source: 'Controller General of Accounts, monthly accounts',
        file: 'india-fiscal-deficit-ytd', fmt: v => '₹' + num(v, 2) + 'L cr', xlabel: t => fx(t), tipDate: t => fx(t) + ', cumulative',
        panels: [{ fmt: v => '₹' + num(v, 2) + 'L cr', yfmt: v => v, thresholds: [{ v: cc.fd_be, label: `${cur} budget` }], series: fySeries('fd', x => x) }],
      });
    }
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
      'Every figure reads the same stored, validated official data as the India dashboard, through its own loaders. Nothing is estimated or filled in: a gap in a source stays a gap.',
      'Inflation: headline and food use the official published rates, base 2012 to December 2025 and base 2024 from January 2026. The contribution chart uses its own verified base-2024 store, so its total can differ slightly from the published rate.',
      'Industrial production is MoSPI’s General index, base 2022–23, published from April 2023; earlier figures on a different base are not joined to it.',
      'Banking liquidity keeps the RBI’s own sign: injection (+) meets a cash shortage, absorption (−) takes up a surplus. The average uses 20 weekdays and is left blank where a weekday is missing.',
      'Equity returns: the index table uses NSE gross total-return indices in rupees; sector rotation uses price indices, without dividends. Valuation percentiles use completed month-ends only.',
      'Public finances come from the Controller General of Accounts’ monthly accounts and the Union Budget; budget-year figures are estimates, not outturns.',
    ], D.problems);
  }

  PG.theme();
  lead();
  keyFigures();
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
