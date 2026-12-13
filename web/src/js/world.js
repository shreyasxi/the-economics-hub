/* Monetaria web edition: the World figures on the Global page.
   Reads DATA.world (world.json, exported from the World dashboard's snapshot and
   fetchers). weekly.js calls these builders inside its own sections, and the
   three World sections at the end. Every title quoting a number is computed
   from the data the figure draws. */
window.WORLD = (() => {
  const { s, h, esc, signed, num, P, fmtDate, fmtDay, fmtMonth, iso, decode, atOrBefore, anchor, segmented, placeTip,
    onView, line, bars, columns, spark, csv, MON, DAY } = MC;
  const { MONTHS, word, cap, ofN, OfN, list, longDate, monthName, pct, pp, bp, ym, section, figure, chips } = PG;
  const W = PG.data().world;
  if (!W) return null;

  /* ── Helpers ─────────────────────────────────────── */
  const dec = r => (r && r.d0 ? decode(r) : null);
  const monthsT = (m0, n) => { const [y, m] = m0.split('-').map(Number); return Array.from({ length: n }, (_, i) => Date.UTC(y, m - 1 + i, 1)); };
  const fromMonths = p => { const t = monthsT(p.m0, p.v.length), o = { t: [], v: [] }; p.v.forEach((v, i) => { if (v != null) { o.t.push(t[i]); o.v.push(v); } }); return o; };
  const last = r => r.v[r.v.length - 1];
  const lastT = r => r.t[r.t.length - 1];
  const kv = (k, v) => `<div class="r"><i></i><span>${esc(k)}</span><em>${v}</em></div>`;
  const p1 = v => num(v, 1) + '%', p2 = v => num(v, 2) + '%';
  const mName = t => MONTHS[new Date(t).getUTCMonth()];
  const mYear = t => `${mName(t)} ${new Date(t).getUTCFullYear()}`;
  const ym2t = m => Date.UTC(+m.slice(0, 4), +m.slice(5, 7) - 1, 1);
  // The latest observation against history: the last earlier date at least as high (or as low).
  const since = (r, higher) => { const n = r.v.length - 1, x = r.v[n]; for (let i = n - 1; i >= 0; i--) if (higher ? r.v[i] >= x : r.v[i] <= x) return r.t[i]; return null; };
  const share = (r, x) => r.v.filter(v => v < x).length / r.v.length * 100;
  const theName = n => /^(Caribbean|Middle East)$/.test(n) ? 'the ' + n : n;
  const endL = (r, q, f, small, p) => `${small ? r.short || r.name : r.name} ${(p.fmt || String)(q)}`;
  const keyRow = (parent, items) => { h('div', { class: 'ckey' }, parent).innerHTML = items.map(([n, c, k]) => `<span><i class="${k || 'sq'}" style="--c:var(${c})"></i>${esc(n)}</span>`).join(''); };

  function lineFig(grid, o) {
    const F = figure(grid, {
      span: o.span || 'c6', title: o.title, sub: o.sub, source: o.source,
      csv: o.csv || (() => csv(o.file, ['series', 'date', 'value'], o.panels.flatMap(p => p.series.flatMap(r => r.t.map((t, i) => [r.name, iso(t), r.v[i]]))))),
    });
    const L = line(F.plot, { panels: o.panels, range: o.range || 'MAX', height: o.height || (o.panels.length > 1 ? (W => Math.round(Math.max(350, Math.min(470, W * 0.85)))) : (W => Math.round(Math.max(270, Math.min(400, W * 0.64))))), endLabel: o.endLabel || endL, bands: o.bands,
      tipDate: o.tipDate, hidden: o.hidden, aria: o.title, sortTip: o.sortTip });
    if (o.ranges) segmented(F.controls, o.ranges, o.range || 'MAX', k => L.setRange(k), 'Range');
    if (o.chips) chips(F.controls, o.chips, (id, on) => L.toggle(id, on));
    return { F, L };
  }

  /* ── Equities: European sectors ───────────────────── */
  function europeSectors(grid) {
    const E = W.europe_sectors; if (!E) return;
    const fri = new Date(P(E.latest || E.as_of)).getUTCDay() === 5;
    const words = { d: 'on the day', w: fri ? 'this week' : 'over the past week', y: 'over the past year' };
    const HZ = [...(E.rows.every(r => r.d != null) ? [['d', 'Day']] : []), ['w', 'Week'], ['y', 'Past year']];
    const rowsAt = k => E.rows.map(r => ({ id: r.name, name: r.name.replace(' & ', ' and '), value: r[k], label: pct(r[k], 1),
      tip: `<b>${esc(r.name)}</b>` + HZ.map(([j, lab]) => kv(lab, pct(r[j], 2))).join('') }));
    const title = k => {
      const s_ = E.rows.slice().sort((a, b) => b[k] - a[k]), hi = s_[0], lo = s_[s_.length - 1], up = s_.filter(r => r[k] > 0).length;
      return `${hi.name.replace(' & ', ' and ')} led Europe’s sectors ${words[k]}, ${pct(hi[k], 1)}; ${lo.name.replace(' & ', ' and ')} trailed, ${pct(lo[k], 1)}` + (k !== 'y' ? ` (${up} of ${s_.length} rose)` : '');
    };
    let k = 'w';
    const F = figure(grid, {
      span: 'c6', title: title(k),
      sub: `Total return in euros of the STOXX Europe 600 supersectors, which include the UK and Switzerland, measured through sector ETFs. Pick a horizon to re-rank.`,
      source: `iShares STOXX Europe 600 sector ETFs, via Yahoo Finance · to ${fmtDate(P(E.latest || E.as_of))}`,
      csv: () => csv('europe-sectors', ['sector', ...HZ.map(([j, lab]) => lab.toLowerCase().replace(' ', '_') + '_pct')], E.rows.map(r => [r.name, ...HZ.map(([j]) => r[j])])),
    });
    const B = bars(F.plot, {});
    segmented(F.controls, HZ, k, x => { k = x; B.update(rowsAt(k)); F.title.textContent = title(k); }, 'Horizon');
    B.update(rowsAt(k));
  }

  function cape(grid) {
    const V = W.valuations; if (!V) return;
    {
      const c = dec(V.cape), e = dec(V.ecy), x = last(c), above = 100 - share(c, x);
      lineFig(grid, {
        span: 'c6', title: `The Shiller CAPE is ${num(x, 1)}, ${num(x / V.cape_avg, 1)} times its average; it has been higher in only ${num(above, 1)}% of months since ${new Date(c.t[0]).getUTCFullYear()}`,
        sub: 'Upper panel: the S&P 500’s price over ten years of inflation-adjusted earnings. Lower panel: the excess CAPE yield, the earnings yield (1 ÷ CAPE) minus the real 10-year Treasury yield. Dashed lines are each series’ average.',
        source: 'Robert Shiller, shillerdata.com', file: 'shiller-cape', tipDate: fmtMonth, ranges: [['10Y', '10Y'], ['30Y', '30Y'], ['MAX', 'Since 1881']],
        panels: [
          { label: 'CAPE', fmt: v => num(v, 1), yfmt: String, thresholds: [{ v: V.cape_avg, label: `Average ${num(V.cape_avg, 1)}`, left: true }], series: [{ id: 'c', name: 'CAPE', t: c.t, v: c.v, color: '--s1' }] },
          { label: 'Excess CAPE yield, %', fmt: p2, yfmt: v => v + '%', base: 0, thresholds: [{ v: V.ecy_avg, label: `Average ${p2(V.ecy_avg)}`, left: true }], series: [{ id: 'e', name: 'Excess yield', short: 'ECY', t: e.t, v: e.v, color: '--s2' }] },
        ],
      });
    }
  }

  function erp(grid) {
    const V = W.valuations; if (!V) return;
    const e = dec(V.erp), x = last(e), avg = V.erp_avg;
    lineFig(grid, {
      title: `The S&P 500’s implied equity risk premium is ${p2(x)}, ${x < avg ? 'below' : 'above'} its ${p2(avg)} average since ${new Date(e.t[0]).getUTCFullYear()}`,
      sub: 'Aswath Damodaran’s implied premium: the return the S&P 500 is priced to earn over the risk-free rate, given expected cash flows. Start of each month. A lower premium means investors are paid less for owning stocks.',
      source: 'Aswath Damodaran, NYU Stern', file: 'sp500-implied-erp', tipDate: fmtMonth, ranges: [['5Y', '5Y'], ['10Y', '10Y'], ['MAX', 'Since 2008']],
      panels: [{ fmt: p2, yfmt: v => v + '%', thresholds: [{ v: avg, label: `Average ${p2(avg)}`, left: true }], series: [{ id: 'erp', name: 'Implied ERP', short: 'ERP', t: e.t, v: e.v, color: '--s1' }] }],
    });
  }

  /* ── Rates: ten-year yields around the world ──────── */
  function globalYields(grid) {
    const G = W.global_yields; if (!G) return;
    const rows = G.rows.map(r => { const s_ = decode(r.monthly); return { ...r, s: s_ }; }).filter(r => r.s.v.length > 13);
    const at = (r, k) => {
      const n = r.s.v.length - 1, x = r.s.v[n];
      if (k === 'lvl') return x;
      const back = k === '1y' ? 12 : 3, i = n - back;
      return i >= 0 ? Math.round((x - r.s.v[i]) * 100) : null;
    };
    const lab = { lvl: 'Latest', '3m': 'Change over 3 months', '1y': 'Change over a year' };
    const rowsAt = k => rows.map(r => ({ id: r.code, name: r.label, note: r.stale ? 'stale' : null, value: at(r, k),
      label: k === 'lvl' ? p2(at(r, k)) : bp(at(r, k)), color: k === 'lvl' ? 'var(--s1)' : null,
      tip: `<b>${esc(r.label)}</b>` + kv(fmtMonth(lastT(r.s)), p2(last(r.s))) + kv('3 months', bp(at(r, '3m'))) + kv('A year', bp(at(r, '1y'))) + (r.note ? `<div class="m">${esc(r.note)}</div>` : '') }));
    const title = k => {
      const v = rows.map(r => [r, at(r, k)]).filter(x => x[1] != null).sort((a, b) => b[1] - a[1]);
      if (k === 'lvl') return `${v[0][0].label} pays the most to borrow for ten years, ${p2(v[0][1])}; ${v[v.length - 1][0].label} the least, ${p2(v[v.length - 1][1])}`;
      const up = v.filter(x => x[1] > 0).length;
      return `Ten-year yields rose in ${up} of ${v.length} countries over ${k === '1y' ? 'the past year' : 'three months'}; ${v[0][0].label} rose most, ${bp(v[0][1])}`;
    };
    let k = 'lvl';
    const F = figure(grid, {
      span: 'c6', title: title(k),
      sub: 'Ten-year government bond yields in 20 economies, monthly averages. Switch between the level and its change. Country definitions vary.',
      source: `OECD long-term interest rates; national central banks · to ${fmtMonth(Math.max(...rows.map(r => lastT(r.s))))}`,
      csv: () => csv('global-ten-year-yields', ['country', 'month', 'yield_pct'], rows.flatMap(r => r.s.t.map((t, i) => [r.label, iso(t).slice(0, 7), r.s.v[i]]))),
    });
    const B = bars(F.plot, {});
    segmented(F.controls, [['lvl', 'Level'], ['3m', '3M change'], ['1y', '1Y change']], k, x => { k = x; B.update(rowsAt(k)); F.title.textContent = title(k); }, 'Show');
    B.update(rowsAt(k));
  }

  /* ── Credit: emerging-market borrowing ────────────── */
  function emBorrowing(grid) {
    const E = W.em_borrowing; if (!E) return;
    const hy = dec(E.hy), ig = dec(E.ig), ust = dec(E.ust);
    lineFig(grid, {
      title: `Emerging-market high-yield companies pay ${p2(last(hy))} to borrow in dollars, ${Math.round((last(hy) - last(ust)) * 100)} bp over Treasuries`,
      sub: 'Yields on emerging-market companies’ dollar bonds, high yield and investment grade, against the 10-year Treasury. Weekly averages.',
      source: 'ICE BofA Emerging Markets Corporate Plus indices; US Treasury; via FRED', file: 'em-dollar-borrowing',
      ranges: [['1Y', '1Y'], ['MAX', '3Y']], tipDate: t => 'Week of ' + fmtDate(t),
      panels: [{ fmt: p2, yfmt: v => v + '%', series: [
        { id: 'hy', name: 'EM high yield', short: 'EM HY', t: hy.t, v: hy.v, color: '--s2' },
        { id: 'ig', name: 'EM investment grade', short: 'EM IG', t: ig.t, v: ig.v, color: '--s3' },
        { id: 'ust', name: '10-year Treasury', short: 'UST', t: ust.t, v: ust.v, color: '--s1' },
      ] }],
    });
  }

  /* ── Stress: euro area ───────────────────────────── */
  const CISS_NAMES = { SS_FIN: 'Financial intermediaries', SS_EMN: 'Equity markets', SS_MMN: 'Money markets', SS_BMN: 'Bond markets', SS_FXN: 'Foreign exchange', SS_CON: 'Cross-correlation' };
  const CISS_COL = { SS_FIN: '--s4', SS_EMN: '--s1', SS_MMN: '--s3', SS_BMN: '--s2', SS_FXN: '--s6', SS_CON: '--s5' };
  function ciss(grid) {
    const C = W.ciss; if (!C) return;
    const d = dec(C.daily), x = last(d), below = share(d, x);
    lineFig(grid, {
      title: `Euro-area systemic stress is ${num(x, 3)}, lower than on ${num(100 - below, 0)}% of days since ${new Date(d.t[0]).getUTCFullYear()}`,
      sub: 'The ECB’s composite indicator of systemic stress (CISS), daily. It rises when stress hits several markets at once: 0 is calm, values near 0.5 and above marked the 2008 and 2011–12 crises.',
      source: `European Central Bank · to ${fmtDate(lastT(d))}`, file: 'euro-area-ciss', ranges: [['1Y', '1Y'], ['3Y', '3Y'], ['MAX', 'Since 2011']], range: '3Y',
      panels: [{ fmt: v => num(v, 3), yfmt: v => num(v, 2), series: [{ id: 'ciss', name: 'CISS', t: d.t, v: d.v, color: '--s4' }] }],
    });
  }
  function cissDrivers(grid) {
    const C = W.ciss; if (!C) return;
    const keys = Object.keys(CISS_NAMES).filter(k => C.drivers[k]);
    const n = C.months.length - 1;
    const top = keys.slice().sort((a, b) => C.drivers[b][n] - C.drivers[a][n])[0];
    const { F } = colFig(grid, {
      title: `${CISS_NAMES[top]} added most to euro-area stress in ${monthName(ym(C.months[n]))}`,
      sub: 'The monthly average CISS split into what each market segment contributes. Cross-correlation is the extra stress when segments move together; it can be negative. Dots show the composite.',
      source: 'European Central Bank', cats: C.months.map(m => ({ label: MON[+m.slice(5) - 1], tip: monthName(ym(m)) })),
      series: keys.map(k => ({ name: CISS_NAMES[k], color: CISS_COL[k], v: C.drivers[k] })),
      overlay: [{ name: 'Composite', color: '--ink', v: C.composite }], fmt: v => num(v, 4), yfmt: v => num(v, 2),
      csv: () => csv('euro-area-ciss-drivers', ['month', ...keys.map(k => CISS_NAMES[k]), 'composite'], C.months.map((m, i) => [m, ...keys.map(k => C.drivers[k][i]), C.composite[i]])),
    });
  }

  function colFig(grid, o) {
    const F = figure(grid, { span: o.span || 'c6', title: o.title, sub: o.sub, source: o.source, csv: o.csv });
    const C = columns(F.plot, { ...o, aria: o.title });
    return { F, C };
  }

  /* ── Currencies and supply chains ─────────────────── */
  const FX_COL = ['--s1', '--s2', '--s3', '--s4', '--s5', '--s6', '--x1', '--x2', '--x3', '--x4', '--x5'];
  function emDollar(grid) {
    const E = W.em_dollar; if (!E) return;
    const rows = E.rows.map((r, i) => ({ id: r.id, name: r.name, short: r.id === 'em' ? 'EM index' : r.id.replace(/^usd_/, '').toUpperCase(), ...decode(r.s), color: FX_COL[i] }));
    const by = Object.fromEntries(rows.map(r => [r.id, r]));
    const peers = rows.filter(r => r.id !== 'em' && r.id !== 'inr').sort((a, b) => last(b) - last(a));
    const weakest = peers[0], strongest = peers[peers.length - 1];
    const show = new Set(['em', 'inr', weakest.id, strongest.id]);
    const inr = by.inr, em = by.em, t0 = inr.t[0];
    const mv = r => last(r) - 100;
    lineFig(grid, {
      title: `The rupee has ${mv(inr) >= 0 ? 'weakened' : 'strengthened'} ${num(Math.abs(mv(inr)), 1)}% against the dollar since ${mYear(t0)}, ${Math.abs(mv(inr)) > Math.abs(mv(em)) ? 'more' : 'less'} than the EM dollar index (${pct(mv(em), 1)})`,
      sub: 'Units per US dollar, weekly averages indexed to 100 on the first common week: above 100, the currency has weakened against the dollar. The Fed’s EM dollar index, the rupee, and the weakest and strongest of nine other EM currencies are shown; switch the others on below.',
      source: 'Federal Reserve H.10, via FRED', file: 'em-currencies-vs-dollar', tipDate: t => 'Week of ' + fmtDate(t),
      hidden: rows.filter(r => !show.has(r.id)).map(r => r.id), sortTip: true,
      endLabel: (r, q, f, small) => `${small ? r.short : r.name} ${pct(q - 100, 1)}`,
      panels: [{ fmt: v => num(v, 1), base: 100, yfmt: String, series: rows }],
      chips: rows.map(r => ({ id: r.id, name: r.name, color: r.color, off: !show.has(r.id) })),
    });
  }

  function supplyChain(grid) {
    const S = W.supply_chain; if (!S) return;
    const g = fromMonths(S.series), x = last(g), hi = since(g, x >= 0);
    lineFig(grid, {
      title: `Global supply chain pressure is ${num(Math.abs(x), 2)} standard deviations ${x >= 0 ? 'above' : 'below'} normal` + (hi && lastT(g) - hi > 300 * DAY ? `, the ${x >= 0 ? 'highest' : 'lowest'} since ${mYear(hi)}` : ''),
      sub: 'The New York Fed’s Global Supply Chain Pressure Index: shipping costs, delivery times, backlogs and inventories across seven economies, in standard deviations from the average. Monthly.',
      source: `Federal Reserve Bank of New York · ${fmtMonth(lastT(g))}`, file: 'global-supply-chain-pressure', tipDate: fmtMonth,
      ranges: [['3Y', '3Y'], ['10Y', '10Y'], ['MAX', 'Since 1998']], range: '10Y',
      panels: [{ fmt: v => signed(v, 2), base: 0, yfmt: v => num(v, 1), series: [{ id: 'g', name: 'GSCPI', t: g.t, v: g.v, color: '--s5' }] }],
    });
  }

  /* ── Central banks: real policy rates, and policy-rate paths ── */
  // Real policy rate: the policy rate less the latest year-on-year inflation, from the scoreboard.
  function realRates(grid) {
    const SB = W.scoreboard; if (!SB) return false;
    const rows = SB.map(c => {
      const pr = c.cells.policy_rate, cp = c.cells.cpi_yoy;
      if (!pr || !cp || pr.value == null || cp.value == null) return null;
      return { id: c.country, name: SHORT[c.label] || c.label, full: c.label, pol: pr.value, cpi: cp.value, per: cp.period, rr: pr.value - cp.value };
    }).filter(Boolean);
    if (rows.length < 3) return false;
    const v = rows.slice().sort((a, b) => b.rr - a.rr), hi = v[0], lo = v[v.length - 1], below = v.filter(r => r.rr < 0).length;
    const gap = r => r.rr >= 0 ? `${num(r.rr, 1)} points above inflation` : `${num(-r.rr, 1)} points below it`;
    const inName = n => n === 'Euro area' ? 'the euro area' : /^United /.test(n) ? 'the ' + n : n;
    const F = figure(grid, {
      span: 'c5', title: `Policy is tightest in ${inName(hi.full)}, ${gap(hi)}, and loosest in ${inName(lo.full)}, ${lo.rr >= 0 ? num(lo.rr, 1) + ' points above' : gap(lo)}` + (below ? `; rates sit below inflation in ${word(below)} of the ${word(rows.length)}` : ''),
      sub: 'Each economy’s policy rate less its latest year-on-year consumer price inflation: a rough gauge of how tight policy is. Above zero, the central bank is holding rates above inflation. Headline inflation as published (euro area: HICP), so a one-off swing in food or energy prices moves it. Hover a bar for the inflation month.',
      source: 'Central banks; national statistics offices via FRED, OECD and Eurostat',
      csv: () => csv('real-policy-rates', ['economy', 'policy_rate', 'cpi_yoy', 'cpi_month', 'real_rate'], rows.map(r => [r.full, r.pol, r.cpi, r.per, Math.round(r.rr * 100) / 100])),
    });
    bars(F.plot, {}).update(rows.map(r => ({ id: r.id, name: r.name, value: r.rr, label: signed(r.rr, 1) + ' pts', color: 'var(--s1)',
      tip: `<b>${esc(r.full)}</b>` + kv('Policy rate', p2(r.pol)) + kv(`Inflation, ${monthName(ym(r.per))}`, p1(r.cpi)) + kv('Real policy rate', signed(r.rr, 2) + ' pts') })));
    return true;
  }

  // Each bank's policy rate since 2015, weekly, in the colours the table uses.
  function policyPaths(grid, banks, cutover) {
    const ser = banks.filter(b => b.path).map(b => ({ id: b.id, name: b.short, short: b.short, ...decode(b.path), color: b.color }));
    if (ser.length < 2) return;
    const tEnd = Math.max(...ser.map(lastT));
    // China's rate changed measure on the cutover date, so a year-on-year change across it is not comparable.
    const cutT = cutover ? P(cutover) : null;
    const ch = ser.map(r => {
      const i = atOrBefore(r.t, tEnd - 365 * DAY);
      if (i < 0 || (r.id === 'pboc' && cutT && r.t[i] < cutT)) return null;
      return { r, d: Math.round((last(r) - r.v[i]) * 100) };
    }).filter(Boolean);
    const up = ch.filter(x => x.d > 0).sort((a, b) => b.d - a.d), dn = ch.filter(x => x.d < 0).sort((a, b) => a.d - b.d), held = ch.filter(x => x.d === 0);
    const who = xs => xs.length > 4 ? `${word(xs.length)} of the ${word(ch.length)}` : list(xs.map(x => 'the ' + x.r.name));
    const verb = (xs, v) => `${xs.length === 1 ? 'has' : 'have'} ${v}`;
    const level = held.length ? `; ${who(held)} ${held.length === 1 ? 'is' : 'are'} where ${held.length === 1 ? 'it was' : 'they were'} a year ago` : '';
    let title;
    if (!up.length && !dn.length) title = `None of the ${word(ch.length)} central banks has moved rates in the past year`;
    else if (up.length && !dn.length) title = `${cap(who(up))} ${verb(up, 'raised rates')} over the past year, the ${up[0].r.name} most, by ${up[0].d} bp` + level;
    else if (dn.length && !up.length) title = `${cap(who(dn))} ${verb(dn, 'cut rates')} over the past year, the ${dn[0].r.name} most, by ${-dn[0].d} bp` + level;
    else title = `Over the past year ${who(up)} ${verb(up, 'raised rates')} and ${who(dn)} ${verb(dn, 'cut')}`;
    // China changed its policy rate's tenor; mark the switch so its step down does not read as a cut.
    const events = [];
    const cn = ser.find(r => r.id === 'pboc'), cut = cutover ? P(cutover) : null;
    let switched = false;
    if (cn && cut) {
      const i = atOrBefore(cn.t, cut - DAY), j = cn.t.findIndex(t => t >= cut);
      if (i >= 0 && j > i && cn.v[j] !== cn.v[i]) { switched = true; events.push({ t: cn.t[j], v: cn.v[j], label: 'PBoC switches tenor', short: 'PBoC tenor' }); }
    }
    lineFig(grid, {
      span: 'c6', title,
      sub: 'Each central bank’s policy rate since 2015, weekly, from its official daily series with its latest announcement applied. The Fed line is the top of its target range; the ECB’s is the deposit rate. The Bank of Japan’s series starts in September 2016, China’s in 2019 and the RBI’s with the archive in October 2016.'
        + (switched ? ` China’s rate is the 7-day reverse repo until ${longDate(cut)} and the overnight reverse repo after it; the ring marks the switch, which was a change of measure, not a cut.` : ''),
      source: 'FRED; ECB; Bank of England; BIS; People’s Bank of China; RBI Sentinel', file: 'policy-rates', tipDate: fmtDay,
      ranges: [['3Y', '3Y'], ['5Y', '5Y'], ['MAX', 'Since 2015']], sortTip: true,
      panels: [{ fmt: p2, yfmt: v => v + '%', base: 0, events, series: ser }],
    });
  }

  /* ── The world economy ───────────────────────────── */
  const SHORT = { 'United States': 'US', 'United Kingdom': 'UK', 'South Korea': 'Korea', 'Korea': 'Korea', 'South Africa': 'S. Africa' };
  const SB_COLS = [['mfg_pmi', 'PMI', v => num(v, 1)], ['cpi_yoy', 'Inflation', p1], ['unemployment', 'Jobless', p1],
    ['ten_year', '10-year', p2], ['policy_rate', 'Policy', p2], ['fx_ytd', 'FX, YTD', v => pct(v, 1)]];
  function worldEconomy() {
    const grid = section('world', 'The world economy', '', '');
    const SB = W.scoreboard;
    if (SB) {
      const hiInf = SB.filter(c => c.cells.cpi_yoy && c.cells.cpi_yoy.value != null).sort((a, b) => b.cells.cpi_yoy.value - a.cells.cpi_yoy.value);
      const F = figure(grid, {
        span: 'c7', title: hiInf.length ? `${hiInf[0].label} has the highest inflation of the six, ${p1(hiInf[0].cells.cpi_yoy.value)}; ${hiInf[hiInf.length - 1].label} the lowest, ${p1(hiInf[hiInf.length - 1].cells.cpi_yoy.value)}` : 'Six economies at a glance',
        sub: 'The latest reading for each economy, with the change from the previous month below it. PMI: manufacturing purchasing managers’ index (50 divides growth from contraction). Jobless: unemployment rate. FX: the currency against the dollar this year; for the US, the dollar index. Euro-area 10-year is the German Bund. Hover a cell for its date and source.',
        source: 'FRED, OECD, Eurostat, national statistics offices, central banks, Yahoo Finance; PMIs entered by hand',
        csv: () => csv('six-economies', ['economy', ...SB_COLS.map(c => c[0]), ...SB_COLS.map(c => c[0] + '_period')], SB.map(c => [c.label, ...SB_COLS.map(([k]) => c.cells[k] ? c.cells[k].value : ''), ...SB_COLS.map(([k]) => c.cells[k] ? c.cells[k].period : '')])),
      });
      F.controls.remove();
      const wrap = h('div', { class: 'mxwrap' }, F.plot);
      const t = h('table', { class: 'sb' }, wrap);
      t.innerHTML = `<thead><tr><th>Economy</th>${SB_COLS.map(c => `<th>${c[1]}</th>`).join('')}</tr></thead>`;
      h('tbody', {}, t).innerHTML = SB.map(c => `<tr><td class="nm">${esc(c.label)}</td>` + SB_COLS.map(([k, , f]) => {
        const x = c.cells[k];
        if (!x || x.value == null || x.status === 'missing') return '<td class="na">–</td>';
        const val = x.display ? esc(x.display) + '%' : f(x.value);
        const ch = x.change != null && k !== 'fx_ytd' ? `<small class="${x.change > 0 ? 'u' : x.change < 0 ? 'd' : ''}">${x.change > 0 ? '▲' : x.change < 0 ? '▼' : ''} ${k === 'ten_year' ? bp(x.change * 100) : signed(x.change, k === 'mfg_pmi' ? 1 : 2)}</small>` : '';
        return `<td title="${esc(String(x.period || ''))} · ${esc(x.source || '')}"><b>${val}</b>${ch}${x.label && x.label !== 'vs USD' ? `<small>${esc(x.label)}</small>` : ''}</td>`;
      }).join('') + '</tr>').join('');
    }
    const CL = W.oecd_cli;
    if (CL && CL.rows.length) {
      const PH = { Expansion: '--s3', Recovery: '--s1', Downturn: '--s2', Slowdown: '--s4' };
      const counts = Object.keys(PH).map(p => [p, CL.rows.filter(r => r.phase === p).length]);
      const per = CL.rows.map(r => r.period).sort().pop();
      const above = CL.rows.filter(r => r.level >= 100).length;
      const F = figure(grid, {
        span: 'c5', title: `${cap(word(above))} of ${CL.rows.length} major economies have leading indicators above trend; ${counts.filter(c => c[1]).map(([p, n]) => `${n} in ${p.toLowerCase()}`).join(', ')}`,
        sub: 'OECD composite leading indicators, amplitude adjusted: 100 is the long-term trend. The phase combines the level with its direction over three months: expansion (above trend, rising), downturn (above, falling), slowdown (below, falling), recovery (below, rising).',
        source: `OECD composite leading indicators · ${monthName(ym(per))}`,
        csv: () => csv('oecd-cli', ['economy', 'level', 'phase', 'month'], CL.rows.map(r => [r.name, r.level, r.phase, r.period])),
      });
      keyRow(F.controls, Object.entries(PH).map(([p, c]) => [p, c]));
      bars(F.plot, { marks: [{ v: 0, label: '100 = trend' }] }).update(CL.rows.map(r => {
        const s_ = fromMonths(r.s);
        return { id: r.code, name: SHORT[r.name] || r.name, note: r.phase, value: r.level - 100, label: num(r.level, 1), color: `var(${PH[r.phase]})`,
          tip: `<b>${esc(r.name)}</b>` + kv(monthName(ym(r.period)), num(r.level, 2)) + kv('Phase', r.phase) + (s_.v.length > 3 ? kv('Three months earlier', num(s_.v[s_.v.length - 4], 2)) : '') };
      }));
    }
    if (W.inflation_breadth) inflationBreadth(grid, W.inflation_breadth);
    const B = W.inflation_breadth && W.inflation_breadth.breadth;
    grid.note(B ? `<b>Inflation rose in ${B.rising} of ${B.matched} economies</b> over the three months to ${monthName(ym(B.month))}, and eased in ${B.easing}.` : '');
    grid.summary(B ? `Inflation up in ${B.rising} of ${B.matched} economies` : 'Six economies');
  }

  function inflationBreadth(grid, IB) {
    const B = IB.breadth;
    const rows = IB.rows.filter(r => !r.aggregate).map(r => {
      const n = r.m.length - 1, mBack = (() => { const t = ym2t(r.m[n]); const d = new Date(t); return iso(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() - 3, 1)).slice(0, 7); })();
      const j = r.m.indexOf(mBack), chg = j >= 0 ? r.v[n] - r.v[j] : null;
      return { ...r, latest: r.v[n], month: r.m[n], chg, t: r.m.map(ym2t) };
    });
    const F = figure(grid, {
      span: 'c12', title: `Inflation rose in ${B.rising} of ${B.matched} economies over the three months to ${monthName(ym(B.month))}; it eased in ${B.easing}`,
      sub: `Consumer price inflation, % from a year earlier, in each economy the OECD publishes, since ${monthName(ym(IB.rows[0].m[0]))}. The arrow compares the latest month with three months earlier; within ±0.05 points is little changed. Sort the cards below.`,
      source: 'OECD consumer prices (national CPI, published year-on-year rates)',
      csv: () => csv('global-inflation', ['economy', 'month', 'yoy_pct'], rows.flatMap(r => r.m.map((m, i) => [r.label, m, r.v[i]]))),
    });
    const grid_ = h('div', { class: 'sm' }, F.plot);
    const draw = k => {
      const sorted = rows.slice().sort(k === 'hi' ? (a, b) => b.latest - a.latest : k === 'up' ? (a, b) => (b.chg ?? -99) - (a.chg ?? -99) : (a, b) => a.label.localeCompare(b.label));
      grid_.innerHTML = '';
      for (const r of sorted) {
        const card = h('div', { class: 'smc', tabindex: 0, title: `${r.label}: ${p1(r.latest)} in ${monthName(ym(r.month))}${r.chg != null ? `, ${signed(r.chg, 1)} points on three months earlier` : ''}` }, grid_);
        const dir = r.chg == null ? '' : r.chg > 0.05 ? 'u' : r.chg < -0.05 ? 'd' : 'f';
        card.innerHTML = `<div class="smh"><span>${esc(r.label)}</span><b>${num(r.latest, 1)}%</b></div><svg aria-hidden="true"></svg><div class="smf"><span>${MON[+r.month.slice(5) - 1]} ${r.month.slice(2, 4)}</span><span class="${dir}">${dir === 'u' ? '▲' : dir === 'd' ? '▼' : dir === 'f' ? '■' : ''} ${r.chg == null ? '' : signed(r.chg, 1)}</span></div>`;
        spark(card.querySelector('svg'), r.t, r.v, { w: 140, h: 34, color: '--s1', base: 2, width: 2 });
      }
    };
    segmented(F.controls, [['hi', 'Highest'], ['up', 'Biggest rise'], ['az', 'A–Z']], 'hi', draw, 'Sort');
    draw('hi');
  }

  /* ── The US economy ──────────────────────────────── */
  function usEconomy() {
    const grid = section('us-economy', 'The US economy', '', '');
    const UI = W.us_inflation;
    let note = '';
    if (UI) {
      const n = UI.months.length - 1;
      const lastH = (() => { for (let i = n; i >= 0; i--) if (UI.headline[i] != null) return i; return n; })();
      const k = UI.order.slice().sort((a, b) => (UI.parts[b][lastH] ?? -9) - (UI.parts[a][lastH] ?? -9))[0];
      const gaps = UI.months.filter((m, i) => UI.headline[i] == null && i < n).map(m => monthName(ym(m)));
      const COL = { shelter: '--s1', services_ex_shelter: '--s5', core_goods: '--s6', food: '--s3', energy: '--s2' };
      colFig(grid, {
        title: `${UI.names[k]} added ${num(UI.parts[k][lastH], 1)} points to US inflation of ${p1(UI.headline[lastH])} in ${monthName(ym(UI.months[lastH]))}`,
        sub: `Each CPI category’s contribution to 12-month inflation, percentage points, not seasonally adjusted: its price change times its share of the basket. Dots: headline CPI; line: core PCE, the Fed’s gauge. The dashed line is the Fed’s 2% target.${gaps.length ? ` No CPI was published for ${list(gaps)}.` : ''}`,
        source: 'BLS (CPI and relative importance weights), BEA (core PCE), via FRED',
        cats: UI.months.map(m => ({ label: m.slice(5) === '01' ? m.slice(0, 4) : MON[+m.slice(5) - 1], tip: monthName(ym(m)) })),
        series: UI.order.map(k2 => ({ name: UI.names[k2], color: COL[k2], v: UI.parts[k2] })),
        overlay: [{ name: 'Headline CPI', color: '--ink', v: UI.headline }, { name: 'Core PCE', color: '--s4', kind: 'line', v: UI.core_pce }],
        thresholds: [{ v: 2, label: '2% target' }], fmt: v => num(v, 2), yfmt: v => v + '%',
        csv: () => csv('us-cpi-contributions', ['month', ...UI.order.map(k2 => UI.names[k2]), 'headline_cpi', 'core_pce'], UI.months.map((m, i) => [m, ...UI.order.map(k2 => UI.parts[k2][i]), UI.headline[i], UI.core_pce[i]])),
      });
      note = `<b>US consumer prices rose ${p1(UI.headline[lastH])} in the year to ${mName(ym2t(UI.months[lastH]))}</b>`;
    }
    const L = W.us_labour;
    if (L) {
      const u = dec(L.unemployment), c = dec(L.claims_4w), p = L.payrolls;
      lineFig(grid, {
        title: `US unemployment was ${p1(last(u))} in ${mName(lastT(u))}` + (p && ym2t(p.month) === lastT(u) ? `, when payrolls ${p.value >= 0 ? 'rose' : 'fell'} by ${num(Math.abs(p.value) * 1000, 0)}` : p ? `; payrolls ${p.value >= 0 ? 'rose' : 'fell'} by ${num(Math.abs(p.value) * 1000, 0)} in ${mName(ym2t(p.month))}` : ''),
        sub: 'The unemployment rate, and initial claims for jobless benefits as a four-week average, in thousands. Two panels on one time axis.',
        source: 'BLS; US Department of Labor; via FRED', file: 'us-labour', ranges: [['1Y', '1Y'], ['MAX', 'Max']],
        panels: [
          { label: 'Unemployment rate, %', fmt: p1, yfmt: v => num(v, 1), series: [{ id: 'u', name: 'Unemployment', short: 'Rate', t: u.t, v: u.v, color: '--s1' }] },
          { label: 'Initial claims, 4-week average, thousands', fmt: v => num(v, 0) + 'K', yfmt: v => num(v, 0), series: [{ id: 'c', name: 'Claims', t: c.t, v: c.v, color: '--s2' }] },
        ],
      });
      note += `${note ? ', and ' : ''}unemployment was ${p1(last(u))} in ${mName(lastT(u))}.`;
    }
    const CF = W.cfnai;
    if (CF) {
      const m = CF.monthly, a = CF.ma3, t = monthsT(m.m0, m.v.length);
      let li = a.v.length - 1; while (li > 0 && a.v[li] == null) li--;
      const x = a.v[li];
      colFig(grid, {
        title: `The Chicago Fed’s activity index averaged ${signed(x, 2)} over three months to ${mName(monthsT(a.m0, a.v.length)[li])}: growth ${x >= 0 ? 'at or above' : 'below'} trend`,
        sub: 'The Chicago Fed National Activity Index, a weighted average of 85 indicators: 0 is growth at its historical trend. Columns: each month; line: the published three-month average. A three-month average below −0.70 has historically signalled recession.',
        source: 'Federal Reserve Bank of Chicago, via FRED',
        cats: t.map(tt => ({ label: new Date(tt).getUTCMonth() === 0 ? String(new Date(tt).getUTCFullYear()) : MON[new Date(tt).getUTCMonth()], tip: fmtMonth(tt) })),
        series: [{ name: 'Monthly', v: m.v }], sign: ['--s1', '--s2'], signNames: ['Above trend', 'Below trend'], legendOverlay: true,
        overlay: [{ name: 'Three-month average', color: '--s4', kind: 'line', v: monthsT(a.m0, a.v.length).map((tt, i) => a.v[i]) }],
        thresholds: [{ v: -0.7, label: '−0.70 recession signal' }], fmt: v => signed(v, 2), yfmt: v => num(v, 1),
        csv: () => csv('cfnai', ['month', 'cfnai', 'cfnai_ma3'], t.map((tt, i) => [iso(tt).slice(0, 7), m.v[i], a.v[i]])),
      });
    }
    const BS = W.fed_balance_sheet;
    if (BS) {
      const a = dec(BS.assets), x = last(a), pk = Math.max(...a.v), pkT = a.t[a.v.indexOf(pk)];
      lineFig(grid, {
        title: `The Fed’s balance sheet is $${num(x, 2)} trillion, $${num(pk - x, 2)} trillion below its ${mYear(pkT)} peak`,
        sub: `Federal Reserve total assets, weekly. Shaded: quantitative easing (${mYear(P(BS.qe[0]))} to ${mYear(P(BS.qe[1]))}) and quantitative tightening (${mYear(P(BS.qt[0]))} to ${mYear(P(BS.qt[1]) - DAY)}).`,
        source: `Federal Reserve H.4.1, via FRED · ${fmtDate(lastT(a))}`, file: 'fed-balance-sheet', bands: [BS.qe, BS.qt],
        ranges: [['5Y', '5Y'], ['MAX', 'Max']],
        panels: [{ fmt: v => '$' + num(v, 2) + 'T', yfmt: v => '$' + v + 'T', series: [{ id: 'a', name: 'Total assets', short: 'Assets', t: a.t, v: a.v, color: '--s1' }] }],
      });
    }
    const BL = W.bank_liquidity;
    if (BL) {
      const ef = dec(BL.effr_avg), so = dec(BL.sofr_avg), ra = dec(BL.ratio), x = last(ra);
      lineFig(grid, {
        title: `Bank reserves equal ${p1(x)} of daily Fedwire payments, ${x >= 65 ? 'above' : 'below'} the 65% that Fed research links to scarcity`,
        sub: 'Are reserves becoming scarce? Reserves held at the Fed as a share of average daily Fedwire payments, monthly. The 65% line is a research estimate, not a fixed threshold.',
        source: `Federal Reserve (H.4.1 and Fedwire), via FRED · ${fmtMonth(lastT(ra))}`, file: 'us-reserves-to-payments', tipDate: fmtMonth,
        panels: [{ fmt: p1, yfmt: v => v + '%', thresholds: [{ v: 65, label: '65% research estimate', left: true }], series: [{ id: 'ra', name: 'Reserves', t: ra.t, v: ra.v, color: '--s3' }] }],
      });
      lineFig(grid, {
        title: `Overnight repo (SOFR) runs ${num(Math.abs(last(so)), 1)} bp ${last(so) >= 0 ? 'above' : 'below'} the rate the Fed pays on reserves; fed funds ${num(Math.abs(last(ef)), 1)} bp ${last(ef) >= 0 ? 'above' : 'below'}`,
        sub: 'Overnight borrowing rates minus interest on reserve balances (IORB), basis points, 20-business-day averages. Repo trading above IORB is a sign reserves are getting tight.',
        source: 'New York Fed (SOFR, EFFR); Federal Reserve (IORB); via FRED', file: 'us-overnight-funding', ranges: [['1Y', '1Y'], ['3Y', '3Y'], ['MAX', '5Y']],
        panels: [{ fmt: v => signed(v, 1) + ' bp', yfmt: v => num(v, 0), base: 0, series: [
          { id: 'sofr', name: 'SOFR', t: so.t, v: so.v, color: '--s4' }, { id: 'effr', name: 'EFFR', t: ef.t, v: ef.v, color: '--s1' }] }],
      });
    }
    grid.note(note);
    grid.summary(UI ? `US CPI ${num(UI.headline.filter(v => v != null).slice(-1)[0], 1)}%` : 'US economy');
  }

  function nfci(grid) {
    const NF = W.nfci; if (!NF) return;
    {
      const nf = dec(NF.NFCI), rk = dec(NF.Risk), cr = dec(NF.Credit), lv = dec(NF.Leverage), x = last(nf);
      return lineFig(grid, {
        span: 'c6', title: `US financial conditions are ${x < 0 ? 'looser' : 'tighter'} than average: the NFCI is ${signed(x, 2)}`,
        sub: 'The Chicago Fed National Financial Conditions Index, weekly: 0 is average, below zero is looser than average. The lower panel splits it into risk, credit and leverage.',
        source: `Federal Reserve Bank of Chicago · week to ${fmtDate(lastT(nf))}`, file: 'us-nfci', ranges: [['1Y', '1Y'], ['3Y', '3Y'], ['MAX', '5Y']], range: '3Y',
        panels: [
          { h: 1.2, label: 'NFCI', fmt: v => signed(v, 2), base: 0, yfmt: v => num(v, 1), series: [{ id: 'n', name: 'NFCI', t: nf.t, v: nf.v, color: '--s1' }] },
          { h: 1, label: 'Contributions', fmt: v => signed(v, 2), base: 0, yfmt: v => num(v, 1), series: [
            { id: 'r', name: 'Risk', t: rk.t, v: rk.v, color: '--s2' }, { id: 'c', name: 'Credit', t: cr.t, v: cr.v, color: '--s3' }, { id: 'l', name: 'Leverage', t: lv.t, v: lv.v, color: '--s4' }] },
        ],
      });
    }
  }

  /* ── Valuations and country risk ──────────────────── */
  function valuationsRisk() {
    const grid = section('country-risk', 'Country risk', '', '');
    const V = W.valuations;
    const CR = W.country_risk;
    if (CR) {
      const g = CR.g20.slice().sort((a, b) => b.erp - a.erp), none = g.filter(r => r.crp === 0).length;
      const F = figure(grid, {
        span: 'c4', title: `${g[0].name} carries the G20’s highest equity risk premium, ${p2(g[0].erp)}; ${word(none)} countries add no country premium`,
        sub: `Each country’s total equity risk premium: the mature-market premium of ${p2(CR.mature)} (the line) plus a country risk premium from its sovereign rating. The note gives the Moody’s rating.`,
        source: `Aswath Damodaran, NYU Stern · ${monthName(P(CR.date))} update`,
        csv: () => csv('g20-equity-risk-premiums', ['country', 'rating', 'total_erp', 'country_risk_premium', 'cds_based_crp'], CR.g20.map(r => [r.name, r.rating || '', r.erp, r.crp, r.crp_cds ?? ''])),
      });
      bars(F.plot, { marks: [{ v: CR.mature, label: `Mature ${p2(CR.mature)}` }] }).update(g.map(r => ({ id: r.name, name: r.name, note: r.rating, value: r.erp, label: p2(r.erp), color: 'var(--s4)',
        tip: `<b>${esc(r.name)}</b>` + kv('Total premium', p2(r.erp)) + kv('Mature market', p2(CR.mature)) + kv('Country premium', p2(r.crp)) + (r.rating ? kv('Moody’s rating', esc(r.rating)) : '') })));

      const gap = CR.g20.filter(r => r.crp_cds != null).map(r => ({ ...r, gap: r.crp_cds - r.crp })).sort((a, b) => b.gap - a.gap);
      const noCds = CR.g20.filter(r => r.crp_cds == null).map(r => r.name);
      const F2 = figure(grid, {
        span: 'c4', title: `Markets charge ${gap[0].name} ${num(gap[0].gap, 2)} points more than its rating implies; ${gap[gap.length - 1].name} ${num(Math.abs(gap[gap.length - 1].gap), 2)} points less`,
        sub: `The country risk premium priced by credit default swaps minus the one implied by the Moody’s rating, percentage points. Positive: markets see more risk than the rating agency.${noCds.length ? ` No CDS-based premium for ${list(noCds)}.` : ''}`,
        source: `Aswath Damodaran, NYU Stern · ${monthName(P(CR.date))} update`,
        csv: () => csv('ratings-vs-markets', ['country', 'rating_crp', 'cds_crp', 'gap'], gap.map(r => [r.name, r.crp, r.crp_cds, r.gap])),
      });
      bars(F2.plot, {}).update(gap.map(r => ({ id: r.name, name: r.name, note: r.rating, value: r.gap, label: signed(r.gap, 2), color: r.gap >= 0 ? 'var(--s4)' : 'var(--s3)',
        tip: `<b>${esc(r.name)}</b>` + kv('From CDS', p2(r.crp_cds)) + kv('From rating', p2(r.crp)) + kv('Gap', signed(r.gap, 2) + ' pp') })));
      regional(grid, CR);
    }
    const e = V && last(dec(V.erp));
    const top = CR && CR.g20.slice().sort((a, b) => b.erp - a.erp)[0];
    grid.note((V ? `<b>Investors are paid ${p2(e)} a year over Treasuries to own the S&P 500</b>, ${e < V.erp_avg ? 'less' : 'more'} than the ${p2(V.erp_avg)} average since 2008. ` : '')
      + (top ? `Among the G20, ${esc(top.name)} carries the highest equity risk premium, ${p2(top.erp)}.` : ''));
    grid.summary(V ? `S&P 500 risk premium ${p2(e)}` : 'Country risk');
  }

  function regional(grid, CR) {
    const regs = CR.regions.slice().sort((a, b) => a.now - b.now);
    const wid = regs.slice().sort((a, b) => (b.before - b.now) - (a.before - a.now))[0];
    const F = figure(grid, {
      span: 'c4', title: `${cap(theName(regs[regs.length - 1].name))} is the riskiest region, at ${p2(regs[regs.length - 1].now)}; ${theName(wid.name)}’s premium fell most over the year, ${num(wid.before - wid.now, 2)} points`,
      sub: `Each dot is a rated country’s total equity risk premium; the bar marks its region’s GDP-weighted average now, the hollow ring a year earlier (${monthName(P(CR.before_date))}). Premiums above ${CR.cap}% are drawn at the edge.`,
      source: `Aswath Damodaran, NYU Stern · ${monthName(P(CR.date))} update`,
      csv: () => csv('regional-equity-risk-premiums', ['region', 'average_now', 'average_year_ago', 'country', 'country_erp'], regs.flatMap(r => r.members.map(m => [r.name, r.now, r.before, m.name, m.erp]))),
    });
    const root = F.plot, svg = s('svg', { class: 'chart', role: 'img', 'aria-label': 'Equity risk premiums by region' }, root);
    const tip = h('div', { class: 'tip', 'aria-hidden': 'true' }, root);
    const draw = () => {
      const Wd = root.clientWidth; if (!Wd) return;
      const LW = Math.min(150, Wd * 0.34), R = 8, rowH = 34, T = 22, H = T + regs.length * rowH + 22;
      svg.setAttribute('viewBox', `0 0 ${Wd} ${H}`); svg.setAttribute('height', H); svg.textContent = '';
      const lo = Math.floor(Math.min(...regs.flatMap(r => r.members.map(m => m.erp))) - 0.5), hi = CR.cap;
      const x = v => LW + (Math.min(v, hi) - lo) / (hi - lo) * (Wd - LW - R);
      for (let v = Math.ceil(lo / 2) * 2; v <= hi; v += 2) {
        s('line', { x1: x(v), x2: x(v), y1: T - 6, y2: H - 20, style: 'stroke:var(--grid)' }, svg);
        s('text', { x: x(v), y: H - 4, class: 'tkx', 'text-anchor': 'middle' }, svg).textContent = v + '%';
      }
      regs.forEach((r, i) => {
        const yy = T + i * rowH + rowH / 2;
        s('text', { x: 0, y: yy + 4, class: 'rl' }, svg).textContent = r.name.replace('Central and South America', 'Latin America').replace('Australia & New Zealand', 'Australia and NZ');
        s('line', { x1: LW, x2: Wd - R, y1: yy, y2: yy, style: 'stroke:var(--grid)' }, svg);
        r.members.forEach((m, j) => {
          const c = s('circle', { cx: x(m.erp), cy: yy + ((j % 3) - 1) * 5, r: 3.6, style: 'fill:var(--s1);fill-opacity:.55;stroke:var(--paper)', 'stroke-width': 1 }, svg);
          c.addEventListener('pointerenter', () => { tip.innerHTML = `<b>${esc(m.name)}</b>` + kv('Equity risk premium', p2(m.erp)) + kv(r.name, `average ${p2(r.now)}`); placeTip(tip, root, x(m.erp), yy, Wd); });
          c.addEventListener('pointerleave', () => tip.classList.remove('on'));
        });
        if (r.before != null) s('circle', { cx: x(r.before), cy: yy, r: 6, fill: 'none', 'stroke-width': 1.8, style: 'stroke:var(--ink2)' }, svg);
        const bar = s('rect', { x: x(r.now) - 2, y: yy - 10, width: 4, height: 20, rx: 1.5, style: 'fill:var(--s4);stroke:var(--paper)', 'stroke-width': 1 }, svg);
        bar.addEventListener('pointerenter', () => { tip.innerHTML = `<b>${esc(r.name)}</b>` + kv('Average now', p2(r.now)) + (r.before != null ? kv('A year earlier', p2(r.before)) : '') + kv('Rated countries', String(r.members.length)); placeTip(tip, root, x(r.now), yy, Wd); });
        bar.addEventListener('pointerleave', () => tip.classList.remove('on'));
      });
    };
    keyRow(F.controls, [['Country', '--s1', 'dot'], ['Regional average now', '--s4', 'sq'], ['A year earlier', '--ink2', 'ring']]);
    new ResizeObserver(draw).observe(root);
  }

  return { europeSectors, cape, erp, realRates, policyPaths, globalYields, emBorrowing, ciss, cissDrivers, nfci, emDollar, supplyChain, worldEconomy, usEconomy, valuationsRisk };
})();
