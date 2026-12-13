/* Monetaria web edition: the Weekly page.
   Builds the lead, key figures and every section from weekly.json. Titles and
   notes that quote numbers are computed here from the same data the charts
   draw, so the words can never disagree with the figures. */
(() => {
  const { s, h, esc, signed, num, level, P, fmtDate, fmtDay, fmtMonth, iso, decode, atOrBefore, nearest, anchor, change,
    yScale, textWidth, segmented, placeTip, onView, animatePaths, line, bars, spark, csv, MON, DAY, reduce } = MC;

  const { MONTHS, word, cap, ofN, OfN, list, longDate, longDay, pct, bp, section, figure, chips, seriesCsv } = PG;
  const DATA = PG.data();
  const CONTENT = PG.content();
  // Charts run to the latest close (the page is rebuilt each weekday evening); the lead and
  // the edition's own text stay with the week to Friday.
  const WEEK_END = P(DATA.edition.week_to);
  const END = P(DATA.edition.as_of || DATA.edition.week_to);
  const DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  // "This week" only while the latest close is a Friday; midweek a week is the past seven days.
  const WK = new Date(END).getUTCDay() === 5 ? 'this week' : 'over the past week';

  /* Series store: G.group.id → decoded series */
  const G = {};
  for (const g of ['equities', 'commodities', 'fx', 'extra', 'real', 'credit', 'vol']) {
    if (DATA[g]) G[g] = Object.fromEntries(DATA[g].series.map(r => [r.id, decode(r)]));
  }
  const ratios = Object.fromEntries((DATA.ratios || []).map(r => [r.id, decode(r)]));
  const ref = ([g, id]) => G[g] && G[g][id];

  /* Words */
  const LOWER = new Set(['Gold', 'Silver', 'Oil', 'Copper', 'Bitcoin', 'Natural gas', 'Uranium', 'Agriculture', 'Broad Commodities', 'Energy', 'Financials', 'Technology']);
  const inText = n => LOWER.has(n) ? n.toLowerCase() : n;
  const short = l => l.replace(/\s*\(.*?\)\s*/g, ' ').trim();
  const a1 = v => Math.abs(v).toFixed(1);
  const a0 = v => Math.abs(Math.round(v));
  const PHRASE = { '1D': 'on the day', '1W': WK, '1M': 'over the past month', '3M': 'over three months', 'YTD': 'so far this year', '1Y': 'over the past year' };
  const PERIOD = { '3M': 'three months', '6M': 'six months', 'YTD': 'the year to date', '1Y': 'the past year', '2Y': 'two years', '3Y': 'three years', '5Y': 'five years', '10Y': 'ten years' };
  const HZ = [['1D', '1D'], ['1W', '1W'], ['1M', '1M'], ['3M', '3M'], ['YTD', 'YTD'], ['1Y', '1Y']];
  const kv = (k, v) => `<div class="r"><i></i><span>${esc(k)}</span><em>${v}</em></div>`;

  /* ── Lead ────────────────────────────────────────── */
  function lead() {
    const el = document.getElementById('lead');
    const fri = new Date(WEEK_END), now = new Date(END);
    document.getElementById('dl-left').textContent = `Week to ${DAYS[fri.getUTCDay()]} ${longDate(WEEK_END)}`
      + (END > WEEK_END ? ` · prices to ${DAYS[now.getUTCDay()]} ${longDate(END)}` : '');
    const sp = G.equities && G.equities.sp500, ten = G.real && G.real.nominal, hy = G.credit && G.credit.hy;
    const brent = G.commodities && G.commodities.brent, dxy = G.extra && G.extra.dxy;
    const parts = [];
    const cs = sp && change(sp, '1W', WEEK_END);
    if (cs) {
      const sig = DATA.signals.rows.find(r => r.name === 'S&P 500');
      const m = sig ? Math.abs(sig.multiple) : 0;
      parts.push(`The S&P 500 ${cs.pct >= 0 ? 'rose' : 'fell'} ${a1(cs.pct)}% in the week` + (m >= 1.2 ? `, ${m.toFixed(1)} times its typical weekly move.` : '.'));
    }
    const ct = ten && change(ten, '1W', WEEK_END), ch = hy && change(hy, '1W', WEEK_END);
    if (ct && ch) parts.push(`The 10-year Treasury yield ${ct.diff >= 0 ? 'rose' : 'fell'} ${a0(ct.diff * 100)} bp to ${ct.v1.toFixed(2)}%, and high-yield spreads ${ch.diff >= 0 ? 'widened' : 'narrowed'} ${a0(ch.diff)} bp to ${num(ch.v1)} bp.`);
    const cb = brent && change(brent, '1W', WEEK_END), cd = dxy && change(dxy, '1W', WEEK_END);
    if (cb && cd) parts.push(`Brent ${cb.pct >= 0 ? 'rose' : 'fell'} ${a1(cb.pct)}% and the dollar index ${cd.pct >= 0 ? 'rose' : 'fell'} ${a1(cd.pct)}%.`);
    const own = CONTENT.edition === DATA.edition.weekly;
    el.querySelector('h1').textContent = own && CONTENT.headline ? CONTENT.headline : 'The week in markets';
    el.querySelector('.standfirst').textContent = own && CONTENT.standfirst ? CONTENT.standfirst : parts.join(' ');
  }

  /* Key figures: value, weekly change, and a year of closes to scrub through. */
  function keyFigures() {
    const box = document.getElementById('kfigs');
    for (const f of DATA.figures) {
      const r = ref(f.ref); if (!r) continue;
      const c = change(r, '1W', END); if (!c) continue;
      const d = change(r, '1D', END);
      const dp = v => f.kind === 'pct' ? (Math.abs(v) >= 1000 ? 0 : 2) : 0;
      const val = v => f.kind === 'bp' ? v.toFixed(2) + '%' : f.kind === 'diff' ? num(v, 0) + ' bp' : (f.prefix || '') + num(v, dp(v));
      const chg = x => f.kind === 'pct' ? pct(x.pct) : bp(f.kind === 'bp' ? x.diff * 100 : x.diff);
      const dir = x => (f.kind === 'pct' ? x.pct : x.diff) >= 0 ? 'up' : 'dn';
      const i1 = atOrBefore(r.t, END), i0 = Math.max(0, atOrBefore(r.t, anchor(END, '1Y')));
      // A series that trails the latest close (FRED publishes a day later) says which day it is.
      PG.tile(box, { label: f.label, t: r.t.slice(i0, i1 + 1), v: r.v.slice(i0, i1 + 1), fmt: val,
        change: [...(d ? [PG.changeLine(dir(d), chg(d), d.t1 < END ? 'on ' + fmtDay(d.t1) : '1D')] : []),
          PG.changeLine(dir(c), chg(c), '1W')] });
    }
  }

  /* ── 01 The week ─────────────────────────────────── */
  const MX = DATA.matrix;
  const mrows = MX.groups.flatMap(g => g.rows.map(r => ({ ...r, gl: g.label, name: short(r.label), st: r.spark.t.map(P), sv: r.spark.v })));

  function theWeek() {
    const down = mrows.filter(r => r.returns['1W'] < 0).length;
    const y = mrows.filter(r => r.returns['1Y'] != null).sort((a, b) => b.returns['1Y'] - a.returns['1Y']);
    const best = y[0], worst = y[y.length - 1];
    const note = `<b>${cap(word(down))} of ${mrows.length} markets in the scoreboard fell ${WK}</b> in US-dollar terms. Over the past year ${esc(inText(best.name))} has ${best.returns['1Y'] >= 0 ? 'returned' : 'lost'} ${a0(best.returns['1Y'])}% and ${esc(inText(worst.name))} has ${worst.returns['1Y'] >= 0 ? 'returned' : 'lost'} ${a0(worst.returns['1Y'])}%.`;
    const grid = section('the-week', 'The week', note, `${cap(word(down))} of ${mrows.length} markets fell`);

    /* Figure: unusual moves, on the week (the edition's board) or on the latest day */
    const VIEW = { w: DATA.signals, ...(DATA.signals_day ? { d: DATA.signals_day } : {}) };
    const UNIT = { w: 'week', d: 'day' };
    let view = 'w';
    const S = () => VIEW[view];
    const rowsOf = () => S().rows.map(r => ({ ...r, name: short(r.name) }));
    const byMult = (a, b) => Math.abs(b.multiple) - Math.abs(a.multiple);
    const titleOf = () => {
      const top = rowsOf().sort(byMult), n = S().notable, u = UNIT[view];
      const notable = top.filter(r => Math.abs(r.multiple) >= n).length;
      return notable ? `${cap(word(notable))} ${notable === 1 ? 'market' : 'markets'} moved more than ${n} times ${notable === 1 ? 'its' : 'their'} typical ${u}`
        : `${list(top.slice(0, 3).map(r => r.name))} made the ${u}'s most unusual moves`;
    };
    const subOf = () => view === 'w'
      ? `Each move divided by that market's typical weekly move: the root mean square of its last ${DATA.signals.window_weeks} weekly moves. A long bar is a big week for that market, whatever its size in per cent.`
      : `Each market's latest session divided by its typical session: the root mean square of its last ${DATA.signals_day.window_sessions} daily moves, about three years. A long bar is a big day for that market, whatever its size in per cent.`;
    const sourceOf = () => view === 'w' ? `Yahoo Finance, FRED · week to ${fmtDate(WEEK_END)}` : `Yahoo Finance, FRED · latest session to ${fmtDate(P(DATA.signals_day.as_of))}`;
    const F = figure(grid, {
      span: 'c5', title: titleOf(), sub: subOf(), source: sourceOf(),
      csv: () => csv(view === 'w' ? 'unusual-moves' : 'unusual-moves-day', ['market', 'group', 'move', 'unit', 'typical', 'multiple', 'level', 'largest_since', 'last_price'],
        rowsOf().sort(byMult).map(r => [r.name, r.group, r.move, r.measure === 'bp' ? 'bp' : '%', r.typical, r.multiple, r.level, r.since, r.last_price || ''])),
    });
    const moveTxt = r => r.measure === 'bp' ? bp(r.move) : pct(r.move);
    const lvl = r => r.fmt === 'yield' ? r.level.toFixed(2) + '%' : r.fmt === 'spread' ? num(r.level * 100, 0) + ' bp'
      : r.fmt === 'fx4' ? r.level.toFixed(4) : r.fmt === 'fx2' ? r.level.toFixed(2) : level(r.level);
    const tipOf = r => {
      const u = UNIT[view], on = view === 'd' && r.last_price ? fmtDay(P(r.last_price)) : (view === 'w' ? 'This week' : 'On the day');
      return `<b>${esc(r.name)}</b>` + kv(on, moveTxt(r)) + kv(`Typical ${u}`, (r.measure === 'bp' ? num(r.typical, 1) + ' bp' : r.typical.toFixed(2) + '%'))
        + kv('Multiple', Math.abs(r.multiple).toFixed(2) + '×') + kv('Level', lvl(r))
        + (r.since ? `<div class="m">Largest ${r.move >= 0 ? 'rise' : 'fall'} since ${fmtDate(P(r.since))}</div>` : `<div class="m">Largest ${r.move >= 0 ? 'rise' : 'fall'} since ${fmtDate(P(r.history_from))}, the start of the data</div>`);
    };
    let grp = 'All', all = false;
    const notableMark = () => [{ v: 1, label: 'Typical' }, { v: S().notable, label: `${S().notable}×` }];
    const B = bars(F.plot, { marks: notableMark() });
    const inGroup = () => rowsOf().filter(r => grp === 'All' || r.group === grp);
    const render = () => {
      let rs = inGroup().sort(byMult);
      if (!all) rs = rs.slice(0, 10);
      B.update(rs.map(r => ({ id: r.id, name: r.name, value: Math.abs(r.multiple), sign: r.move, label: moveTxt(r), tip: tipOf(r) })));
      more.textContent = all ? 'Top 10' : `All ${inGroup().length}`;
      more.hidden = inGroup().length <= 10;
    };
    if (VIEW.d) segmented(F.controls, [['d', 'Day'], ['w', 'Week']], view, v => {
      view = v; F.title.textContent = titleOf(); F.sub.innerHTML = subOf(); F.src.innerHTML = sourceOf(); render();
    }, 'Period');
    const groups = ['All', ...new Set(DATA.signals.rows.map(r => r.group))];
    segmented(F.controls, groups.map(g => [g, g === 'All' ? 'All markets' : g]), 'All', g => { grp = g; render(); }, 'Asset class');
    const more = h('button', { class: 'chip', type: 'button' }, F.controls);
    more.addEventListener('click', () => { all = !all; render(); });
    render();

    /* Figure: a year of the markets you pick, indexed */
    const SLOTS = ['--s1', '--s2', '--s3', '--s4', '--s5', '--s6'];
    const chosen = new Map();
    const pickDefault = ['uso', 'spy', 'gld', 'bitcoin'].filter(id => mrows.some(r => r.id === id));
    const F2 = figure(grid, {
      span: 'c7', title: '',
      sub: `Weekly closes over 52 weeks, from ${fmtDate(mrows[0].st[0])}, each indexed to 100 at its first close, in US dollars. Pick markets in the table below to compare them here; up to six at once.`,
      source: `${esc([...new Set(mrows.map(r => r.source))].join(', '))} · total returns to ${fmtDate(P(MX.as_of))}`,
      csv: () => csv('52-weeks-indexed', ['market', 'date', 'index'], [...chosen.keys()].flatMap(id => { const r = mrows.find(x => x.id === id); return r.st.map((t, i) => [r.name, iso(t), r.sv[i]]); })),
    });
    const chipBox = h('div', { class: 'chips' }, F2.controls);
    const L = line(F2.plot, {
      panels: [], end: END, height: W => Math.round(Math.max(280, Math.min(430, W * 0.62))),
      endLabel: (r, v, f, small) => small ? pct(v - 100, 0) : `${r.name} ${pct(v - 100)}`,
      tipfmt: v => pct(v - 100), sortTip: true,
    });
    const syncChosen = () => {
      const ser = [...chosen].map(([id, color]) => { const r = mrows.find(x => x.id === id); return { id, name: r.name, t: r.st, v: r.sv, color, width: id === 'spy' ? 2.2 : 1.9 }; });
      L.set([{ series: ser, base: 100, yfmt: String, fmt: v => pct(v - 100) }]);
      chipBox.innerHTML = '';
      for (const r of ser) {
        const b = h('button', { class: 'chip', type: 'button', 'aria-label': `Remove ${r.name}` }, chipBox);
        b.innerHTML = `<i style="background:var(${r.color})"></i>${esc(r.name)}<span class="x" aria-hidden="true">×</span>`;
        b.addEventListener('click', () => toggleMarket(r.id));
      }
      const ch = ser.map(r => ({ name: r.name, c: r.v[r.v.length - 1] - 100 })).sort((a, b) => b.c - a.c);
      const ups = ch.filter(x => x.c >= 0), dns = ch.filter(x => x.c < 0);
      let t = 'Pick markets in the table below';
      if (ch.length) {
        t = ups.length ? `${cap(inText(ups[0].name))} is up ${a1(ups[0].c)}% over 52 weeks` : `${cap(inText(dns[dns.length - 1].name))} is down ${a1(dns[dns.length - 1].c)}% over 52 weeks`;
        if (ups.length && dns.length) t += `; ${list(dns.map(x => inText(x.name)))} ${dns.length > 1 ? 'are' : 'is'} down`;
        else if (!dns.length && ups.length > 1) t += `; ${list(ups.slice(1).map(x => inText(x.name)))} ${ups.length > 2 ? 'are' : 'is'} up too`;
      }
      F2.title.textContent = t;
      for (const tr of document.querySelectorAll('#scoreboard tr.m')) {
        const on = chosen.has(tr.dataset.id);
        tr.classList.toggle('sel', on);
        tr.querySelector('.mk i').style.background = on ? `var(${chosen.get(tr.dataset.id)})` : '';
        tr.setAttribute('aria-pressed', String(on));
      }
    };
    function toggleMarket(id) {
      if (chosen.has(id)) chosen.delete(id);
      else {
        // A market keeps its colour while it stays picked; a new one takes the first free slot.
        const free = SLOTS.find(c => ![...chosen.values()].includes(c));
        if (!free) { F2.controls.animate([{ transform: 'translateX(-4px)' }, { transform: 'translateX(4px)' }, { transform: 'none' }], { duration: 220 }); return; }
        chosen.set(id, free);
      }
      syncChosen();
    }

    /* Figure: the scoreboard */
    const HK = ['1D', '1W', '1M', '3M', 'YTD', '1Y', '3Y', '5Y'];
    const up = mrows.filter(r => r.trend_state === 'uptrend').length;
    const weekend = mrows.filter(r => P(r.latest_date) > END);
    const weekendNote = weekend.length ? ` ${esc(list(weekend.map(r => r.name)))} ${weekend.length > 1 ? 'trade' : 'trades'} every day, so ${weekend.length > 1 ? 'their' : 'its'} week runs to ${DAYS[new Date(P(weekend[0].latest_date)).getUTCDay()]} ${longDay(P(weekend[0].latest_date))}.` : '';
    const F3 = figure(grid, {
      span: 'c12', id: 'scoreboard-fig',
      title: `${cap(word(up))} of ${mrows.length} markets are in an uptrend`,
      sub: `Total returns in US dollars, from official total-return indices or dividend-adjusted ETFs. Shading grows with the size of the move, scaled to each column. Trend compares the last month-end with its 10-month average. Click a heading to rank by it, a row to chart it above.${weekendNote}`,
      source: `${esc([...new Set(mrows.map(r => r.source))].join(', '))} · to ${fmtDate(P(MX.as_of))}`,
      csv: () => csv('scoreboard', ['group', 'market', 'instrument', ...HK, 'off_high', 'trend'], mrows.map(r => [r.gl, r.label, r.instrument_or_index, ...HK.map(k => r.returns[k]), r.off_high, r.trend_state])),
    });
    const wrap = h('div', { class: 'mxwrap' }, F3.plot);
    const tbl = h('table', { class: 'mx', id: 'scoreboard' }, wrap);
    const cols = [{ k: 'name', lab: 'Market' }, { k: 'spark', lab: '52 weeks' }, ...HK.map(k => ({ k, lab: k })), { k: 'off', lab: 'Off high' }, { k: 'trend', lab: 'Trend' }];
    const thead = h('thead', {}, tbl), hr = h('tr', {}, thead);
    let sortK = null, sortDir = -1;
    for (const c of cols) {
      const th = h('th', { scope: 'col' }, hr);
      if (HK.includes(c.k) || c.k === 'off') {
        const b = h('button', { type: 'button' }, th, c.lab);
        b.addEventListener('click', () => {
          if (sortK !== c.k) { sortK = c.k; sortDir = -1; } else if (sortDir === -1) sortDir = 1; else sortK = null;
          drawTable();
        });
        th.dataset.k = c.k;
      } else th.textContent = c.lab;
    }
    const scale = {};
    for (const k of HK) {
      const a = mrows.map(r => Math.abs(r.returns[k])).filter(v => v != null && isFinite(v)).sort((x, y) => x - y);
      scale[k] = a[Math.floor(a.length * 0.8)] || 1;
    }
    const tbody = h('tbody', {}, tbl);
    function rowHtml(r) {
      const cells = HK.map(k => {
        const v = r.returns[k];
        if (v == null) return '<td class="h">–</td>';
        const a = Math.min(1, Math.abs(v) / scale[k]) * 30;
        return `<td class="h${sortK === k ? ' colsel' : ''}" style="--heat:color-mix(in srgb, var(${v >= 0 ? '--gain' : '--loss'}) ${a.toFixed(0)}%, transparent)"><span>${signed(v, 1)}</span></td>`;
      }).join('');
      const tr = r.trend_state === 'uptrend' ? '<b>Up</b>' : r.trend_state === 'downtrend' ? 'Down' : '–';
      return `<td><span class="mk"><i></i><span>${esc(r.name)}</span></span></td><td class="sp"><svg aria-hidden="true"></svg></td>${cells}`
        + `<td class="${sortK === 'off' ? 'colsel' : ''}">${r.off_high == null ? '–' : signed(r.off_high, 1)}</td><td class="tr" title="Last month-end against its 10-month average: ${signed(r.distance_from_sma_pct, 1)}%">${tr}</td>`;
    }
    function drawTable() {
      tbody.innerHTML = '';
      for (const th of hr.children) {
        if (th.dataset.k && th.dataset.k === sortK) th.setAttribute('aria-sort', sortDir < 0 ? 'descending' : 'ascending'); else th.removeAttribute('aria-sort');
      }
      const val = r => sortK === 'off' ? r.off_high : r.returns[sortK];
      const groupsOut = sortK ? [{ label: `Ranked by ${sortK === 'off' ? 'distance from high' : sortK}`, rows: mrows.filter(r => val(r) != null).sort((a, b) => sortDir * (val(a) - val(b))) }]
        : MX.groups.map(g => ({ label: g.label, rows: mrows.filter(r => r.gl === g.label) }));
      for (const g of groupsOut) {
        const gr = h('tr', { class: 'g' }, tbody); h('th', { colspan: cols.length, scope: 'rowgroup' }, gr, g.label);
        for (const r of g.rows) {
          const tr = h('tr', { class: 'm', tabindex: 0, role: 'button', 'data-id': r.id, title: r.instrument_or_index || '' }, tbody);
          tr.innerHTML = rowHtml(r);
          spark(tr.querySelector('svg'), r.st, r.sv, { base: 100, color: '--ink2' });
          const go = () => toggleMarket(r.id);
          tr.addEventListener('click', go);
          tr.addEventListener('keydown', ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); go(); } });
        }
      }
      syncChosen();
    }
    for (const id of pickDefault) chosen.set(id, SLOTS[chosen.size]);
    drawTable();
  }

  /* ── 02 Equities ──────────────────────────────────── */
  const EQ_COLORS = { sp500: '--s1', ftse100: '--s3', eurostoxx50: '--s4', nifty50: '--s2', nikkei225: '--s6', dow: '--x1', nasdaq: '--x5', shanghai: '--s5', hangseng: '--x2' };
  const EQ_DEFAULT_OFF = ['dow', 'nasdaq', 'shanghai', 'hangseng'];

  function rankedFigure(grid, o) {
    const rowsAt = hz => o.series.map(r => {
      const c = change(r, hz, END);
      if (!c) return { id: r.id, value: null };
      const value = o.value ? o.value(r, c) : c.pct;
      return {
        id: r.id, name: o.name ? o.name(r) : r.name, note: o.note ? o.note(r) : null, value, label: pct(value),
        tip: `<b>${esc(o.name ? o.name(r) : r.name)}</b>` + kv(fmtDate(c.t0), (o.lev || level)(c.v0)) + kv(fmtDate(c.t1), (o.lev || level)(c.v1)) + kv('Change', pct(value, 2)) + (o.tipNote ? `<div class="m">${o.tipNote}</div>` : ''),
      };
    });
    let hz = '1W';
    const F = figure(grid, {
      span: o.span, title: o.title(rowsAt(hz), hz), sub: o.sub, source: o.source,
      csv: () => csv(o.file, ['name', ...HZ.map(x => x[0])], o.series.map(r => [o.name ? o.name(r) : r.name, ...HZ.map(([k]) => { const c = rowsAt(k).find(x => x.id === r.id); return c && c.value != null ? c.value.toFixed(3) : ''; })])),
    });
    const B = bars(F.plot, {});
    segmented(F.controls, HZ, hz, k => { hz = k; B.update(rowsAt(hz)); F.title.textContent = o.title(rowsAt(hz), hz); }, 'Horizon');
    B.update(rowsAt(hz));
    return F;
  }

  function equities() {
    const eq = Object.values(G.equities || {});
    if (!eq.length) return;
    const w = eq.map(r => ({ r, c: change(r, '1W', END) })).filter(x => x.c).sort((a, b) => a.c.pct - b.c.pct);
    const nd = w.filter(x => x.c.pct < 0).length, lo = w[0], hi = w[w.length - 1];
    const note = `<b>${OfN(nd, w.length)} indices fell ${WK}.</b> ${esc(lo.r.name)} ${lo.c.pct < 0 ? 'fell' : 'rose'} most, ${pct(lo.c.pct)}; ${esc(hi.r.name)} ${hi.c.pct >= 0 ? 'rose' : 'fell'} ${a1(hi.c.pct)}%.`;
    const grid = section('equities', 'Equities', note, `${OfN(nd, w.length)} indices fell`);

    rankedFigure(grid, {
      span: 'c5', series: eq, file: 'equity-indices',
      title: (rows, hz) => {
        const ok = rows.filter(r => r.value != null), d = ok.filter(r => r.value < 0).length, u = ok.length - d;
        return d >= u ? `${OfN(d, ok.length)} markets fell ${PHRASE[hz]}` : `${OfN(u, ok.length)} markets rose ${PHRASE[hz]}`;
      },
      sub: 'Price change of each benchmark index in its own currency. Pick a horizon to re-rank.',
      source: `Yahoo Finance · to ${fmtDate(END)}`,
    });

    const period = k => PERIOD[k] || 'the full history';
    let F;
    const L = (() => {
      F = figure(grid, {
        span: 'c7', title: '',
        sub: 'Each index rebased to 100 at the start of the window, in local currency. Change the window and every line rebases. Switch markets on and off below.',
        source: `Yahoo Finance · to ${fmtDate(END)}`,
        csv: seriesCsv('equity-indices-daily', eq, 'close'),
      });
      const ranges = [['3M', '3M'], ['6M', '6M'], ['YTD', 'YTD'], ['1Y', '1Y'], ['3Y', '3Y']];
      const chart = line(F.plot, {
        end: END, range: '1Y', rebase: true, hidden: EQ_DEFAULT_OFF,
        panels: [{ series: eq.map(r => ({ ...r, color: EQ_COLORS[r.id] || '--x3', width: r.id === 'sp500' ? 2.3 : 1.8 })), base: 100, yfmt: String }],
        height: W => Math.round(Math.max(280, Math.min(440, W * 0.62))),
        endLabel: (r, v, f, small) => small ? pct(v - 100, 0) : `${r.name} ${pct(v - 100)}`,
        tipfmt: (v, raw) => `${pct(v - 100)} · ${level(raw)}`, sortTip: true,
      });
      const retitle = () => {
        const { tStart } = chart.visible();
        const off = new Set(hiddenNow);
        const ch = eq.filter(r => !off.has(r.id)).map(r => {
          const i0 = Math.max(0, atOrBefore(r.t, tStart)), i1 = atOrBefore(r.t, END);
          return { name: r.name, c: (r.v[i1] / r.v[i0] - 1) * 100 };
        }).sort((a, b) => b.c - a.c);
        if (!ch.length) { F.title.textContent = 'Switch a market on below'; return; }
        const b = ch[0], w_ = ch[ch.length - 1], p = period(chart.range);
        F.title.textContent = b.c >= 0
          ? `${b.name} leads over ${p}, up ${a1(b.c)}%` + (ch.length > 1 ? `; ${w_.name} ${w_.c >= 0 ? 'trails, up' : 'is down'} ${a1(w_.c)}%` : '')
          : `Every market shown is down over ${p}; ${b.name} least, ${pct(b.c)}`;
      };
      const hiddenNow = new Set(EQ_DEFAULT_OFF);
      segmented(F.controls, ranges, '1Y', k => { chart.setRange(k); retitle(); });
      chips(F.controls, eq.map(r => ({ id: r.id, name: r.name, color: EQ_COLORS[r.id] || '--x3', off: EQ_DEFAULT_OFF.includes(r.id) })), (id, on) => {
        if (on) hiddenNow.delete(id); else hiddenNow.add(id);
        chart.toggle(id, on); retitle();
      });
      retitle();
      return chart;
    })();

    // Breadth and risk appetite: two long ratios, each rebased to the window.
    const ratioFig = (r, o) => {
      if (!r) return;
      const Fr = figure(grid, { span: 'c6', title: '', sub: o.sub, source: o.source, csv: seriesCsv(r.id, [r], 'ratio') });
      const ch = line(Fr.plot, {
        end: END, range: 'MAX', rebase: true, bands: DATA.recessions,
        panels: [{ series: [{ ...r, name: o.short, color: o.color, width: 2 }], base: 100, yfmt: String }],
        height: W => Math.round(Math.max(250, Math.min(340, W * 0.6))),
        endLabel: (s_, v) => pct(v - 100), tipfmt: v => pct(v - 100) + ' since start',
      });
      const retitle = () => {
        const { tStart } = ch.visible();
        const i0 = Math.max(0, atOrBefore(r.t, tStart)), i1 = atOrBefore(r.t, END);
        const c = (r.v[i1] / r.v[i0] - 1) * 100;
        const when = ch.range === 'MAX' ? `since ${MONTHS[new Date(r.t[0]).getUTCMonth()]} ${new Date(r.t[0]).getUTCFullYear()}` : `over ${PERIOD[ch.range]}`;
        Fr.title.textContent = o.title(c, when);
      };
      segmented(Fr.controls, [['1Y', '1Y'], ['5Y', '5Y'], ['10Y', '10Y'], ['MAX', 'Max']], 'MAX', k => { ch.setRange(k); retitle(); });
      retitle();
    };
    ratioFig(ratios.breadth, {
      short: 'RSP ÷ SPY', color: '--s1',
      title: (c, when) => `Equal weight has ${c >= 0 ? 'gained' : 'lost'} ${a1(c)}% against cap weight ${when}`,
      sub: 'The equal-weight S&P 500 ETF (RSP) divided by the cap-weighted S&P 500 ETF (SPY), daily closes. A falling line means the largest companies are doing the lifting. Shaded: US recessions.',
      source: 'Yahoo Finance; recessions from NBER via FRED (USREC)',
    });
    ratioFig(ratios.beta, {
      short: 'SPHB ÷ SPLV', color: '--s2',
      title: (c, when) => `High beta has ${c >= 0 ? 'gained' : 'lost'} ${a1(c)}% against low volatility ${when}`,
      sub: 'The S&P 500 High Beta ETF (SPHB) divided by the S&P 500 Low Volatility ETF (SPLV), daily closes. A rising line means investors are paying up for risk. Shaded: US recessions.',
      source: 'Yahoo Finance; recessions from NBER via FRED (USREC)',
    });
    usSectors(grid);
    if (WORLD) { WORLD.europeSectors(grid); WORLD.cape(grid); WORLD.erp(grid); }
  }

  /* S&P 500 sectors: total return by horizon, against the index */
  function usSectors(grid) {
    const U = DATA.us_sectors; if (!U) return;
    const HZ = { d: ['Day', 'on the day'], w: ['Week', WK], m3: ['3 months', 'over three months'], ytd: ['Year to date', 'this year'], y: ['Past year', 'over the past year'] };
    const kv = (k, v) => `<div class="r"><i></i><span>${esc(k)}</span><em>${v}</em></div>`;
    const have = Object.keys(HZ).filter(k => U.bench[k] != null && U.rows.filter(r => r[k] != null).length >= 9);
    if (!have.length) return;
    let k = have.includes('w') ? 'w' : have[0];
    const rowsAt = k => U.rows.filter(r => r[k] != null).map(r => ({ id: r.ticker, name: r.name, value: r[k], label: pct(r[k], 1),
      tip: `<b>${esc(r.name)}</b><div class="m">${esc(r.ticker)}</div>` + have.map(j => kv(HZ[j][0], pct(r[j], 2))).join('') + kv('S&P 500, ' + HZ[k][0].toLowerCase(), pct(U.bench[k], 2)) }));
    const title = k => {
      const v = U.rows.filter(r => r[k] != null).sort((a, b) => b[k] - a[k]), hi = v[0], lo = v[v.length - 1];
      const beat = v.filter(r => r[k] > U.bench[k]).length;
      return `${hi.name} led US sectors ${HZ[k][1]}, ${pct(hi[k], 1)}; ${lo.name} trailed, ${pct(lo[k], 1)}. ${cap(word(beat))} of ${word(v.length)} beat the S&P 500`;
    };
    const cfg = { marks: [] };
    const setMark = k => { cfg.marks = [{ v: U.bench[k], label: `S&P 500 ${pct(U.bench[k], 1)}` }]; };
    const F = figure(grid, {
      span: 'c6', title: title(k),
      sub: 'Total return of the eleven S&P 500 sectors, dividends included, measured through the SPDR sector ETFs. The mark shows the S&P 500 itself (SPY), so bars to its right beat the index. Pick a horizon to re-rank.',
      source: `SPDR sector ETFs and SPY, via Yahoo Finance · to ${fmtDate(P(U.as_of))}`,
      csv: () => csv('us-sectors', ['sector', 'ticker', ...have.map(j => j + '_pct')], [['S&P 500', 'SPY', ...have.map(j => U.bench[j])], ...U.rows.map(r => [r.name, r.ticker, ...have.map(j => r[j])])]),
    });
    setMark(k);
    const B = bars(F.plot, cfg);
    if (have.length > 1) segmented(F.controls, have.map(j => [j, HZ[j][0]]), k, x => { k = x; setMark(k); B.update(rowsAt(k)); F.title.textContent = title(k); }, 'Horizon');
    B.update(rowsAt(k));
  }

  /* ── 03 Rates ─────────────────────────────────────── */
  function rates() {
    const C = DATA.curve;
    const T = C ? C.t.map(P) : [];
    const ix = k => C.tenors.indexOf(k);
    const iLast = C ? atOrBefore(T, END) : -1;
    const ten = G.real && G.real.nominal, ct = ten && change(ten, '1W', END);
    let note = '';
    if (C && ct) {
      const two = C.y[iLast][ix('2Y')], i1w = atOrBefore(T, anchor(T[iLast], '1W'));
      const d2 = (two - C.y[i1w][ix('2Y')]) * 100;
      const sl = Math.round((C.y[iLast][ix('10Y')] - two) * 100);
      note = `<b>The 10-year Treasury yield ${ct.diff >= 0 ? 'rose' : 'fell'} ${a0(ct.diff * 100)} bp ${WK} to ${ct.v1.toFixed(2)}%</b>, and the 2-year ${d2 >= 0 ? 'rose' : 'fell'} ${a0(d2)} bp to ${two.toFixed(2)}%. Ten-year yields are ${sl >= 0 ? sl + ' bp above' : a0(sl) + ' bp below'} two-year yields.`;
    }
    const grid = section('rates', 'Rates', note, ct ? `10-year yield ${bp(ct.diff * 100)} to ${ct.v1.toFixed(2)}%` : 'US Treasuries');

    if (C) curveFigure(grid, C, T, iLast);

    if (C) {
      const mk = (id, name, a, b, color) => ({ id, name, color, width: 2, t: T, v: C.y.map(r => Math.round((r[ix(a)] - r[ix(b)]) * 100)) });
      const sp = [mk('2s10s', '2s10s', '10Y', '2Y', '--s1'), mk('3m10y', '3m10y', '10Y', '3M', '--s2')];
      const last = r => r.v[atOrBefore(r.t, END)];
      const F = figure(grid, {
        span: 'c5',
        title: `Ten-year yields are ${last(sp[0]) >= 0 ? 'above' : 'below'} two-year yields by ${a0(last(sp[0]))} bp${last(sp[1]) < 0 ? ', and below three-month bills' : ''}`,
        sub: 'The 10-year yield minus the 2-year (2s10s) and the 3-month (3m10y). Below zero the curve is inverted, which has often come before US recessions.',
        source: 'FRED, US Treasury constant-maturity yields', csv: seriesCsv('curve-spreads', sp, 'bp'),
      });
      const ch = line(F.plot, {
        end: END, range: '3Y', panels: [{ series: sp, base: 0, yfmt: v => v + '', fmt: v => bp(v), label: 'Basis points' }],
        height: W => Math.round(Math.max(260, Math.min(380, W * 0.72))),
        endLabel: (r, v) => `${r.name} ${bp(v)}`, tipfmt: v => bp(v),
      });
      segmented(F.controls, [['6M', '6M'], ['1Y', '1Y'], ['3Y', '3Y']], '3Y', k => ch.setRange(k));
    }

    if (G.real) {
      const R = G.real;
      const ser = [
        { ...R.nominal, name: 'Nominal', color: '--s4' },
        { ...R.real, name: 'Real (TIPS)', short: 'Real', color: '--s1' },
        { ...R.breakeven, name: 'Breakeven inflation', short: 'Breakeven', color: '--s2' },
      ];
      const F = figure(grid, {
        span: 'c6', title: '',
        sub: 'The 10-year Treasury yield, the 10-year TIPS yield (the real yield) and the 10-year breakeven inflation rate, the gap between the two. Real yield plus breakeven roughly equals the nominal yield.',
        source: 'FRED: DGS10, DFII10, T10YIE', csv: seriesCsv('ten-year-split', ser, 'percent'),
      });
      const ch = line(F.plot, {
        end: END, range: '2Y', panels: [{ series: ser, yfmt: v => v.toFixed(1), fmt: v => v.toFixed(2) + '%', label: 'Per cent' }],
        height: W => Math.round(Math.max(280, Math.min(400, W * 0.66))),
        endLabel: (r, v, f, small) => `${small ? r.short || r.name : r.name} ${v.toFixed(2)}%`, tipfmt: v => v.toFixed(2) + '%',
      });
      const retitle = () => {
        const { tStart } = ch.visible();
        const d = k => { const r = R[k], i0 = Math.max(0, atOrBefore(r.t, tStart)), i1 = atOrBefore(r.t, END); return (r.v[i1] - r.v[i0]) * 100; };
        const n = d('nominal'), re = d('real'), be = d('breakeven'), p = PERIOD[ch.range];
        const driver = Math.abs(re) >= Math.abs(be) ? ['Real yields', re] : ['Inflation expectations', be];
        F.title.textContent = Math.sign(driver[1]) === Math.sign(n) && Math.abs(n) >= 5
          ? `${driver[0]} account for most of the 10-year yield's ${n >= 0 ? 'rise' : 'fall'} of ${a0(n)} bp over ${p}`
          : `The 10-year yield is ${bp(n)} over ${p}: real yields ${bp(re)}, breakevens ${bp(be)}`;
      };
      segmented(F.controls, [['6M', '6M'], ['1Y', '1Y'], ['2Y', '2Y'], ['5Y', '5Y']], '2Y', k => { ch.setRange(k); retitle(); });
      retitle();
    }
    if (WORLD) WORLD.globalYields(grid);
  }

  /* The Treasury curve against any date in the past three years. */
  function curveFigure(grid, C, T, iLast) {
    const n = C.tenors.length;
    const presets = [['1W', '1W'], ['4W', '4W'], ['3M', '3M'], ['6M', '6M'], ['1Y', '1Y'], ['2Y', '2Y'], ['3Y', '3Y']];
    let iCmp = Math.max(0, atOrBefore(T, anchor(T[iLast], '1Y')));
    const F = figure(grid, {
      span: 'c7', title: '',
      sub: 'Constant-maturity yields by tenor, now against an earlier date, with the change at each tenor below. Pick a preset or drag the slider to any day in the past three years.',
      source: `FRED, US Treasury constant-maturity yields · to ${fmtDate(T[iLast])}`,
      csv: () => csv('treasury-curve', ['tenor', fmtDate(T[iCmp]), fmtDate(T[iLast]), 'change_bp'], C.tenors.map((k, j) => [k, C.y[iCmp][j], C.y[iLast][j], Math.round((C.y[iLast][j] - C.y[iCmp][j]) * 100)])),
    });
    const root = F.plot;
    const svg = s('svg', { class: 'chart', role: 'img', tabindex: 0 }, root);
    const tip = h('div', { class: 'tip', 'aria-hidden': 'true' }, root);
    const seg = segmented(F.controls, presets, '1Y', k => { iCmp = Math.max(0, atOrBefore(T, anchor(T[iLast], k))); slider.value = iCmp; draw(true); }, 'Compare with');
    const lab = h('label', { class: 'ctl-label', style: 'display:flex;align-items:center;gap:8px;flex:1;min-width:200px' }, F.controls);
    lab.append('or');
    const slider = h('input', { type: 'range', min: 0, max: iLast - 1, value: iCmp, step: 1, style: 'flex:1;accent-color:var(--s1)', 'aria-label': 'Comparison date' }, lab);
    const out = h('output', { class: 'num', style: 'min-width:88px;color:var(--ink);font-weight:500' }, lab);
    slider.addEventListener('input', () => { iCmp = +slider.value; for (const b of seg.children) b.setAttribute('aria-pressed', 'false'); draw(false); });
    let seen = false, hover = null;

    function draw(animate) {
      const W = root.clientWidth; if (!W) return;
      out.textContent = fmtDate(T[iCmp]);
      const small = W < 560, H = Math.round(Math.max(330, Math.min(460, W * 0.68)));
      svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.setAttribute('height', H); svg.textContent = '';
      const a = C.y[iCmp], b = C.y[iLast];
      const labA = fmtDate(T[iCmp]), labB = fmtDate(T[iLast]);
      const R = small ? 8 : Math.max(textWidth(labA), textWidth(labB)) + 18, PW = W - R;
      const top = 40, barsH = small ? 78 : 92, gap = 46, bot = H - barsH - gap - 22;
      const x = j => 14 + j * (PW - 28) / (n - 1);
      const sc = yScale(Math.min(...a, ...b) - 0.1, Math.max(...a, ...b) + 0.1, 5);
      const y = v => bot - (v - sc.lo) / (sc.hi - sc.lo) * (bot - top);
      s('text', { x: 0, y: top - 24, class: 'pl' }, svg).textContent = 'Yield, %';
      for (const v of sc.ticks) {
        s('line', { x1: 0, x2: PW, y1: y(v), y2: y(v), style: 'stroke:var(--grid)' }, svg);
        s('text', { x: 0, y: y(v) - 5, class: 'tk' }, svg).textContent = v.toFixed(sc.step < 0.5 ? 2 : 1);
      }
      const band = s('rect', { y: top - 8, height: H - top - 6, width: 0, style: 'fill:var(--wash)' }, svg);
      const pathOf = arr => arr.map((v, j) => (j ? 'L' : 'M') + x(j).toFixed(1) + ',' + y(v).toFixed(1)).join('');
      const pa = s('path', { d: pathOf(a), fill: 'none', 'stroke-width': 2, 'stroke-linejoin': 'round', style: 'stroke:var(--s1)' }, svg);
      const pb = s('path', { d: pathOf(b), fill: 'none', 'stroke-width': 2.4, 'stroke-linejoin': 'round', style: 'stroke:var(--ink)' }, svg);
      for (let j = 0; j < n; j++) {
        s('circle', { cx: x(j), cy: y(a[j]), r: 3, style: 'fill:var(--s1);stroke:var(--paper)', 'stroke-width': 1.2 }, svg);
        s('circle', { cx: x(j), cy: y(b[j]), r: 3.4, style: 'fill:var(--ink);stroke:var(--paper)', 'stroke-width': 1.2 }, svg);
      }
      if (!small) {
        const ends = [{ yy: y(b[n - 1]), t: labB, c: '--ink' }, { yy: y(a[n - 1]), t: labA, c: '--s1' }].sort((p, q) => p.yy - q.yy);
        if (ends[1].yy - ends[0].yy < 17) ends[1].yy = ends[0].yy + 17;
        for (const e of ends) {
          s('rect', { x: PW + 6, y: e.yy - 1.5, width: 10, height: 3, rx: 1.5, style: `fill:var(${e.c})` }, svg);
          s('text', { x: PW + 20, y: e.yy + 4, class: 'el' }, svg).textContent = e.t;
        }
      }
      // Tenor axis between the two panels.
      const ya = bot + 22;
      for (let j = 0; j < n; j++) s('text', { x: x(j), y: ya, class: 'tkx', 'text-anchor': 'middle' }, svg).textContent = C.tenors[j];
      // Change at each tenor, in basis points.
      const dch = b.map((v, j) => Math.round((v - a[j]) * 100));
      const btop = ya + gap - 14, bbot = H - 8;
      const bs = yScale(Math.min(0, ...dch), Math.max(0, ...dch), 2);
      const yb = v => bbot - (v - bs.lo) / (bs.hi - bs.lo || 1) * (bbot - btop);
      s('text', { x: 0, y: btop - 12, class: 'pl' }, svg).textContent = `Change since ${small ? fmtDay(T[iCmp]) : labA}, bp`;
      s('line', { x1: 0, x2: PW, y1: yb(0), y2: yb(0), style: 'stroke:var(--ink2)' }, svg);
      const bw = Math.min(26, (PW - 28) / (n - 1) * 0.5);
      for (let j = 0; j < n; j++) {
        const v = dch[j], y0 = yb(Math.max(0, v)), y1 = yb(Math.min(0, v));
        const r = s('rect', { x: x(j) - bw / 2, y: y0, width: bw, height: Math.max(1, y1 - y0), rx: 2, style: `fill:var(${v >= 0 ? '--gain' : '--loss'})` }, svg);
        if (animate && !reduce) r.animate([{ transform: 'scaleY(0)' }, { transform: 'scaleY(1)' }], { duration: 600, easing: 'cubic-bezier(.2,.7,.2,1)', delay: j * 30 }), r.style.transformOrigin = `0 ${yb(0)}px`;
        s('text', { x: x(j), y: v >= 0 ? y0 - 5 : y1 + 13, class: 'tk', 'text-anchor': 'middle', style: 'fill:var(--ink2);font-weight:600' }, svg).textContent = signed(v, 0);
      }
      if (animate) animatePaths([pa, pb]);
      // Hover: the nearest tenor.
      const hit = s('rect', { x: 0, y: 0, width: PW, height: H, fill: 'transparent' }, svg);
      const show = j => {
        hover = j;
        band.setAttribute('x', x(j) - Math.max(bw, 16)); band.setAttribute('width', Math.max(bw, 16) * 2);
        tip.innerHTML = `<b>${C.tenors[j]} Treasury</b>` + `<div class="r"><i style="background:var(--ink)"></i><span>${labB}</span><em>${b[j].toFixed(2)}%</em></div>`
          + `<div class="r"><i style="background:var(--s1)"></i><span>${labA}</span><em>${a[j].toFixed(2)}%</em></div>` + kv('Change', bp(dch[j]));
        placeTip(tip, root, x(j), top, PW);
      };
      hit.addEventListener('pointermove', ev => { const r = svg.getBoundingClientRect(); const j = Math.round((ev.clientX - r.left - 14) / ((PW - 28) / (n - 1))); show(Math.min(n - 1, Math.max(0, j))); });
      hit.addEventListener('pointerleave', () => { band.setAttribute('width', 0); tip.classList.remove('on'); hover = null; });
      svg.onkeydown = ev => {
        if (!['ArrowLeft', 'ArrowRight', 'Escape'].includes(ev.key)) return;
        ev.preventDefault();
        if (ev.key === 'Escape') { band.setAttribute('width', 0); tip.classList.remove('on'); hover = null; return; }
        show(Math.min(n - 1, Math.max(0, (hover ?? (ev.key === 'ArrowLeft' ? n : -1)) + (ev.key === 'ArrowLeft' ? -1 : 1))));
      };
      const d2 = dch[C.tenors.indexOf('2Y')], d10 = dch[C.tenors.indexOf('10Y')];
      F.title.textContent = `Since ${longDate(T[iCmp])}, the 2-year yield has ${d2 >= 0 ? 'risen' : 'fallen'} ${a0(d2)} bp and the 10-year ${d10 >= 0 ? 'risen' : 'fallen'} ${a0(d10)} bp`;
      svg.setAttribute('aria-label', F.title.textContent);
    }
    new ResizeObserver(() => draw(false)).observe(root);
    onView(root, () => { seen = true; draw(true); });
  }

  /* ── 04 Credit ────────────────────────────────────── */
  function credit() {
    if (!G.credit) return;
    const hy = G.credit.hy, ig = G.credit.ig;
    const ch = change(hy, '1W', END), ci = change(ig, '1W', END);
    const i1 = atOrBefore(hy.t, END), cur = hy.v[i1];
    let j = i1 - 1; while (j >= 0 && hy.v[j] < cur) j--;
    const since = j >= 0 && END - hy.t[j] > 60 * DAY ? `the widest since ${fmtMonth(hy.t[j])}` : j < 0 ? 'the widest in the three years of data' : null;
    const note = `<b>High-yield spreads ${ch.diff >= 0 ? 'widened' : 'narrowed'} ${a0(ch.diff)} bp ${WK} to ${num(cur)} bp${since ? ', ' + since : ''}.</b> Investment-grade spreads ${ci.diff >= 0 ? 'widened' : 'narrowed'} ${a0(ci.diff)} bp to ${num(ci.v1)} bp.`;
    const grid = section('credit', 'Credit', note, `High yield ${bp(ch.diff)} to ${num(cur)} bp`);
    const st = DATA.credit.stress;
    const F = figure(grid, {
      span: 'c6',
      title: since ? `High-yield spreads are at ${since.replace('the ', 'their ')}` : `High-yield spreads ${ch.diff >= 0 ? 'widened' : 'narrowed'} ${a0(ch.diff)} bp ${WK}`,
      sub: `Option-adjusted spreads over Treasuries on the ICE BofA US high-yield and investment-grade indices. The dotted lines at ${st.hy} bp and ${st.ig} bp mark stress. Each ring marks the peak of a past shock. FRED keeps three years of these indices.`,
      source: `FRED, ICE BofA option-adjusted spreads · to ${fmtDate(hy.t[i1])}`,
      csv: seriesCsv('credit-spreads', [hy, ig], 'bp'),
    });
    const ev = DATA.credit.events.map(e => ({ ...e, short: e.label.split(' ').slice(0, 2).join(' ') }));
    const chart = line(F.plot, {
      end: END, range: '3Y',
      panels: [
        { h: 1.7, label: 'High yield, bp', series: [{ ...hy, color: '--s1', width: 1.8 }], yfmt: String, fmt: v => num(v) + ' bp', thresholds: [{ v: st.hy, label: `${st.hy} bp` }], events: ev },
        { h: 1, label: 'Investment grade, bp', series: [{ ...ig, color: '--s3', width: 1.8 }], yfmt: String, fmt: v => num(v) + ' bp', thresholds: [{ v: st.ig, label: `${st.ig} bp` }] },
      ],
      height: W => Math.round(Math.max(360, Math.min(460, W * 0.8))),
      endLabel: (r, v) => num(v) + ' bp',
    });
    segmented(F.controls, [['6M', '6M'], ['1Y', '1Y'], ['3Y', '3Y']], '3Y', k => chart.setRange(k));
    if (WORLD) WORLD.emBorrowing(grid);
  }

  /* ── 05 Volatility ────────────────────────────────── */
  function volatility() {
    if (!G.vol) return;
    const V = G.vol;
    const m3 = new Map(V.vix3m.t.map((t, i) => [t, V.vix3m.v[i]]));
    const common = V.vix.t.map((t, i) => [t, V.vix.v[i], m3.get(t)]).filter(r => r[2] != null && r[0] <= END);
    const [tl, vl, v3] = common[common.length - 1];
    const shade = [];
    let on = null, prev = null;
    for (const [t, a, b] of common) {
      if (a > b) { if (on == null) on = t - DAY / 2; prev = t; }
      else if (on != null) { shade.push([on, prev + DAY / 2]); on = null; }
    }
    if (on != null) shade.push([on, prev + DAY / 2]);
    const yearAgo = anchor(tl, '1Y');
    const daysInv = common.filter(r => r[0] > yearAgo && r[1] > r[2]).length;
    const move = V.move && V.move.v[atOrBefore(V.move.t, END)];
    const inverted = vl > v3;
    const note = `<b>The VIX closed at ${vl.toFixed(2)} on ${longDay(tl)}, ${inverted ? 'above' : 'below'} the 3-month VIX at ${v3.toFixed(2)}.</b> ${inverted ? 'Short-dated volatility above longer-dated is how markets price near-term stress.' : 'Longer-dated volatility above short-dated is the usual order.'} The VIX was above the 3-month measure on ${daysInv} trading days in the past year.` + (move ? ` Treasury volatility (MOVE) is ${move.toFixed(1)}.` : '');
    const grid = section('volatility', 'Volatility and financial stress', note, `VIX ${vl.toFixed(1)}, ${inverted ? 'above' : 'below'} 3-month VIX`);
    const F = figure(grid, {
      span: 'c6',
      title: inverted ? `The VIX is above the 3-month VIX: markets are pricing near-term stress` : `The VIX, at ${vl.toFixed(1)}, is below the 3-month VIX: the usual order`,
      sub: 'The VIX is the volatility options price into the S&P 500 over 30 days; the 3-month VIX, over three months; MOVE, the same for Treasuries. Shaded: days the VIX closed above the 3-month VIX.',
      source: 'Yahoo Finance (VIX, MOVE); FRED VXVCLS (3-month VIX)',
      csv: seriesCsv('volatility', Object.values(V), 'level'),
    });
    const chart = line(F.plot, {
      end: END, range: '1Y',
      panels: [
        { h: 1.6, label: 'S&P 500 implied volatility', series: [{ ...V.vix, short: 'VIX', color: '--s2' }, { ...V.vix3m, short: '3M', color: '--s1' }], yfmt: String, fmt: v => v.toFixed(2), shade },
        ...(V.move ? [{ h: 1, label: 'Treasury implied volatility (MOVE)', series: [{ ...V.move, color: '--s3', width: 1.8 }], yfmt: String, fmt: v => v.toFixed(1) }] : []),
      ],
      height: W => Math.round(Math.max(360, Math.min(460, W * 0.8))),
      endLabel: (r, v, f, small) => small ? `${r.short || ''} ${v.toFixed(1)}`.trim() : `${r.name} ${v.toFixed(1)}`,
    });
    segmented(F.controls, [['3M', '3M'], ['6M', '6M'], ['1Y', '1Y'], ['3Y', '3Y']], '1Y', k => chart.setRange(k));
    if (WORLD) { WORLD.nfci(grid); WORLD.ciss(grid); WORLD.cissDrivers(grid); }
  }

  /* ── 06 Commodities and currencies ────────────────── */
  const CM_NAME = { brent: 'Brent crude', wti: 'WTI crude', natgas: 'Natural gas', gold: 'Gold', silver: 'Silver', copper: 'Copper', uranium: 'Uranium' };
  function commoditiesFx() {
    const cm = Object.values(G.commodities || {}), fx = Object.values(G.fx || {});
    const strength = (r, c) => r.usd_base ? (c.v0 / c.v1 - 1) * 100 : c.pct;
    const wk = fx.map(r => { const c = change(r, '1W', END); return c && strength(r, c); }).filter(v => v != null);
    const weak = wk.filter(v => v < 0).length;
    const b = G.commodities.brent && change(G.commodities.brent, '1W', END), g = G.commodities.gold && change(G.commodities.gold, '1W', END);
    const d = G.extra.dxy && change(G.extra.dxy, '1W', END);
    const note = (b && g ? `<b>Brent ${b.pct >= 0 ? 'rose' : 'fell'} ${a1(b.pct)}% and gold ${g.pct >= 0 ? 'rose' : 'fell'} ${a1(g.pct)}% ${WK}.</b> ` : '')
      + (d ? `The dollar index ${d.pct >= 0 ? 'rose' : 'fell'} ${a1(d.pct)}%, and ${ofN(weak, wk.length)} currencies here weakened against it.` : '');
    const grid = section('commodities', 'Commodities and currencies', note, b ? `Brent ${pct(b.pct)}; dollar index ${d ? pct(d.pct) : ''}` : 'Commodities and currencies');

    rankedFigure(grid, {
      span: 'c6', series: cm, file: 'commodities', name: r => CM_NAME[r.id] || r.name,
      title: (rows, hz) => {
        const ok = rows.filter(r => r.value != null).sort((p, q) => q.value - p.value);
        if (!ok.length) return 'Commodities';
        const hi = ok[0], lo = ok[ok.length - 1];
        if (hi.value >= 0 && lo.value < 0) return `${cap(inText(hi.name))} rose most ${PHRASE[hz]}, ${pct(hi.value)}; ${inText(lo.name)} fell most, ${pct(lo.value)}`;
        return hi.value < 0 ? `Every commodity here fell ${PHRASE[hz]}` : `Every commodity here rose ${PHRASE[hz]}`;
      },
      sub: `Front-month futures in US dollars; uranium is the Sprott Physical Uranium Trust (SRUUF). A futures roll can add a jump on the roll date.`,
      source: `Yahoo Finance · to ${fmtDate(END)}`,
    });
    rankedFigure(grid, {
      span: 'c6', series: fx, file: 'currencies', name: r => r.name, note: r => r.code,
      value: strength, lev: v => v.toFixed(v >= 100 ? 1 : 4), tipNote: 'Levels are the market quote; the change is the currency against the dollar.',
      title: (rows, hz) => {
        const ok = rows.filter(r => r.value != null), w = ok.filter(r => r.value < 0).length;
        return w >= ok.length / 2 ? `${OfN(w, ok.length)} currencies weakened against the dollar ${PHRASE[hz]}` : `${OfN(ok.length - w, ok.length)} currencies strengthened against the dollar ${PHRASE[hz]}`;
      },
      sub: 'Each currency against the US dollar. Positive means the currency strengthened.',
      source: `Yahoo Finance · to ${fmtDate(END)}`,
    });
    if (WORLD) { WORLD.emDollar(grid); WORLD.supplyChain(grid); }
  }

  /* ── 07 Central banks ─────────────────────────────── */
  function centralBanks() {
    const banks = DATA.central_banks || [];
    const latest = banks.filter(b => b.last_move).sort((a, b) => b.last_move.date.localeCompare(a.last_move.date))[0];
    const RC = DATA.rate_cycle;
    const start = P(RC.start + '-01');
    const monthT = i => { const d = new Date(start); return Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + i, 1); };
    const through = P(RC.bis_through);
    const lastI = RC.hikes.length - 1;
    const partial = new Date(monthT(lastI + 1) - DAY).getTime() > through;
    const lastFull = partial ? lastI - 1 : lastI;
    let k = lastFull; while (k >= 0 && RC.hikes[k] > RC.cuts[k]) k--;
    const streak = lastFull - k;
    const moveTxt = m => `${m.bps > 0 ? 'raised' : 'cut'} rates ${Math.abs(m.bps)} bp on ${longDay(P(m.date))}`;
    const note = (latest ? `<b>The ${latest.short === 'Fed' ? 'Fed' : esc(latest.short)} ${moveTxt(latest.last_move)}${latest.display ? ', to ' + latest.display + '%' : ''}.</b> ` : '')
      + (streak >= 2 ? `Across the ${RC.banks} central banks the BIS tracks, more have raised rates than cut every month since ${MONTHS[new Date(monthT(k + 1)).getUTCMonth()]}.` : `In ${MONTHS[new Date(monthT(lastFull)).getUTCMonth()]}, ${RC.hikes[lastFull]} of the ${RC.banks} central banks the BIS tracks raised rates and ${RC.cuts[lastFull]} cut.`);
    const grid = section('central-banks', 'Central banks', note, latest ? `${latest.short} ${latest.last_move.bps > 0 ? '+' : '−'}${Math.abs(latest.last_move.bps)} bp on ${longDay(P(latest.last_move.date))}` : 'Policy rates');

    /* Policy rates now: level, twelve-month change, last and next decision, three-year path */
    const BANK_COLORS = { fed: '--s1', ecb: '--s2', boe: '--s3', boj: '--s4', pboc: '--s5', rbi: '--s6' };
    for (const b of banks) b.color = BANK_COLORS[b.id] || '--x1';
    const paths = Object.fromEntries(banks.filter(b => b.path).map(b => [b.id, decode(b.path)]));
    const cutT = DATA.pboc_cutover ? P(DATA.pboc_cutover) : null;
    const change12 = b => {
      const p = paths[b.id]; if (!p) return null;
      const i = atOrBefore(p.t, P(b.as_of) - 365 * DAY);
      if (i < 0 || (b.id === 'pboc' && cutT && p.t[i] < cutT)) return null;   // a change of measure, not a move
      return Math.round((b.rate - p.v[i]) * 100);
    };
    const yearTxt = t => new Date(t).getUTCFullYear() !== new Date(END).getUTCFullYear() ? ' ' + new Date(t).getUTCFullYear() : '';
    const F = figure(grid, {
      span: 'c7', title: latest ? `The ${latest.short} ${moveTxt(latest.last_move)}` : 'Policy rates',
      sub: 'Policy rates of the six central banks this site follows: the rate now, its change over twelve months, the last move and the next scheduled decision. The small lines trace each rate over three years, each on its own scale, in the colours of the policy-rate chart. The Fed’s 12-month change is measured on the top of its target range. China changed the tenor of its policy rate in November 2026, so its 12-month change is not comparable and is left blank.',
      source: 'Central bank announcements; FRED; Bank of England; BIS; RBI Sentinel',
      csv: () => csv('policy-rates', ['bank', 'rate', 'last_move_bp', 'last_move_date', 'next_decision'], banks.map(b => [b.name, b.display, b.last_move ? b.last_move.bps : '', b.last_move ? b.last_move.date : '', b.next || ''])),
    });
    F.controls.remove();
    const t = h('table', { class: 'cbt' }, h('div', { class: 'cbwrap' }, F.plot));
    t.innerHTML = '<thead><tr><th scope="col">Central bank</th><th scope="col" class="n">Rate</th><th scope="col" class="n c">12 months</th><th scope="col">Last move</th><th scope="col">Next decision</th><th scope="col" class="sp">3 years</th></tr></thead>';
    const tb = h('tbody', {}, t);
    for (const b of banks) {
      const tr = h('tr', {}, tb);
      const c12 = change12(b);
      const mv = b.last_move ? `<span class="tri ${b.last_move.bps > 0 ? 'up' : 'dn'}"></span>${b.last_move.bps > 0 ? '+' : '−'}${Math.abs(b.last_move.bps)} bp<em>${fmtDay(P(b.last_move.date))}${yearTxt(P(b.last_move.date))}</em>` : '<em>No move in the data</em>';
      const nx = b.id === 'pboc' ? 'No fixed schedule<em>Daily operations</em>' : b.next ? `${fmtDay(P(b.next))}${yearTxt(P(b.next))}` : '–';
      tr.innerHTML = `<th scope="row"><b>${esc(b.short)}</b><small>${esc(b.rate_label)}</small></th><td class="n r">${esc(b.display)}%</td>`
        + `<td class="n c">${c12 == null ? '–' : c12 === 0 ? 'Unchanged' : (c12 > 0 ? '+' : '−') + Math.abs(c12) + ' bp'}</td><td class="mv">${mv}</td><td class="nx">${nx}</td><td class="sp"></td>`;
      const p = paths[b.id];
      if (p) {
        const i0 = Math.max(0, atOrBefore(p.t, P(b.as_of) - 3 * 365 * DAY));
        const sv = s('svg', { 'aria-hidden': 'true' }, tr.lastChild);
        spark(sv, p.t.slice(i0), p.v.slice(i0), { w: 80, h: 26, color: b.color, width: 1.8 });
      }
    }
    if (!(WORLD && WORLD.realRates(grid))) F.f.classList.replace('c7', 'c12');
    if (WORLD) WORLD.policyPaths(grid, banks, DATA.pboc_cutover);

    /* The global rate cycle */
    const F2 = figure(grid, {
      span: 'c6', title: '',
      sub: `How many of the ${RC.banks} central banks in the BIS policy-rate data raised (up) or cut (down) rates each month. The GDP-weighted view sizes each move by the bank’s share of world GDP at purchasing-power parity, with moves capped at ${RC.weighted.cap_bp} bp a month.`,
      source: `BIS central bank policy rates, to ${fmtDate(through)}; IMF GDP weights (${RC.weighted.gdp_year})`,
      csv: () => csv('rate-cycle', ['month', 'hikes', 'cuts', 'reporting', 'hikes_bp_weighted', 'cuts_bp_weighted'], RC.hikes.map((x, i) => [iso(monthT(i)).slice(0, 7), x, RC.cuts[i], RC.reporting[i], RC.weighted.hikes_bp[i], RC.weighted.cuts_bp[i]])),
    });
    let mode = 'count', range = '10Y';
    const root = F2.plot, svg = s('svg', { class: 'chart', role: 'img', tabindex: 0 }, root);
    const tip = h('div', { class: 'tip', 'aria-hidden': 'true' }, root);
    const key = h('div', { class: 'chips', style: 'margin-left:auto;gap:14px;font-size:12.5px;color:var(--ink2)' });
    key.innerHTML = '<span><i style="display:inline-block;width:10px;height:10px;border-radius:2px;background:var(--s2);margin-right:6px"></i>Raised</span><span><i style="display:inline-block;width:10px;height:10px;border-radius:2px;background:var(--s1);margin-right:6px"></i>Cut</span>';
    segmented(F2.controls, [['count', 'Banks'], ['weighted', 'GDP-weighted bp']], mode, m => { mode = m; draw(true); }, 'Measure');
    segmented(F2.controls, [['3Y', '3Y'], ['10Y', '10Y'], ['MAX', 'Since 2000']], range, r => { range = r; draw(true); }, 'Range');
    F2.controls.appendChild(key);
    let hover = null;
    function draw(animate) {
      const W = root.clientWidth; if (!W) return;
      const H = Math.round(Math.max(280, Math.min(380, W * 0.55)));
      svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.setAttribute('height', H); svg.textContent = '';
      const up = mode === 'count' ? RC.hikes : RC.weighted.hikes_bp, dn = mode === 'count' ? RC.cuts : RC.weighted.cuts_bp;
      const i0 = range === 'MAX' ? 0 : Math.max(0, lastI - (range === '3Y' ? 36 : 120) + 1);
      const N = lastI - i0 + 1, T0 = 6, B = 26, GL = 26, PW = W - GL;
      const sc = yScale(-Math.max(...dn.slice(i0)), Math.max(...up.slice(i0)), 5);
      const y = v => T0 + (sc.hi - v) / (sc.hi - sc.lo) * (H - T0 - B);
      const cw = PW / N, bw = Math.max(1, cw - (cw > 6 ? 2 : cw > 3 ? 1 : 0));
      for (const v of sc.ticks) {
        s('line', { x1: GL, x2: W, y1: y(v), y2: y(v), style: v === 0 ? 'stroke:var(--ink2)' : 'stroke:var(--grid)' }, svg);
        s('text', { x: GL - 6, y: y(v) + 4, class: 'tk', 'text-anchor': 'end' }, svg).textContent = String(Math.abs(v));
      }
      const g = s('g', { transform: `translate(${GL},0)` }, svg);
      for (let i = i0; i <= lastI; i++) {
        const x = (i - i0) * cw;
        if (up[i] > 0) s('rect', { x, y: y(up[i]), width: bw, height: y(0) - y(up[i]), rx: bw > 6 ? 1.5 : 0, style: 'fill:var(--s2)' + (i === lastI && partial ? ';opacity:.45' : '') }, g);
        if (dn[i] > 0) s('rect', { x, y: y(0), width: bw, height: y(-dn[i]) - y(0), rx: bw > 6 ? 1.5 : 0, style: 'fill:var(--s1)' + (i === lastI && partial ? ';opacity:.45' : '') }, g);
      }
      if (animate && !reduce) { g.style.transformOrigin = `0 ${y(0)}px`; g.animate([{ transform: 'scaleY(0)' }, { transform: 'scaleY(1)' }], { duration: 650, easing: 'cubic-bezier(.2,.7,.2,1)' }); }
      const yb = H - B;
      const years = new Date(monthT(lastI)).getUTCFullYear() - new Date(monthT(i0)).getUTCFullYear();
      const stepY = years > 12 ? 5 : years > 5 ? 2 : 1;
      for (let i = i0; i <= lastI; i++) {
        const d = new Date(monthT(i));
        if (d.getUTCMonth() !== 0 || d.getUTCFullYear() % stepY) continue;
        const x = GL + (i - i0) * cw;
        s('line', { x1: x, x2: x, y1: yb, y2: yb + 4, style: 'stroke:var(--ink2)' }, svg);
        s('text', { x: x, y: yb + 18, class: 'tkx', 'text-anchor': i === i0 ? 'start' : 'middle' }, svg).textContent = d.getUTCFullYear();
      }
      s('line', { x1: GL, x2: W, y1: yb, y2: yb, style: 'stroke:var(--grid)' }, svg);
      const hl = s('rect', { y: T0, height: H - T0 - B, width: Math.max(cw, 3), style: 'fill:var(--ink);opacity:0', 'pointer-events': 'none' }, svg);
      const hit = s('rect', { x: GL, y: 0, width: PW, height: H, fill: 'transparent' }, svg);
      const show = i => {
        hover = i;
        hl.setAttribute('x', GL + (i - i0) * cw - Math.max(0, (3 - cw) / 2)); hl.style.opacity = 0.08;
        const fmtv = v => mode === 'count' ? String(v) : v.toFixed(1) + ' bp';
        tip.innerHTML = `<b>${fmtMonth(monthT(i))}${i === lastI && partial ? ` (to ${longDay(through)})` : ''}</b>`
          + `<div class="r"><i style="background:var(--s2)"></i><span>Raised</span><em>${fmtv(up[i])}</em></div><div class="r"><i style="background:var(--s1)"></i><span>Cut</span><em>${fmtv(dn[i])}</em></div>`
          + (mode === 'count' ? `<div class="m">${RC.reporting[i]} banks reporting</div>` : '<div class="m">GDP-weighted at PPP</div>');
        placeTip(tip, root, GL + (i - i0 + 0.5) * cw, T0 + 10, PW);
      };
      hit.addEventListener('pointermove', ev => { const r = svg.getBoundingClientRect(); show(Math.min(lastI, Math.max(i0, i0 + Math.floor((ev.clientX - r.left - GL) / cw)))); });
      hit.addEventListener('pointerleave', () => { hl.style.opacity = 0; tip.classList.remove('on'); hover = null; });
      svg.onkeydown = ev => {
        if (!['ArrowLeft', 'ArrowRight', 'Escape'].includes(ev.key)) return;
        ev.preventDefault();
        if (ev.key === 'Escape') { hl.style.opacity = 0; tip.classList.remove('on'); hover = null; return; }
        show(Math.min(lastI, Math.max(i0, (hover ?? lastI + 1) + (ev.key === 'ArrowLeft' ? -1 : 1))));
      };
      const hs = RC.hikes.slice(Math.max(0, lastFull - 5), lastFull + 1).reduce((a, b) => a + b, 0);
      const cs = RC.cuts.slice(Math.max(0, lastFull - 5), lastFull + 1).reduce((a, b) => a + b, 0);
      F2.title.textContent = streak >= 2 ? `More central banks have raised rates than cut every month since ${MONTHS[new Date(monthT(k + 1)).getUTCMonth()]} ${new Date(monthT(k + 1)).getUTCFullYear()}`
        : `${hs} rate rises and ${cs} cuts in the six months to ${MONTHS[new Date(monthT(lastFull)).getUTCMonth()]}`;
      svg.setAttribute('aria-label', F2.title.textContent);
    }
    new ResizeObserver(() => draw(false)).observe(root);
    onView(root, () => draw(true));
  }

  /* ── Notes on method ──────────────────────────────── */
  function method() {
    const items = [
      `The page is rebuilt every weekday evening, after the US close. Every market series stops at ${DAYS[new Date(END).getUTCDay()]} ${longDate(END)}, the latest close at the last rebuild; the lead and the unusual moves on the week stay with the week to Friday ${longDate(WEEK_END)}. A day's change compares the last close with the one before it, whatever the calendar gap. A weekly change compares the last close with the last close on or before the same day a week earlier; longer horizons use the same calendar anchors. FRED series end a day earlier, as published.`,
      'Equity indices are price indices in local currency. The scoreboard instead uses total returns in US dollars: ' + esc(MX.methodology.return_basis),
      `Unusual moves: each market's Friday-to-Friday move, divided by the root mean square of its previous ${DATA.signals.window_weeks} weekly moves` + (DATA.signals_day ? `; on the day, the latest session's move divided by the root mean square of its previous ${DATA.signals_day.window_sessions} daily moves.` : '.'),
      'Commodities are front-month futures, so the series jump when the contract rolls. Currencies are shown as each currency against the US dollar.',
      'Credit spreads are ICE BofA option-adjusted spreads, published on FRED with three years of history only.',
      `The rate cycle counts moves by the ${DATA.rate_cycle.banks} central banks in the BIS policy-rate data; the weighted view uses PPP GDP weights for ${DATA.rate_cycle.weighted.gdp_year} and caps each bank's move at ${DATA.rate_cycle.weighted.cap_bp} bp a month.`,
      ...(WORLD ? [
        'World figures come from the monthly World edition (' + esc(DATA.world.edition.month) + '): OECD, ECB, Chicago Fed, New York Fed, Federal Reserve, BLS, BEA, Robert Shiller and Aswath Damodaran. Monthly series stop at their latest release, so they can trail the week.',
        'Global inflation uses each economy’s published year-on-year CPI rate; breadth is an unweighted count of economies. US CPI contributions use not-seasonally-adjusted indices and the BLS relative-importance weights.',
        'Equity risk premiums are Damodaran’s: the S&P 500 implied premium monthly, and country premiums from his July update. The regional average is GDP-weighted.',
      ] : []),
      'No figure here is estimated or filled in. A series that fails to download is left out, and named below.',
    ];
    PG.notes(items, (DATA.problems || []).concat(WORLD ? DATA.world.problems || [] : []));
  }

  PG.theme();
  lead();
  keyFigures();
  theWeek();
  equities();
  rates();
  credit();
  volatility();
  commoditiesFx();
  centralBanks();
  if (WORLD) { WORLD.worldEconomy(); WORLD.usEconomy(); WORLD.valuationsRisk(); }
  method();
  PG.navigation();
})();
