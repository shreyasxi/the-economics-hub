/* Monetaria web edition: the Weekly page.
   Builds the lead, key figures and every section from weekly.json. Titles and
   notes that quote numbers are computed here from the same data the charts
   draw, so the words can never disagree with the figures. */
(() => {
  const { s, h, esc, signed, num, level, P, fmtDate, fmtDay, fmtMonth, iso, decode, atOrBefore, nearest, anchor, change,
    yScale, textWidth, segmented, placeTip, onView, animatePaths, line, curve, bars, columns, spark, csv, MON, DAY, reduce } = MC;

  const { MONTHS, word, cap, ofN, OfN, list, longDate, longDay, monthName, pct, bp, section, figure, chips, seriesCsv } = PG;
  const DATA = PG.data();
  const CONTENT = PG.content();     // the written headline and standfirst, when there is one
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
  const the = t => /^(S&P|Nasdaq|Russell|Dow)\b/.test(t) ? 'the ' + t : t;   // "the S&P 500" inside a sentence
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
    if (!CONTENT.standfirst) el.querySelector('.standfirst').textContent = parts.join(' ');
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
  const mrows = MX.groups.flatMap(g => g.rows.map(r => {
    const o = { ...r, gl: g.label, name: short(r.label), st: r.spark.t.map(P), sv: r.spark.v };
    if (r.hist) { const d = decode(r.hist); o.ht = d.t; o.hv = d.v; }   // weekly closes, ten years
    return o;
  }));
  // Every market has its longer weekly history, or none does: the figures then keep to 52 weeks.
  const HIST = mrows.every(r => r.ht);
  const MX_SOURCE = esc([...new Set(mrows.map(r => r.source))].join(', '));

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

    /* Figure: the markets you pick, indexed, over a window of up to five years */
    const SLOTS = ['--s1', '--s2', '--s3', '--s4', '--s5', '--s6'];
    const chosen = new Map();
    const pickDefault = ['uso', 'spy', 'gld', 'bitcoin'].filter(id => mrows.some(r => r.id === id));
    const closes = r => HIST ? { t: r.ht, v: r.hv } : { t: r.st, v: r.sv };
    const WINDOWS = HIST ? [['6M', '6M'], ['YTD', 'YTD'], ['1Y', '1Y'], ['3Y', '3Y'], ['5Y', '5Y']] : [['6M', '6M'], ['YTD', 'YTD'], ['1Y', '1Y']];
    // The change in the window on show: the last close against the last close on or before its start.
    const inWindow = r => {
      const c = closes(r), { tStart } = L.visible();
      const i0 = Math.max(0, atOrBefore(c.t, tStart)), i1 = atOrBefore(c.t, END);
      return { c, i0, i1, pct: (c.v[i1] / c.v[i0] - 1) * 100 };
    };
    const F2 = figure(grid, {
      span: 'c7', title: '',
      sub: `Weekly closes of the scoreboard’s own total-return series, in US dollars, each indexed to 100 at the start of the window. Change the window, up to five years, and every line rebases. Pick markets in the table below to compare them here; up to six at once.`,
      source: `${MX_SOURCE} · total returns to ${fmtDate(P(MX.as_of))}`,
      csv: () => csv('markets-indexed', ['market', 'date', 'index'], [...chosen.keys()].flatMap(id => {
        const { c, i0, i1 } = inWindow(mrows.find(x => x.id === id));
        return c.t.slice(i0, i1 + 1).map((t, k) => [mrows.find(x => x.id === id).name, iso(t), +(c.v[i0 + k] / c.v[i0] * 100).toFixed(2)]);
      })),
    });
    segmented(F2.controls, WINDOWS, '1Y', k => { L.setRange(k); retitle2(); }, 'Window');
    const chipBox = h('div', { class: 'chips' }, F2.controls);
    const L = line(F2.plot, {
      panels: [], end: END, range: '1Y', rebase: true, height: W => Math.round(Math.max(280, Math.min(430, W * 0.62))),
      endLabel: (r, v, f, small) => small ? pct(v - 100, 0) : `${r.name} ${pct(v - 100)}`,
      tipfmt: v => pct(v - 100), sortTip: true, tipDate: t => 'Week to ' + fmtDate(t),
    });
    const retitle2 = () => {
      const ch = [...chosen.keys()].map(id => { const r = mrows.find(x => x.id === id); return { name: the(inText(r.name)), c: inWindow(r).pct }; }).sort((a, b) => b.c - a.c);
      const ups = ch.filter(x => x.c >= 0), dns = ch.filter(x => x.c < 0), over = `over ${PERIOD[L.range]}`;
      let t = 'Pick markets in the table below';
      if (ch.length) {
        const lead_ = ups.length ? ups[0] : dns[dns.length - 1];
        t = a1(lead_.c) === '0.0' ? `${cap(lead_.name)} is unchanged ${over}` : `${cap(lead_.name)} is ${lead_.c >= 0 ? 'up' : 'down'} ${a1(lead_.c)}% ${over}`;
        if (ups.length && dns.length) t += `; ${list(dns.map(x => x.name))} ${dns.length > 1 ? 'are' : 'is'} down`;
        else if (!dns.length && ups.length > 1) t += `; ${list(ups.slice(1).map(x => x.name))} ${ups.length > 2 ? 'are' : 'is'} up too`;
      }
      F2.title.textContent = t;
    };
    const syncChosen = () => {
      const ser = [...chosen].map(([id, color]) => { const r = mrows.find(x => x.id === id); return { id, name: r.name, ...closes(r), color, width: id === 'spy' ? 2.2 : 1.9 }; });
      L.set([{ series: ser, base: 100, yfmt: String, fmt: v => pct(v - 100) }]);
      chipBox.innerHTML = '';
      for (const r of ser) {
        const b = h('button', { class: 'chip', type: 'button', 'aria-label': `Remove ${r.name}` }, chipBox);
        b.innerHTML = `<i style="background:var(${r.color})"></i>${esc(r.name)}<span class="x" aria-hidden="true">×</span>`;
        b.addEventListener('click', () => toggleMarket(r.id));
      }
      retitle2();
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

  /* ── Correlations ─────────────────────────────────── */
  /* Correlations of weekly returns, never of prices: two prices that both trend look
     related even when their weekly moves are not. Weekly, not daily, because markets in
     different time zones close hours apart (and bitcoin trades at weekends), which
     biases daily correlations towards zero. A band marks what chance alone can produce. */
  function correlations() {
    if (!HIST) return;
    const WIN = [[13, '3M'], [26, '6M'], [52, '1Y']];
    const SPAN = { 13: 'three months', 26: 'six months', 52: 'a year' };
    // The smallest |r| that a window of n weeks shows by chance less than 1 time in 20
    // (two-sided test of zero correlation): t / √(n − 2 + t²), t the 97.5% Student t on n − 2 df.
    const RC = { 13: 0.553, 26: 0.388, 52: 0.273 };
    const s2 = v => v == null ? '–' : signed(v, 2);
    const wkey = t => Math.floor((t / DAY - 2) / 7);          // Saturday-to-Friday weeks, as the closes are taken
    const lastK = wkey(P(MX.as_of));
    const rets = new Map(mrows.map(r => {
      // The last close of each week (the history also holds the scoreboard's anchor days), then week-on-week returns.
      const wk = new Map(), m = new Map();
      for (let i = 0; i < r.ht.length; i++) wk.set(wkey(r.ht[i]), r.hv[i]);
      for (const [k, v] of wk) if (wk.has(k - 1)) m.set(k, Math.log(v / wk.get(k - 1)));
      return [r.id, m];
    }));
    const byId = Object.fromEntries(mrows.map(r => [r.id, r]));
    const pearson = (x, y) => {
      const n = x.length; let mx = 0, my = 0;
      for (let i = 0; i < n; i++) { mx += x[i]; my += y[i]; }
      mx /= n; my /= n;
      let sxy = 0, sxx = 0, syy = 0;
      for (let i = 0; i < n; i++) { const a = x[i] - mx, b = y[i] - my; sxy += a * b; sxx += a * a; syy += b * b; }
      return sxx && syy ? sxy / Math.sqrt(sxx * syy) : null;
    };
    // Correlation over the n weeks to week k; a window missing more than a tenth of its weeks is no answer.
    const corrAt = (a, b, k, n) => {
      const A = rets.get(a), B = rets.get(b), x = [], y = [];
      for (let j = k - n + 1; j <= k; j++) if (A.has(j) && B.has(j)) { x.push(A.get(j)); y.push(B.get(j)); }
      return x.length >= 0.9 * n ? pearson(x, y) : null;
    };
    const firstK = id => Math.min(...rets.get(id).keys());
    const rolling = (a, b, n) => {
      const t = [], v = [];
      for (let k = Math.max(firstK(a), firstK(b)) + n - 1; k <= lastK; k++) {
        const c = corrAt(a, b, k, n);
        if (c != null) { t.push(Math.min(END, (k * 7 + 8) * DAY)); v.push(c); }
      }
      return { t, v };
    };
    const whole = (a, b) => corrAt(a, b, lastK, lastK - Math.max(firstK(a), firstK(b)) + 1);
    const since = (a, b) => new Date((Math.max(firstK(a), firstK(b)) * 7 + 8) * DAY).getUTCFullYear();
    const relation = (c, n) => c == null ? 'have no measurable link' : Math.abs(c) < RC[n] ? 'have shown no reliable link' : c > 0 ? 'have moved together' : 'have moved in opposite directions';
    const nm = id => the(inText(byId[id].name));

    let A = byId.spy ? 'spy' : mrows[0].id;
    let B = byId.ief ? 'ief' : mrows.find(r => r.id !== A).id;
    let n = 26;

    // The stock–bond correlation leads the section: it decides whether bonds hedge equities.
    const cNow = corrAt(A, B, lastK, 26), cYr = corrAt(A, B, lastK - 52, 26);
    const hedge = cNow == null ? '' : cNow > RC[26] ? ' When the two rise and fall together, bonds do less to cushion a fall in stocks.'
      : cNow < -RC[26] ? ' Bonds have tended to rise when stocks fall, the cushion a balanced portfolio counts on.' : '';
    const note = `<b>Over the past six months ${esc(nm(A))} and ${esc(nm(B))} ${relation(cNow, 26)}: the correlation of their weekly returns is ${s2(cNow)}</b>, against ${s2(cYr)} a year earlier.${hedge} Pick any market to see what it moves with now, and how that has changed.`;
    const grid = section('correlations', 'Correlations', note, `${byId[A].name} and ${byId[B].name}: ${s2(cNow)} over six months`);

    // A market picker, grouped as the scoreboard is.
    const picker = (parent, label, onPick) => {
      const w = h('label', { class: 'selwrap' }, parent);
      h('span', { class: 'ctl-label' }, w, label);
      const sel = h('select', {}, w);
      sel.addEventListener('change', () => onPick(sel.value));
      return (exclude, cur) => {
        sel.textContent = '';
        for (const g of MX.groups) {
          const og = h('optgroup', { label: g.label }, sel);
          for (const r of mrows.filter(x => x.gl === g.label && x.id !== exclude)) h('option', { value: r.id }, og, r.name).selected = r.id === cur;
        }
      };
    };
    const winSegs = [];
    const windowControl = parent => {
      const g = segmented(parent, WIN.map(([k, lab]) => [String(k), lab]), String(n), v => { n = +v; syncWin(); draw(); }, 'Window');
      winSegs.push(g);
    };
    const syncWin = () => { for (const g of winSegs) [...g.children].forEach((b, i) => b.setAttribute('aria-pressed', String(WIN[i][0] === n))); };

    /* Figure: what the chosen market moves with now, against a year earlier */
    const FA = figure(grid, {
      span: 'c5', title: '',
      sub: 'The correlation of each market’s weekly returns with the market you pick, over the window you pick: +1 means they moved in step every week, −1 in exactly opposite directions, 0 no relation. The tick marks the same window a year earlier, so a bar far from its tick is a relationship that has formed or broken. Grey bars are small enough to be chance in a window that short (95% confidence). Click a bar to chart that pair over time.',
      source: `${MX_SOURCE} · weekly total returns in US dollars to ${fmtDate(P(MX.as_of))}`,
      csv: () => csv(`correlations-${A}-${n}w`, ['market', `corr_${n}w`, `corr_${n}w_year_earlier`, 'corr_full_history', 'history_from'],
        mrows.filter(r => r.id !== A).map(r => [r.name, corrAt(A, r.id, lastK, n), corrAt(A, r.id, lastK - 52, n), whole(A, r.id), since(A, r.id)])),
    });
    const fillA = picker(FA.controls, 'Market', v => { A = v; if (B === A) B = rowsA()[0].id; draw(); });
    windowControl(FA.controls);
    let allA = false;
    const moreA = h('button', { class: 'chip', type: 'button' }, FA.controls);
    moreA.addEventListener('click', () => { allA = !allA; draw(); });
    h('div', { class: 'ckey' }, FA.plot).innerHTML = '<span><i class="sq" style="--c:var(--gain)"></i>Together</span><span><i class="sq" style="--c:var(--loss)"></i>Opposite</span><span><i class="sq" style="--c:var(--faint)"></i>Could be chance</span><span><i class="tick"></i>A year earlier</span>';
    const BA = bars(FA.plot, { domain: [-1, 1], onPick: id => { B = id; draw(); } });
    const rowsA = () => mrows.filter(r => r.id !== A).map(r => {
      const v = corrAt(A, r.id, lastK, n), ref = corrAt(A, r.id, lastK - 52, n), all = whole(A, r.id);
      return {
        id: r.id, name: r.name, value: v, ref, label: s2(v), hl: r.id === B,
        color: v != null && Math.abs(v) < RC[n] ? 'var(--faint)' : null,
        tip: `<b>${esc(r.name)}</b>` + kv(`Past ${SPAN[n]}`, s2(v)) + kv('A year earlier', s2(ref)) + kv(`Since ${since(A, r.id)}`, s2(all))
          + `<div class="m">With ${esc(byId[A].name)}. Click to chart the pair.</div>`,
      };
    }).filter(r => r.value != null).sort((a, b) => b.value - a.value);

    /* Figure: the pair over time */
    const FB = figure(grid, {
      span: 'c7', title: '',
      sub: 'Each point is the correlation of the two markets’ weekly returns over the window before it. The shaded band is the range a window that short can show by chance (95% confidence), so only a line outside it signals a real relationship. The key gives the correlation over the whole history. Returns, not prices: two prices that both trend up look related even when their weekly moves are not. Weekly rather than daily returns, because markets in different time zones close hours apart.',
      source: `${MX_SOURCE} · weekly total returns in US dollars to ${fmtDate(P(MX.as_of))}`,
      csv: () => { const r = rolling(A, B, n); return csv(`rolling-correlation-${A}-${B}-${n}w`, ['week_to', `corr_${n}w`], r.t.map((t, i) => [iso(t), r.v[i]])); },
    });
    const fillB = picker(FB.controls, 'Against', v => { B = v; draw(); });
    windowControl(FB.controls);
    const y0 = new Date((Math.min(...mrows.map(r => firstK(r.id))) * 7 + 8) * DAY).getUTCFullYear();
    segmented(FB.controls, [['1Y', '1Y'], ['3Y', '3Y'], ['5Y', '5Y'], ['MAX', `Since ${y0}`]], '5Y', k => LB.setRange(k), 'Range');
    const keyB = h('div', { class: 'ckey' }, FB.plot);
    const LB = line(FB.plot, {
      panels: [], end: END, range: '5Y', height: W => Math.round(Math.max(280, Math.min(420, W * 0.6))),
      endLabel: (r, v) => s2(v), tipDate: t => 'Week to ' + fmtDate(t),
    });

    function draw() {
      fillA(null, A); fillB(A, B);
      const rs = rowsA();
      const hi = rs[0], sh = rs.filter(r => r.ref != null).sort((p, q) => Math.abs(q.value - q.ref) - Math.abs(p.value - p.ref))[0];
      // The six strongest each way, the pair on the chart and the biggest change; or every market.
      BA.update(allA ? rs : rs.filter((r, i) => i < 6 || i >= rs.length - 6 || r.id === B || r === sh));
      moreA.textContent = allA ? 'Top and bottom 6' : `All ${rs.length}`;
      moreA.hidden = rs.length <= 12;
      if (!rs.length) { FA.title.textContent = `Not enough history to measure ${nm(A)}’s correlations`; return; }
      FA.title.textContent = `${cap(nm(A))} moved most with ${the(inText(hi.name))} over ${SPAN[n]}, ${s2(hi.value)}`
        + (sh ? `; the biggest change in a year is ${the(inText(sh.name))}, from ${s2(sh.ref)} to ${s2(sh.value)}` : '');

      const r = rolling(A, B, n), all = whole(A, B), c = corrAt(A, B, lastK, n), cy = corrAt(A, B, lastK - 52, n);
      LB.set([{
        label: `${n}-week correlation of weekly returns`, base: 0, domain: [-1, 1], hband: { lo: -RC[n], hi: RC[n] },
        yfmt: v => signed(v, 1), fmt: s2,
        series: [{ id: 'c', name: `${byId[A].name} with ${byId[B].name}`, t: r.t, v: r.v, color: '--s1', width: 2 }],
      }]);
      keyB.innerHTML = `<span><i class="ln" style="--c:var(--s1)"></i>${esc(byId[A].name)} with ${esc(byId[B].name)}</span>`
        + `<span><i class="sq" style="--c:var(--wash);box-shadow:inset 0 0 0 1px var(--rule2)"></i>Could be chance</span>`
        + (all == null ? '' : `<span>Since ${since(A, B)}: <b>${s2(all)}</b></span>`);
      FB.title.textContent = `${cap(nm(A))} and ${nm(B)} ${relation(c, n)} over ${SPAN[n]}: ${s2(c)}`
        + (cy != null && c != null ? `, ${c >= cy ? 'up' : 'down'} from ${s2(cy)} a year earlier` : '');
    }
    draw();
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
        tip: `<b>${esc(o.name ? o.name(r) : r.name)}</b>` + kv(fmtDate(c.t0), (o.lev || level)(c.v0)) + kv(fmtDate(c.t1), (o.lev || level)(c.v1)) + kv('Change', pct(value, 2)) + (o.unit ? `<div class="m">${esc(o.unit(r))}</div>` : '') + (o.tipNote ? `<div class="m">${o.tipNote}</div>` : ''),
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

    // Rotation and risk appetite: two ratios, each rebased to the window.
    defensivesCyclicals(grid);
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
    ratioFig(ratios.beta, {
      short: 'SPHB ÷ SPLV', color: '--s2',
      title: (c, when) => `High beta has ${c >= 0 ? 'gained' : 'lost'} ${a1(c)}% against low volatility ${when}`,
      sub: 'The S&P 500 High Beta ETF (SPHB) divided by the S&P 500 Low Volatility ETF (SPLV), daily closes. A rising line means investors are paying up for risk. Shaded: US recessions.',
      source: 'Yahoo Finance; recessions from NBER via FRED (USREC)',
    });
    usSectors(grid);
    if (WORLD) { WORLD.europeSectors(grid); WORLD.cape(grid); WORLD.erp(grid); }
  }

  /* Defensive against cyclical sectors: the Weekly chart's equal-weighted baskets,
     rebalanced daily, with their 26-week average. Rebasing the ratio at any date gives
     exactly the baskets started on that date, so the window can move freely. */
  function defensivesCyclicals(grid) {
    const D = DATA.defcyc; if (!D) return;
    const S = Object.fromEntries(D.series.map(r => [r.id, decode(r)]));
    const R = S.ratio, M = S.mean26;
    const names = o => list(Object.values(o).map(x => x.toLowerCase()));
    const F = figure(grid, {
      span: 'c6', title: '',
      sub: `An equal-weighted basket of the defensive S&P 500 sectors (${names(D.defensive)}) divided by one of the cyclical sectors (${names(D.cyclical)}), each rebalanced daily and indexed to 100 at the start of the window. A rising line means money is moving to safety inside the index, which a move in bond yields cannot distort. The dashed line is the 26-week average. Two years by default: over longer spans technology’s long run drowns out the rotations.`,
      source: `Yahoo Finance, SPDR sector ETFs (${Object.keys(D.defensive).join(', ')} against ${Object.keys(D.cyclical).join(', ')}) · to ${fmtDate(R.t[atOrBefore(R.t, END)])}`,
      csv: seriesCsv('defensives-cyclicals', [R, M], 'index'),
    });
    // Both lines rebased by the ratio's value at the start of the window, so the average stays the average.
    const panelsAt = k => {
      const b = R.v[Math.max(0, atOrBefore(R.t, anchor(END, k)))] / 100;
      return [{ base: 100, yfmt: String, fmt: v => pct(v - 100), series: [
        { id: 'ratio', name: 'Defensives ÷ cyclicals', short: 'Ratio', t: R.t, v: R.v.map(x => x / b), color: '--s1', width: 2 },
        { id: 'mean26', name: '26-week average', short: 'Average', t: M.t, v: M.v.map(x => x / b), color: '--mut', dash: '5 4', width: 1.5 },
      ] }];
    };
    const ch = line(F.plot, {
      end: END, range: '2Y', panels: panelsAt('2Y'), bands: DATA.recessions,
      height: W => Math.round(Math.max(250, Math.min(340, W * 0.6))),
      endLabel: (r, v, f, small) => r.id === 'ratio' ? pct(v - 100) : (small ? 'Avg' : '26-week avg'),
      tipfmt: v => pct(v - 100) + ' since start',
    });
    const retitle = () => {
      const i0 = Math.max(0, atOrBefore(R.t, ch.visible().tStart)), i1 = atOrBefore(R.t, END);
      const c = (R.v[i1] / R.v[i0] - 1) * 100, above = R.v[i1] > M.v[atOrBefore(M.t, END)];
      F.title.textContent = `Defensives have ${c >= 0 ? 'beaten' : 'lagged'} cyclicals by ${a1(c)}% over ${PERIOD[ch.range]}, and sit ${above ? 'above' : 'below'} their 26-week average`;
    };
    segmented(F.controls, [['6M', '6M'], ['1Y', '1Y'], ['2Y', '2Y'], ['5Y', '5Y']], '2Y', k => { ch.set(panelsAt(k)); ch.setRange(k); retitle(); });
    retitle();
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
    tips(grid);
    if (WORLD) WORLD.globalYields(grid);
  }

  /* Real yields at five and ten years, and the inflation the market prices beside them. */
  function tips(grid) {
    const T = DATA.tips && Object.fromEntries(DATA.tips.series.map(r => [r.id, decode(r)]));
    if (!T || !T.real5 || !T.real10) return;
    const RANGES = [['6M', '6M'], ['1Y', '1Y'], ['2Y', '2Y'], ['5Y', '5Y'], ['10Y', '10Y']];
    const p2 = v => v.toFixed(2) + '%';
    const at = (r, t) => r.v[atOrBefore(r.t, t)];
    const moved = (r, tStart) => (at(r, END) - r.v[Math.max(0, atOrBefore(r.t, tStart))]) * 100;
    const lineFig = (o) => {
      const F = figure(grid, { span: 'c6', title: '', sub: o.sub, source: `FRED: ${o.ids} · to ${fmtDate(Math.max(...o.series.map(r => r.t[atOrBefore(r.t, END)])))}`, csv: seriesCsv(o.file, o.series, 'percent') });
      const ch = line(F.plot, {
        end: END, range: '2Y', panels: [{ series: o.series, base: o.base, thresholds: o.thresholds, yfmt: v => v.toFixed(1), fmt: p2, label: 'Per cent' }],
        height: W => Math.round(Math.max(280, Math.min(400, W * 0.66))),
        endLabel: (r, v, f, small) => `${small ? r.short : r.name} ${p2(v)}`, tipfmt: p2,
      });
      const retitle = () => { F.title.textContent = o.title(ch.visible().tStart, PERIOD[ch.range]); };
      segmented(F.controls, RANGES, '2Y', k => { ch.setRange(k); retitle(); });
      retitle();
    };

    const r5 = { ...T.real5, name: '5-year real yield', short: '5Y', color: '--s2' };
    const r10 = { ...T.real10, name: '10-year real yield', short: '10Y', color: '--s1' };
    lineFig({
      series: [r5, r10], ids: 'DFII5, DFII10', file: 'real-yields',
      sub: 'Yields on Treasury inflation-protected securities (TIPS) at five and ten years: the return above inflation the Treasury pays. Above zero, safe bonds pay a real return, which raises the bar for equities and gold. The 5-year follows expected Fed policy more closely; the 10-year also carries a term premium. The Treasury publishes real yields only from five years out, so there is no official 2-year real yield.',
      title: (tStart, p) => {
        const v5 = at(r5, END), v10 = at(r10, END), d5 = moved(r5, tStart), d10 = moved(r10, tStart);
        return `The 5-year real yield is ${p2(v5)}, ${bp(d5)} over ${p}; the 10-year is ${p2(v10)}, ${bp(d10)}`;
      },
    });

    if (!T.be5 || !T.be10) return;
    const b5 = { ...T.be5, name: '5-year breakeven', short: '5Y', color: '--s2' };
    const b10 = { ...T.be10, name: '10-year breakeven', short: '10Y', color: '--s1' };
    const fw = T.fwd ? [{ ...T.fwd, name: '5-year, 5-year forward', short: '5y5y', color: '--s3' }] : [];
    lineFig({
      series: [b5, b10, ...fw], thresholds: [{ v: 2, label: '2%' }], ids: 'T5YIE, T10YIE' + (fw.length ? ', T5YIFR' : ''), file: 'breakeven-inflation',
      sub: 'Breakeven inflation: the gap between nominal Treasury and TIPS yields, the inflation rate at which the two pay the same. The 5-year, 5-year forward rate is the average expected over the five years that start five years from now, a gauge the Fed watches for whether long-run expectations stay anchored. The dotted line is 2%; the Fed’s target is for PCE inflation, while TIPS pay CPI, which tends to run a little higher.',
      title: (tStart, p) => {
        const v5 = at(b5, END), d5 = moved(b5, tStart);
        return `Markets price inflation of ${p2(v5)} a year over five years, ${bp(d5)} over ${p}` + (fw.length ? `, and ${p2(at(fw[0], END))} in the five years after` : '');
      },
    });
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
    excessBondPremium(grid);
    lendingStandards(grid);
  }

  /* The early warnings: what investors charge for credit risk itself, and whether banks
     are pulling back. Both run back over several cycles, where their record can be judged. */
  const surveyName = t => `${MONTHS[new Date(t).getUTCMonth()]} ${new Date(t).getUTCFullYear()} survey`;
  function excessBondPremium(grid) {
    const E = DATA.ebp && Object.fromEntries(DATA.ebp.series.map(r => [r.id, decode(r)]));
    if (!E || !E.ebp || !E.prob) return;
    const eb = E.ebp, pr = E.prob, n = eb.v.length - 1, x = eb.v[n], tl = eb.t[n];
    const d3 = x - eb.v[atOrBefore(eb.t, anchor(tl, '3M'))], p = pr.v[atOrBefore(pr.t, tl)];
    const F = figure(grid, {
      span: 'c6',
      title: `The excess bond premium has ${d3 >= 0 ? 'risen' : 'fallen'} ${a0(d3)} bp in three months to ${signed(x, 0)} bp; the Fed’s model puts the chance of a US recession within a year at ${num(p, 0)}%`,
      sub: 'The excess bond premium is the part of US corporate bond spreads that expected defaults do not explain: what investors charge for bearing credit risk itself. Gilchrist and Zakrajšek build it from the prices of thousands of company bonds, and the Federal Reserve Board updates it monthly. A rising premium means lenders are pulling back, which tends to come before slower lending and growth. It rose sharply in the year before the 1981, 1990, 2001 and 2008 recessions, but also in 1986–87, 2011 and 2015–16 without one, and gave no warning of the pandemic recession of 2020. The lower panel is the model probability of a US recession in the next twelve months, from the same Fed update. Shaded: US recessions.',
      source: `<a href="${esc(DATA.ebp.url)}">Federal Reserve Board</a>: Favara, Gilchrist, Lewis and Zakrajšek (2016), updated · to ${fmtMonth(tl)}`,
      csv: () => csv('excess-bond-premium', ['month', 'ebp_bp', 'gz_spread_bp', 'recession_probability_pct'], eb.t.map((t, i) => [iso(t).slice(0, 7), eb.v[i], E.gz ? E.gz.v[i] : '', pr.v[i]])),
    });
    const ch = line(F.plot, {
      range: 'MAX', bands: DATA.recessions, tipDate: fmtMonth,
      panels: [
        { h: 1.3, label: 'Excess bond premium, bp', base: 0, yfmt: String, fmt: v => signed(v, 0) + ' bp', series: [{ id: 'ebp', name: 'Excess bond premium', short: 'EBP', t: eb.t, v: eb.v, color: '--s2', width: 1.6 }] },
        { h: 1, label: 'Recession within 12 months, model probability, %', domain: [0, 100], yfmt: String, fmt: v => num(v, 0) + '%', series: [{ id: 'prob', name: 'Recession probability', short: 'Probability', t: pr.t, v: pr.v, color: '--s1', width: 1.6 }] },
      ],
      height: W => Math.round(Math.max(360, Math.min(460, W * 0.8))),
      endLabel: (r, v, f, small, pn) => pn.fmt(v),
    });
    segmented(F.controls, [['10Y', '10Y'], ['20Y', '20Y'], ['MAX', `Since ${new Date(eb.t[0]).getUTCFullYear()}`]], 'MAX', k => ch.setRange(k), 'Range');
  }

  function lendingStandards(grid) {
    const L = DATA.sloos && Object.fromEntries(DATA.sloos.series.map(r => [r.id, decode(r)]));
    if (!L || !L.large) return;
    const COL = { large: '--s1', small: '--s3', cards: '--s2' };
    const SHORT = { large: 'Large firms', small: 'Small firms', cards: 'Cards' };
    const ser = ['large', 'small', 'cards'].filter(k => L[k]).map(k => ({ ...L[k], short: SHORT[k], color: COL[k], width: k === 'large' ? 2 : 1.7 }));
    const lg = L.large, n = lg.v.length - 1, x = lg.v[n], tl = lg.t[n];
    const cd = L.cards && L.cards.t[L.cards.t.length - 1] === tl ? L.cards.v[L.cards.v.length - 1] : null;
    const act = (v, what) => v > 0 ? `a net ${a0(v)}% of banks tightened standards for ${what}` : v < 0 ? `a net ${a0(v)}% of banks eased standards for ${what}` : `as many banks eased standards for ${what} as tightened them`;
    // The tightening of 2022–24, the one large episode with no recession after it.
    const ep = lg.t.map((t, i) => [t, lg.v[i]]).filter(([t]) => t >= Date.UTC(2022, 0, 1) && t < Date.UTC(2025, 0, 1)).sort((a, b) => b[1] - a[1])[0];
    const F = figure(grid, {
      span: 'c6',
      title: `In the ${surveyName(tl)}, ${act(x, 'loans to large and mid-sized firms')}` + (cd != null ? `, and ${act(cd, 'credit cards').replace(' of banks', '')}` : ''),
      sub: 'The Federal Reserve’s Senior Loan Officer Opinion Survey, each quarter: the share of banks tightening their standards for new loans minus the share easing them. Banks tighten before borrowers feel it, so the line tends to lead defaults and credit spreads. Net tightening of business lending rose sharply in the year before the 2001 and 2008 recessions and was near 50% as the 1990 recession began; in 2020 it followed the shock rather than leading it.'
        + (ep ? ` In ${new Date(ep[0]).getUTCFullYear()} it reached ${a0(ep[1])}% with no recession following.` : '') + ' Small firms are off by default; switch them on below. Shaded: US recessions.',
      source: `Federal Reserve Board, Senior Loan Officer Opinion Survey, via FRED (${DATA.sloos.series.map(r => r.fred).join(', ')}) · ${surveyName(tl)}`,
      csv: () => csv('bank-lending-standards', ['survey', ...ser.map(r => r.name)], lg.t.map(t => [iso(t).slice(0, 7), ...ser.map(r => { const i = r.t.indexOf(t); return i < 0 ? '' : r.v[i]; })])),
    });
    const ch = line(F.plot, {
      range: 'MAX', bands: DATA.recessions, tipDate: surveyName, hidden: ['small'],
      panels: [{ label: 'Net % of banks tightening standards', base: 0, yfmt: String, fmt: v => signed(v, 0) + '%', series: ser }],
      height: W => Math.round(Math.max(300, Math.min(420, W * 0.7))),
      endLabel: (r, v) => `${r.short} ${signed(v, 0)}%`,
    });
    segmented(F.controls, [['10Y', '10Y'], ['20Y', '20Y'], ['MAX', `Since ${new Date(lg.t[0]).getUTCFullYear()}`]], 'MAX', k => ch.setRange(k), 'Range');
    chips(F.controls, ser.map(r => ({ id: r.id, name: r.name, color: r.color, off: r.id === 'small' })), (id, on) => ch.toggle(id, on));
  }

  /* ── Volatility ───────────────────────────────────── */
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
    const note = `<b>The VIX closed at ${vl.toFixed(2)} on ${longDay(tl)}, ${inverted ? 'above' : 'below'} the 3-month VIX at ${v3.toFixed(2)}.</b> ${inverted ? 'Short-dated volatility above longer-dated is how markets price near-term stress.' : 'Longer-dated volatility above short-dated is the usual order.'} The VIX was above the 3-month measure on ${daysInv} trading days in the past year.` + (move ? ` Treasury volatility (MOVE) is ${move.toFixed(1)}.` : '')
      + (DATA.stock_bond ? ` The 60-day correlation of US stocks and long Treasuries is ${signed(DATA.stock_bond.now.v, 2)}: ${DATA.stock_bond.now.v < 0 ? 'bonds are cushioning equity falls' : 'bonds are falling with equities rather than cushioning them'}.` : '');
    const grid = section('volatility', 'Volatility', note, `VIX ${vl.toFixed(1)}, ${inverted ? 'above' : 'below'} 3-month VIX`);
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
    emVolatility(grid);
    stockBond(grid);
    if (WORLD) { WORLD.nfci(grid); WORLD.ciss(grid); WORLD.cissDrivers(grid); }
  }

  /* ── Commodities and currencies ───────────────────── */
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
    agriculture(grid);
    oilCurve(grid);
    if (WORLD) WORLD.supplyChain(grid);
    commodityBreadth(grid);
    copperGold(grid);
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
    if (WORLD) WORLD.emDollar(grid);
  }

  /* Agricultural futures, ranked over each horizon. */
  function agriculture(grid) {
    if (!DATA.agri) return;
    const AG = DATA.agri.series.map(decode);
    const lc = n => n.toLowerCase();
    rankedFigure(grid, {
      span: 'c6', series: AG, file: 'agricultural-futures', name: r => r.name, unit: r => `Quoted in ${r.unit}`,
      title: (rows, hz) => {
        const ok = rows.filter(r => r.value != null).sort((p, q) => q.value - p.value);
        if (!ok.length) return 'Agricultural futures';
        const hi = ok[0], lo = ok[ok.length - 1];
        if (hi.value >= 0 && lo.value < 0) return `${hi.name} led farm futures ${PHRASE[hz]}, ${pct(hi.value)}; ${lc(lo.name)} fell most, ${pct(lo.value)}`;
        return hi.value < 0 ? `Every farm future here fell ${PHRASE[hz]}, ${lc(lo.name)} most, ${pct(lo.value)}` : `Every farm future here rose ${PHRASE[hz]}, ${lc(hi.name)} most, ${pct(hi.value)}`;
      },
      sub: 'Front-month futures: wheat, corn and soybeans on the CBOT; coffee, sugar, cocoa and cotton on ICE; live cattle and lean hogs on the CME. Hover a bar for the two quotes and their unit. A futures roll can add a jump on the roll date.',
      source: `Yahoo Finance · to ${fmtDate(END)}`,
    });
  }

  /* The WTI and Brent futures curves: today against a month or three months ago. */
  function oilCurve(grid) {
    const OC = DATA.oil_curve; if (!OC) return;
    const keys = ['wti', 'brent'].filter(k => OC[k]);
    let k = keys[0], cmp = 'm1';
    const CMP = { m1: ['A month ago', 'a month ago', 'a month'], m3: ['Three months ago', 'three months ago', 'three months'] };
    const lab = m => MON[+m.slice(5) - 1] + ' ' + m.slice(2, 4);
    const longM = m => MONTHS[+m.slice(5) - 1] + ' ' + m.slice(0, 4);
    const usd = v => '$' + v.toFixed(2);
    const F = figure(grid, {
      span: 'c6', title: '',
      sub: 'The price of each monthly oil futures contract, by delivery month. A curve that falls from the front month (backwardation, shaded teal) means buyers pay more for oil now than later: supply is tight. A curve that rises (contango, shaded orange) pays holders to store oil: supply is ample. The dashed line is the same contracts a month or three months earlier. Contracts that have expired are left out.',
      source: `Yahoo Finance (NYMEX monthly contracts), settlements to ${fmtDate(P(OC[k].contracts[0].t))}`,
      csv: () => csv('oil-futures-curve', ['benchmark', 'delivery', 'ticker', 'settle', 'month_ago', 'three_months_ago'], keys.flatMap(k2 => OC[k2].contracts.map(c => [OC[k2].name, c.m, c.ticker, c.now, c.m1 ?? '', c.m3 ?? '']))),
    });
    const key = h('div', { class: 'ckey' }, F.plot);
    const C = curve(F.plot, { cats: [], series: [], fmt: usd, yfmt: v => '$' + v, height: W => Math.round(Math.max(270, Math.min(360, W * 0.6))) });
    function draw() {
      const L = OC[k].contracts, name = OC[k].name, f = L[0], z = L[L.length - 1], sp = z.now - f.now;
      const shape = sp < -0.5 ? 'backwardation' : sp > 0.5 ? 'contango' : 'flat';
      const was = f[cmp] != null ? f.now - f[cmp] : null;
      F.title.textContent = (shape === 'flat' ? `${name} futures are flat, ${longM(z.m)} within 50 cents of the front month`
        : `${name} futures are in ${shape}, ${longM(z.m)} $${Math.abs(sp).toFixed(2)} ${sp < 0 ? 'below' : 'above'} the front month`)
        + (was != null && Math.abs(was) >= 0.01 ? `, which is ${was < 0 ? 'down' : 'up'} $${Math.abs(was).toFixed(2)} on ${CMP[cmp][1]}` : '');
      key.innerHTML = `<span><i class="ln" style="--c:var(--s1)"></i>Latest</span><span><i class="ln" style="--c:var(--mut)"></i>${CMP[cmp][0]}</span>`
        + '<span><i class="sq" style="--c:color-mix(in oklab, var(--s3) 35%, var(--paper))"></i>Below the front month</span><span><i class="sq" style="--c:color-mix(in oklab, var(--s2) 35%, var(--paper))"></i>Above it</span>';
      C.set({
        cats: L.map(c => ({ label: lab(c.m), tip: longM(c.m) })),
        series: [{ id: 'now', name: 'Latest', v: L.map(c => c.now), color: '--s1' }, { id: 'then', name: CMP[cmp][0], v: L.map(c => c[cmp]), color: '--mut', dash: '4 4' }],
        ref: { v: f.now, label: `Front month ${usd(f.now)}` },
        fill: { series: 'now', colors: ['--s2', '--s3'] },
        aria: F.title.textContent,
        tip: i => {
          const c = L[i];
          return `<b>${esc(name)}, ${longM(c.m)} delivery</b>` + kv('Latest', usd(c.now)) + (c[cmp] != null ? kv(CMP[cmp][0], usd(c[cmp])) + kv('Change', signed(c.now - c[cmp], 2)) : '')
            + (i ? kv('Against the front month', signed(c.now - f.now, 2)) : '') + `<div class="m">${esc(c.ticker)} · US dollars a barrel</div>`;
        },
      });
    }
    if (keys.length > 1) segmented(F.controls, keys.map(x => [x, OC[x].name]), k, x => { k = x; draw(); }, 'Benchmark');
    segmented(F.controls, [['m1', '1 month ago'], ['m3', '3 months ago']], cmp, x => { cmp = x; draw(); }, 'Compare with');
    draw();
  }

  /* Commodity breadth: the share of 13 commodities above their own 200-day average. */
  function commodityBreadth(grid) {
    const BR = DATA.breadth; if (!BR) return;
    const sm = decode(BR.series[0]), dl = decode(BR.series[1]);
    const n = BR.above.length + BR.below.length, now = sm.v[sm.v.length - 1];
    let i = sm.v.length - 1; const side = now >= 50; while (i > 0 && (sm.v[i - 1] >= 50) === side) i--;
    const since = i > 0 ? monthName(sm.t[i]) : null;
    const F = figure(grid, {
      span: 'c6',
      title: `${OfN(BR.above.length, n)} commodities trade above their 200-day average; the three-month average share, ${num(now, Math.abs(now - 50) < 1 ? 1 : 0)}%, ` + (since ? `has been ${side ? 'above' : 'below'} half since ${since}` : `is ${side ? 'above' : 'below'} half`),
      sub: `The share of ${word(n)} commodities trading above their own 200-day average: ${list(BR.above.concat(BR.below).map(x => /^(WTI|Brent)$/.test(x) ? x : x.toLowerCase()))}. A broad rise says demand is lifting the whole complex; a rally with few members above says one market is being squeezed. The faint line is the daily reading, which moves in steps of eight points; the bold line is its three-month average, shaded above and below half.`,
      source: `Yahoo Finance (front-month futures) · to ${fmtDate(P(BR.as_of))}`,
      csv: seriesCsv('commodity-breadth', [sm, dl], 'share_above_200d_pct'),
    });
    const chart = line(F.plot, {
      end: END, range: 'MAX',
      panels: [{ series: [{ ...dl, name: 'Daily reading', short: 'Daily', color: '--s2', thin: true, width: 0.9, opacity: 0.22 },
        { ...sm, name: 'Three-month average', short: '3-mo avg', color: '--s2', fill: ['--gain', '--loss'] }],
      base: 50, domain: [0, 100], yfmt: v => v + '%', fmt: v => num(v, 0) + '%' }],
      endLabel: (r, v) => `${r.short} ${num(v, Math.abs(v - 50) < 1 ? 1 : 0)}%`,
    });
    const nm = x => /^(WTI|Brent)$/.test(x) ? x : x.toLowerCase();
    h('div', { class: 'ckey' }, F.plot).innerHTML = `<span><i class="sq" style="--c:var(--gain)"></i>Above now (${BR.above.length}): ${esc(list(BR.above.map(nm)) || 'none')}</span><span><i class="sq" style="--c:var(--loss)"></i>Below (${BR.below.length}): ${esc(list(BR.below.map(nm)) || 'none')}</span>`;
    segmented(F.controls, [['3Y', '3Y'], ['10Y', '10Y'], ['MAX', 'Since 2008']], 'MAX', x => chart.setRange(x));
  }

  /* Copper against gold, with the 10-year Treasury yield. */
  function copperGold(grid) {
    const CG = DATA.copper_gold; if (!CG) return;
    const ra = decode(CG.series[0]), yl = decode(CG.series[1]);
    // How closely six-month changes have moved together: log change in the ratio, change in the yield.
    const ym = new Map(yl.t.map((t, i) => [Math.floor((t / DAY - 2) / 7), yl.v[i]]));
    const pairs = ra.t.map((t, i) => [t, Math.log(ra.v[i]), ym.get(Math.floor((t / DAY - 2) / 7))]).filter(r => r[2] != null);
    const corr26 = from => {
      const a = [], b = [];
      for (let i = 26; i < pairs.length; i++) if (pairs[i][0] >= from) { a.push(pairs[i][1] - pairs[i - 26][1]); b.push(pairs[i][2] - pairs[i - 26][2]); }
      const n = a.length, ma = a.reduce((x, y) => x + y, 0) / n, mb = b.reduce((x, y) => x + y, 0) / n;
      let sab = 0, saa = 0, sbb = 0; for (let i = 0; i < n; i++) { sab += (a[i] - ma) * (b[i] - mb); saa += (a[i] - ma) ** 2; sbb += (b[i] - mb) ** 2; }
      return { r: sab / Math.sqrt(saa * sbb), same: a.filter((x, i) => (x > 0) === (b[i] > 0)).length / n };
    };
    const all = corr26(0), recent = corr26(Date.UTC(2021, 0, 1));
    const y0 = new Date(pairs[0][0]).getUTCFullYear();
    const F = figure(grid, {
      span: 'c6', title: '',
      sub: `Copper in US dollars a pound divided by gold in dollars an ounce, times 1,000. Copper rises with industrial demand and gold with fear, so the ratio is a gauge of growth expectations, and with them of bond yields, an indicator Jeffrey Gundlach popularised. Since ${y0} their six-month changes have moved the same way ${num(all.same * 100, 0)}% of the time (correlation ${num(all.r, 2)}); since 2021 the correlation is ${num(recent.r, 2)}, as gold’s rise has pulled the ratio down while yields climbed.`,
      source: `Yahoo Finance (COMEX front-month futures); FRED DGS10 · weekly closes to ${fmtDate(ra.t[ra.t.length - 1])}`,
      csv: seriesCsv('copper-gold-ratio', [ra, yl], 'value'),
    });
    let rk = '5Y';
    const chart = line(F.plot, {
      end: END, range: rk,
      panels: [
        { label: 'Copper ÷ gold (×1,000)', series: [{ ...ra, short: 'Cu/Au', color: '--s5' }], fmt: v => v.toFixed(3), yfmt: v => v.toFixed(2) },
        { label: '10-year Treasury yield', series: [{ ...yl, short: '10Y', color: '--s1' }], fmt: v => v.toFixed(2) + '%', yfmt: v => v + '%' },
      ],
      height: W => Math.round(Math.max(340, Math.min(440, W * 0.74))),
      endLabel: (r, v, f, small, p) => `${r.short} ${p.fmt(v)}`,
    });
    const retitle = () => {
      const { tStart } = chart.visible();
      const at = (r, t) => r.v[Math.max(0, atOrBefore(r.t, t))];
      const dr = (ra.v[ra.v.length - 1] / at(ra, tStart) - 1) * 100, dy = (yl.v[yl.v.length - 1] - at(yl, tStart)) * 100;
      const per = rk === 'MAX' ? `since ${y0}` : `over ${PERIOD[rk]}`;
      F.title.textContent = `Copper has ${dr >= 0 ? 'gained' : 'lost'} ${a1(dr)}% against gold ${per}, while the 10-year yield has ${dy >= 0 ? 'risen' : 'fallen'} ${a0(dy)} bp`;
    };
    segmented(F.controls, [['1Y', '1Y'], ['3Y', '3Y'], ['5Y', '5Y'], ['10Y', '10Y'], ['MAX', `Since ${y0}`]], rk, x => { rk = x; chart.setRange(x); retitle(); });
    retitle();
  }

  /* EM implied volatility (VXEEM) against the VIX. */
  function emVolatility(grid) {
    const EV = DATA.em_vol; if (!EV) return;
    const em = decode(EV.series[0]), vx = decode(EV.series[1]);
    const vm = new Map(vx.t.map((t, i) => [t, vx.v[i]]));
    const gap = { id: 'gap', name: 'VXEEM less VIX', t: [], v: [] };
    em.t.forEach((t, i) => { const b = vm.get(t); if (b != null) { gap.t.push(t); gap.v.push(em.v[i] - b); } });
    const e1 = em.v[em.v.length - 1], g1 = gap.v[gap.v.length - 1], y0 = new Date(P(EV.since)).getUTCFullYear();
    const rank = EV.gap_wider < 50 ? `the gap has been wider on only ${num(EV.gap_wider, 0)}% of days since ${y0}` : `the gap is narrower than on ${num(100 - EV.gap_wider, 0)}% of days since ${y0}`;
    const F = figure(grid, {
      span: 'c6',
      title: `Emerging-market volatility is ${e1.toFixed(1)}, ${Math.abs(g1).toFixed(1)} points ${g1 >= 0 ? 'above' : 'below'} the VIX; ${rank}`,
      sub: `CBOE’s Emerging Markets ETF Volatility Index (VXEEM) is the volatility options price into the iShares MSCI Emerging Markets ETF over 30 days, as the VIX is for the S&P 500. EM volatility normally runs a few points above the VIX: ${num(EV.gap_avg, 1)} on average since ${y0}, the dashed line. A wider gap says the stress sits in emerging markets in particular, such as a strong dollar or capital leaving, rather than in markets everywhere.`,
      source: `CBOE via FRED (VXEEMCLS, VIXCLS) · to ${fmtDate(em.t[em.t.length - 1])}`,
      csv: seriesCsv('em-volatility', [em, vx], 'level'),
    });
    const chart = line(F.plot, {
      end: END, range: '1Y',
      panels: [
        { h: 1.5, label: 'Implied volatility', series: [{ ...em, name: 'EM (VXEEM)', short: 'EM', color: '--s3' }, { ...vx, short: 'VIX', color: '--s2' }], fmt: v => v.toFixed(2), yfmt: String },
        { h: 1, label: 'EM less VIX, points', series: [{ ...gap, short: 'Gap', color: '--s3', width: 1.8 }], base: 0, thresholds: [{ v: EV.gap_avg, label: `Average since ${y0}, ${num(EV.gap_avg, 1)}`, left: true }], fmt: v => signed(v, 2), yfmt: v => num(v, 0) },
      ],
      height: W => Math.round(Math.max(360, Math.min(460, W * 0.8))),
      endLabel: (r, v, f, small, p) => `${r.short} ${p.fmt(v)}`,
    });
    segmented(F.controls, [['6M', '6M'], ['1Y', '1Y'], ['3Y', '3Y'], ['5Y', '5Y'], ['MAX', `Since ${y0}`]], '1Y', k => chart.setRange(k));
  }

  /* Are bonds still hedging equities? SPY against TLT, 60-day correlation of daily returns. */
  function stockBond(grid) {
    const SB = DATA.stock_bond; if (!SB) return;
    const c = decode(SB), v = SB.now.v, rg = P(SB.regime), ry = new Date(rg).getUTCFullYear(), y0 = new Date(P(SB.start)).getUTCFullYear();
    const F = figure(grid, {
      span: 'c6',
      title: `The 60-day stock–bond correlation is ${signed(v, 2)}, so bonds are ${v < 0 ? 'cushioning equities' : 'falling with equities'}; it has been above zero on ${num(SB.share_after, 0)}% of days since ${ry}, against ${num(SB.share_before, 0)}% in ${y0}–${ry - 1}`,
      sub: `The correlation of daily returns on the S&P 500 (SPY) and long-dated Treasuries (TLT) over the previous ${SB.window} trading days, drawn one reading a week. Below zero, bonds rise when equities fall and cushion a balanced portfolio; above zero, the two fall together and the cushion is gone. The shares of days count every daily reading. Shaded: since ${ry}. Figure 5 tests the same question for any pair, week by week.`,
      source: `Yahoo Finance (SPY, TLT daily returns) · to ${fmtDate(P(SB.now.t))}`,
      csv: seriesCsv('stock-bond-correlation', [{ ...c, name: 'SPY-TLT 60-day correlation' }], 'correlation'),
    });
    const chart = line(F.plot, {
      end: END, range: 'MAX', bands: [[SB.regime, SB.now.t]],
      panels: [{ series: [{ ...c, name: 'Correlation', short: '', color: '--s1', width: 1.6, thin: true, fill: ['--loss', '--gain'], fillOpacity: 0.2 }], base: 0, domain: [-1, 1], fmt: v => signed(v, 2), yfmt: v => signed(v, 1),
        notes: [{ text: 'Bonds and equities fall together', at: 'tl', color: '--loss' }, { text: 'Bonds hedge equities', at: 'bl', color: '--gain' }] }],
      height: W => Math.round(Math.max(320, Math.min(420, W * 0.68))),
      endLabel: (r, x) => signed(x, 2),
    });
    h('div', { class: 'ckey' }, F.plot).innerHTML = `<span><i class="sq" style="--c:var(--c2)"></i>Since ${ry}: above zero on ${num(SB.share_after, 0)}% of days</span><span>${y0}–${ry - 1}: above zero on ${num(SB.share_before, 0)}% of days</span>`;
    segmented(F.controls, [['3Y', '3Y'], ['10Y', '10Y'], ['MAX', `Since ${y0}`]], 'MAX', k => chart.setRange(k));
  }

  /* The fed funds rate the futures market prices for each coming month. */
  function fedPath(grid) {
    const FP = DATA.fed_path; if (!FP) return false;
    const L = FP.contracts, effr = FP.effr.v, year = new Date(END).getUTCFullYear();
    const lab = m => MON[+m.slice(5) - 1] + ' ' + m.slice(2, 4);
    const longM = m => MONTHS[+m.slice(5) - 1] + ' ' + m.slice(0, 4);
    const CMP = { m1: ['A month ago', 'a month'], m3: ['Three months ago', 'three months'] };
    const marks = Object.entries(FP.sep || {}).filter(([y, o]) => +y > year && o.median != null)
      .map(([y, o]) => ({ i: L.findIndex(c => c.m === `${y}-12`), v: o.median, y, o })).filter(m => m.i >= 0);
    const now = L.map(c => c.now), pk = now.indexOf(Math.max(...now)), tr = now.indexOf(Math.min(...now));
    const up = now[pk] - effr, dn = now[tr] - effr, q = x => Math.round(Math.abs(x) / 0.25);
    const many = (n, what, more) => n <= 1 ? `one${more} quarter-point ${what}` : `about ${word(n)}${more} quarter-point ${what}s`;
    let title = up >= 0.125 && up >= -dn ? `Futures price ${many(q(up), 'rise', ' more')}, to ${now[pk].toFixed(2)}% by ${longM(L[pk].m)}`
      : dn <= -0.125 ? `Futures price ${many(q(dn), 'cut', '')}, to ${now[tr].toFixed(2)}% by ${longM(L[tr].m)}`
      : `Futures price little change in the fed funds rate through ${longM(L[L.length - 1].m)}`;
    if (marks.length) title += `; the Fed’s median sees ${marks[0].v.toFixed(1)}% at the end of ${marks[0].y}`;
    const sepDay = FP.sep_date ? longDate(P(FP.sep_date)) : null;
    const F = figure(grid, {
      span: 'c5', title,
      sub: `What the futures market expects the fed funds rate to average in each coming month: 100 less the price of that month’s 30-day fed funds future. The dotted line is the effective rate today (${effr.toFixed(2)}% on ${longDay(P(FP.effr.t))}); the shaded band is the Fed’s target range. ${marks.length ? `The diamond is the median FOMC participant’s projection for the end of ${marks[0].y}${sepDay ? `, from the projections of ${sepDay}` : ''}. ` : ''}Futures carry a small risk premium, so read them as the market’s pricing, not a forecast.`,
      source: `CBOT fed funds futures via Yahoo Finance; FRED (EFFR, target range, FOMC projections) · to ${fmtDate(P(L[0].t))}`,
      csv: () => csv('fed-funds-futures', ['contract_month', 'ticker', 'implied_rate', 'month_ago', 'three_months_ago'], L.map(c => [c.m, c.ticker, c.now, c.m1 ?? '', c.m3 ?? ''])),
    });
    let cmp = 'm1';
    const key = h('div', { class: 'ckey' }, F.plot);
    const C = curve(F.plot, { cats: [], series: [], fmt: v => v.toFixed(2) + '%', yfmt: v => (Math.abs(v * 10 - Math.round(v * 10)) < 1e-6 ? v.toFixed(1) : v.toFixed(2)) + '%', height: W => Math.round(Math.max(270, Math.min(360, W * 0.72))) });
    function draw() {
      key.innerHTML = `<span><i class="ln" style="--c:var(--s1)"></i>Latest</span><span><i class="ln" style="--c:var(--mut)"></i>${CMP[cmp][0]}</span>` + (marks.length ? '<span><i class="dia"></i>Fed median</span>' : '');
      C.set({
        cats: L.map(c => ({ label: lab(c.m), tip: longM(c.m) })),
        series: [{ id: 'now', name: 'Latest', v: now, color: '--s1' }, { id: 'then', name: CMP[cmp][0], v: L.map(c => c[cmp]), color: '--mut', dash: '4 4' }],
        ref: { v: effr, label: `Effective rate ${effr.toFixed(2)}%`, band: FP.range, below: true },
        fill: { series: 'now', colors: ['--s2', '--s1'] },
        marks: marks.map(m => ({ i: m.i, v: m.v, label: `Fed ${m.v.toFixed(1)}%`, color: '--ink', below: true })),
        aria: F.title.textContent,
        tip: i => {
          const c = L[i], m = marks.find(x => x.i === i);
          return `<b>${longM(c.m)}</b>` + kv('Priced now', c.now.toFixed(2) + '%') + (c[cmp] != null ? kv(CMP[cmp][0], c[cmp].toFixed(2) + '%') + kv('Change', signed((c.now - c[cmp]) * 100, 0) + ' bp') : '')
            + kv('Against today’s rate', signed((c.now - effr) * 100, 0) + ' bp') + (m ? kv(`Fed median, end-${m.y}`, m.v.toFixed(1) + '%') + kv('Range of projections', `${m.o.low.toFixed(1)}–${m.o.high.toFixed(1)}%`) : '') + `<div class="m">${esc(c.ticker)}</div>`;
        },
      });
    }
    segmented(F.controls, [['m1', '1 month ago'], ['m3', '3 months ago']], cmp, x => { cmp = x; draw(); }, 'Compare with');
    draw();
    return true;
  }

  /* ── Crypto ───────────────────────────────────────── */
  function crypto() {
    const CR = DATA.crypto; if (!CR) return;
    const B = CR.btc, M = CR.mvrv, E = CR.eth_btc;
    const yr = t => new Date(t).getUTCFullYear();
    const er = E && decode(E.series[0]);
    let note = '';
    if (B) {
      const dd = (B.v / B.ath.v - 1) * 100;
      note = `<b>Bitcoin closed at $${num(B.v, 0)} on ${longDay(P(B.t))}, ${a0(dd)}% below its record of $${num(B.ath.v, 0)} on ${longDate(P(B.ath.t))}.</b> `;
    }
    if (M) note += `Its MVRV Z-score is ${signed(M.now.z, 2)}${M.now.z < 0 ? ': the market values bitcoin at less than its holders paid, the zone of every cycle low since 2011' : ''}.`;
    if (er) note += ` Ether buys ${er.v[er.v.length - 1].toFixed(4)} bitcoin.`;
    const grid = section('crypto', 'Crypto', note, B ? `Bitcoin $${num(B.v, 0)}, ${a0((B.v / B.ath.v - 1) * 100)}% below its record` : 'Crypto');
    const usdBn = v => v >= 1000 ? `$${num(v / 1000, 2)}tn` : v >= 1 ? `$${num(v, 0)}bn` : `$${num(v * 1000, 0)}m`;
    const usdTick = v => v >= 1000 ? `$${num(v / 1000, 0)}tn` : v >= 1 ? `$${num(v, 0)}bn` : `$${num(v * 1000, v * 1000 < 1 ? 1 : 0)}m`;
    const k$ = v => v >= 1000 ? `$${num(v / 1000, 0)}k` : `$${num(v, 0)}`;

    /* 1. The MVRV Z-score, with market and realised value. */
    if (M) {
      const mv = decode(M.series[0]), rv = decode(M.series[1]), z = decode(M.series[2]);
      let prev = null;
      const lows = M.lows.map(l => { const t = P(l.t), close = prev != null && t - prev < 548 * DAY; prev = t; return { t, v: l.v, color: '--s2', label: fmtMonth(t), below: true, lc: '--s3', dy: close ? 13 : 0, wide: true }; });
      const z1 = M.now.z;
      const title = z1 < 0 ? `Bitcoin’s market value is below what its holders paid: the MVRV Z-score is ${signed(z1, 2)}, the zone of every cycle low since 2011`
        : z1 > M.hot ? `The MVRV Z-score is ${num(z1, 2)}, in the overheated zone it last reached in ${monthName(P(M.last_hot))}`
        : `The MVRV Z-score is ${num(z1, 2)}; each cycle peak has come lower, from ${num(M.peaks[1] ? M.peaks[1].v : M.peaks[0].v, 1)} in ${yr(P((M.peaks[1] || M.peaks[0]).t))} to ${num(M.peaks[M.peaks.length - 1].v, 1)} in ${yr(P(M.peaks[M.peaks.length - 1].t))}`;
      const pk = M.peaks.map(p => `${num(p.v, 1)} in ${monthName(P(p.t))}`);
      const F = figure(grid, {
        span: 'c6', title,
        sub: `How far bitcoin’s price sits above what its holders paid. <b>Market value</b> is every bitcoin at today’s price. <b>Realised value</b> is every bitcoin at the price it last moved on-chain, roughly what holders paid in total; Coin Metrics’ free data carries market value and MVRV (market ÷ realised value), so realised value is market value divided by MVRV. The <b>MVRV Z-score</b> is the gap between the two divided by the standard deviation of market value over bitcoin’s history up to that day. Above ${M.hot} (red) marked the tops up to early 2021; below 0 (teal), the average holder is at a loss, the zone of every cycle low since 2011. Dots label each cycle peak (${list(pk)}) and the low of each spell below zero. The peaks have come lower each cycle, so read the Z-score against its own recent peaks rather than the fixed line.`,
        source: `Coin Metrics Community API · weekly, to ${fmtDate(P(M.now.t))}`,
        csv: seriesCsv('bitcoin-mvrv', [{ ...mv, name: 'Market value, US$ bn' }, { ...rv, name: 'Realised value, US$ bn' }, z], 'value'),
      });
      const chart = line(F.plot, {
        end: P(M.now.t), range: 'MAX',
        panels: [
          { h: 1, label: 'Market and realised value, US$, log scale', log: true, series: [{ ...mv, short: 'MV', color: '--s6' }, { ...rv, short: 'RV', color: '--s1' }], fmt: usdBn, yfmt: usdTick },
          { h: 1.3, label: 'MVRV Z-score', series: [{ ...z, short: 'Z', color: '--s2' }], base: 0, fmt: v => signed(v, 2), yfmt: v => num(v, 0),
            domain: vs => [Math.min(-2.4, Math.min(...vs) - 1.4), Math.max(...vs) + Math.max(1.2, Math.max(...vs) * 0.14)],
            zones: [{ lo: M.hot, color: '--loss', label: `Above ${M.hot}: overheated · last reached ${fmtMonth(P(M.last_hot))}`, short: `Above ${M.hot}: overheated` },
              { hi: M.cold, color: '--s3', label: 'Below 0: market value under realised value', short: 'Below 0: under realised value', at: 'bottom' }],
            dots: [...M.peaks.map(p => ({ t: P(p.t), v: p.v, color: '--s2', label: num(p.v, 1) })), ...lows] },
        ],
        height: W => Math.round(Math.max(400, Math.min(520, W * 0.9))),
        tipDate: t => 'Week to ' + fmtDate(t),
        endLabel: (r, v, f, small, p) => `${r.short} ${p.fmt(v)}`,
      });
      segmented(F.controls, [['3Y', '3Y'], ['5Y', '5Y'], ['10Y', '10Y'], ['MAX', 'Since 2011']], 'MAX', k => chart.setRange(k));
    }

    /* 2. Bitcoin's correlation with global M2, beside the Z-score. */
    const Q = CR.z_m2;
    if (Q) {
      const z2 = decode(Q.series[0]), co = decode(Q.series[1]);
      // Each spell of weeks below zero, to judge the current one against the past.
      const runs = []; let run = 0;
      co.v.forEach(x => { if (x < 0) run++; else { if (run) runs.push(run); run = 0; } });
      const cur = run, prevMax = Math.max(0, ...runs), c1 = co.v[co.v.length - 1], y0 = yr(co.t[0]);
      const title = cur >= 4 ? `Bitcoin has come apart from global M2: their 52-week correlation has been below zero for ${cur} weeks${cur > prevMax ? `, the longest spell since ${y0}` : ''}, and is ${signed(c1, 2)}`
        : `Bitcoin’s 52-week correlation with global M2 is ${signed(c1, 2)}; it has been above zero in ${num(Q.share_pos, 0)}% of weeks since ${y0}`;
      const F = figure(grid, {
        span: 'c6', title,
        sub: `Inspired by <a href="https://www.lynalden.com/bitcoin-a-global-liquidity-barometer/" target="_blank" rel="noopener"><i>Bitcoin: A Global Liquidity Barometer</i></a>, the September 2024 report Lyn Alden commissioned from Sam Callahan. It found that bitcoin moves with global money supply more consistently than other major assets, but that the link tends to break when the MVRV Z-score falls from a cycle high, as bitcoin’s own boom and bust takes over. The top panel is the Z-score, explained beside this chart. The bottom panel is the correlation of bitcoin’s weekly price with global M2 over the previous 52 weeks, both in logs: +1 means they rose and fell together over the year, −1 that they moved in opposite directions. Global M2 is the broad money of the United States, China, the euro area, Japan, the UK, Canada and Australia, in dollars at each week’s exchange rate. Since ${y0} the correlation has averaged ${num(Q.mean, 2)} and been above zero in ${num(Q.share_pos, 0)}% of weeks. Read it as a regime check, not a timing tool.`,
        source: `Coin Metrics; OECD broad money in US dollars at FRED exchange rates · weekly, to ${fmtDate(co.t[co.t.length - 1])}`,
        csv: seriesCsv('bitcoin-global-m2-correlation', [z2, co], 'value'),
      });
      const chart = line(F.plot, {
        end: co.t[co.t.length - 1], range: 'MAX', bands: Q.falls,
        panels: [
          { h: 1, label: 'MVRV Z-score', series: [{ ...z2, short: 'Z', color: '--s2' }], base: 0, fmt: v => signed(v, 2), yfmt: v => num(v, 0) },
          { h: 1.2, label: 'Correlation with global M2, 52 weeks', series: [{ ...co, short: '', color: '--s1', width: 2, fill: ['--gain', '--loss'] }], base: 0, domain: [-1, 1], fmt: v => signed(v, 2), yfmt: v => signed(v, 1),
            dots: [{ t: P(Q.low.t), v: Q.low.v, color: '--s1', label: `Lowest ${signed(Q.low.v, 2)}, ${fmtMonth(P(Q.low.t))}`, side: P(Q.low.t) > co.t[0] + (co.t[co.t.length - 1] - co.t[0]) / 2 ? 'left' : 'right' }] },
        ],
        height: W => Math.round(Math.max(400, Math.min(520, W * 0.9))),
        tipDate: t => 'Week to ' + fmtDate(t),
        endLabel: (r, v, f, small, p) => `${r.short} ${p.fmt(v)}`.trim(),
      });
      h('div', { class: 'ckey' }, F.plot).innerHTML = `<span><i class="sq" style="--c:var(--c2)"></i>Shaded: from each cycle high of the Z-score to the low that followed</span><span>Average correlation in those falls ${num(Q.avg_fall, 2)}; at other times ${num(Q.avg_other, 2)}</span>`;
      segmented(F.controls, [['5Y', '5Y'], ['10Y', '10Y'], ['MAX', `Since ${y0}`]], 'MAX', k => chart.setRange(k));
    }

    /* 3. ETH/BTC, with both coins indexed. */
    if (E) {
      const [ra, mn, bt, et] = E.series.map(decode);
      const F = figure(grid, {
        span: 'c6', title: '',
        sub: 'How many bitcoin one ether buys, against its mean over the previous 52 weeks (dashed), with both coins below indexed to 100 at the start of the range. The ratio is the clearest gauge of risk appetite inside crypto: a rising ETH/BTC means money is moving out along the risk curve, from bitcoin into ether and smaller tokens; a falling ratio means it is retreating into bitcoin. The mean spans 365 days, as crypto trades every day.',
        source: `Yahoo Finance (BTC-USD, ETH-USD) · weekly closes to ${fmtDate(ra.t[ra.t.length - 1])}`,
        csv: seriesCsv('eth-btc', [ra, mn, bt, et], 'value'),
      });
      let rk = '2Y';
      const chart = line(F.plot, {
        end: ra.t[ra.t.length - 1], range: rk,
        panels: [
          { h: 1.2, label: 'Ether price in bitcoin', series: [{ ...ra, short: 'ETH/BTC', color: '--s6' }, { ...mn, short: '52-wk mean', color: '--mut', dash: '5 4', width: 1.5 }], fmt: v => v.toFixed(4), yfmt: v => v.toFixed(3) },
          { h: 1, label: 'Indexed to 100 at the start of the range', rebase: true, series: [{ ...bt, short: 'BTC', color: '--s2' }, { ...et, short: 'ETH', color: '--s1' }], fmt: v => pct(v - 100, 1), yfmt: String },
        ],
        height: W => Math.round(Math.max(380, Math.min(480, W * 0.84))),
        tipDate: t => 'Week to ' + fmtDate(t),
        tipfmt: (v, raw, p) => p.rebase ? `${pct(v - 100, 1)} · $${num(raw, 0)}` : p.fmt(v),
        endLabel: (r, v, f, small, p) => p.rebase ? `${r.short} ${pct(v - 100, 0)}` : `${r.short} ${p.fmt(v)}`,
      });
      const retitle = () => {
        const { tStart } = chart.visible();
        const at = (r, t) => r.v[Math.max(0, atOrBefore(r.t, t))], end = r => r.v[r.v.length - 1];
        const r1 = end(ra), m1 = end(mn), e = (end(et) / at(et, tStart) - 1) * 100, b = (end(bt) / at(bt, tStart) - 1) * 100;
        const per = rk === 'MAX' ? `since ${yr(ra.t[0])}` : `over ${PERIOD[rk]}`;
        const ud = x => `${x >= 0 ? 'up' : 'down'} ${a1(x)}%`;
        F.title.textContent = `ETH/BTC is ${r1.toFixed(4)}, ${r1 >= m1 ? 'above' : 'below'} its 52-week mean of ${m1.toFixed(4)}; ${per} ether is ${ud(e)} and bitcoin ${ud(b)}`;
      };
      segmented(F.controls, [['1Y', '1Y'], ['2Y', '2Y'], ['5Y', '5Y'], ['MAX', `Since ${yr(ra.t[0])}`]], rk, k => { rk = k; chart.setRange(k); retitle(); });
      retitle();
    }

    /* 4. Bitcoin against global M2. */
    const BM = CR.btc_m2;
    if (BM) {
      const bt = decode(BM.series[0]), m2 = decode(BM.series[1]);
      const cb = change(bt, '1Y', bt.t[bt.t.length - 1]), cm = change(m2, '1Y', m2.t[m2.t.length - 1]);
      // Bitcoin's deepest fall below its previous peak (weekly closes) within each shaded spell.
      const dds = BM.spells.map(([a, b]) => {
        let peak = 0, worst = 0;
        bt.t.forEach((t, i) => { if (t <= P(b)) { peak = Math.max(peak, bt.v[i]); if (t >= P(a)) worst = Math.min(worst, bt.v[i] / peak - 1); } });
        return Math.abs(worst * 100);
      });
      const lo = Math.min(...dds), hi = Math.max(...dds);
      const F = figure(grid, {
        span: 'c6',
        title: cm && cb ? `Global M2 has ${cm.pct >= 0 ? 'grown' : 'shrunk'} ${a1(cm.pct)}% in dollars over the past year, to $${num(m2.v[m2.v.length - 1], 1)} trillion; bitcoin has ${cb.pct >= 0 ? 'risen' : 'fallen'} ${a1(cb.pct)}%` : 'Bitcoin and global M2',
        sub: `Bitcoin’s price on a log scale, where equal distances are equal percentage moves, above global M2: the broad money of the United States, China, the euro area, Japan, the UK, Canada and Australia, converted to dollars at each week’s exchange rate (OECD and FRED data). Because it is counted in dollars, global M2 moves with the exchange rate as well as with money creation: a strong dollar shrinks the other six economies’ money once converted. Shaded: each spell of two months or more in which global M2 was lower in dollars than a year earlier. ${BM.spells.length ? `In ${BM.spells.length === 1 ? 'that spell' : `each of the ${word(BM.spells.length)}`} bitcoin fell at least ${num(lo, 0)}% below its previous peak (as far as ${num(hi, 0)}%), on weekly closes. ` : ''}Rising liquidity has not guaranteed a rising bitcoin, though: the two can part for a year or more, as the correlation chart shows.`,
        source: `Coin Metrics; OECD broad money in US dollars at FRED exchange rates · weekly, to ${fmtDate(bt.t[bt.t.length - 1])}`,
        csv: seriesCsv('bitcoin-global-m2', [bt, { ...m2, name: 'Global M2, US$ trillion' }], 'value'),
      });
      const chart = line(F.plot, {
        end: bt.t[bt.t.length - 1], range: 'MAX', bands: BM.spells,
        panels: [
          { h: 1.3, label: 'Bitcoin, US$, log scale', log: true, series: [{ ...bt, short: 'BTC', color: '--s2' }], fmt: v => '$' + num(v, 0), yfmt: k$ },
          { h: 1, label: 'Global M2, US$ trillion', series: [{ ...m2, short: 'M2', color: '--s1' }], fmt: v => '$' + num(v, 1) + 'tn', yfmt: v => '$' + v },
        ],
        height: W => Math.round(Math.max(380, Math.min(480, W * 0.84))),
        tipDate: t => 'Week to ' + fmtDate(t),
        endLabel: (r, v, f, small, p) => `${r.short} ${p.fmt(v)}`,
      });
      h('div', { class: 'ckey' }, F.plot).innerHTML = '<span><i class="sq" style="--c:var(--c2)"></i>Shaded: global M2 below its level a year earlier, for two months or more</span>';
      segmented(F.controls, [['3Y', '3Y'], ['5Y', '5Y'], ['10Y', '10Y'], ['MAX', `Since ${yr(bt.t[0])}`]], 'MAX', k => chart.setRange(k));
    }
  }

  /* ── Liquidity and positioning ───────────────────── */
  function liquidity() {
    const LQ = DATA.liquidity; if (!LQ) return;
    const yr = t => new Date(t).getUTCFullYear();
    const lastT = r => r.t[r.t.length - 1], lastV = r => r.v[r.v.length - 1];
    // US$ billion, written as $1.2tn, $849bn, $8.3bn or $120m.
    const bn = v => { const a = Math.abs(v), m = v < 0 && a >= 0.0005 ? '−' : ''; return m + (a >= 1000 ? `$${num(a / 1000, 2)}tn` : a >= 10 ? `$${num(a, 0)}bn` : a >= 1 ? `$${num(a, 1)}bn` : `$${num(a * 1000, 0)}m`); };
    const bnTick = v => { const a = Math.abs(v), m = v < 0 ? '−' : ''; return m + (a >= 1000 ? `$${num(a / 1000, a % 1000 ? 1 : 0)}tn` : a >= 1 || a === 0 ? `$${num(a, 0)}bn` : `$${num(a * 1000, 0)}m`); };
    const monthTick = (i, c) => {
      const d = new Date(c[i].t), m = d.getUTCMonth();
      if (i && new Date(c[i - 1].t).getUTCMonth() === m) return null;
      const span = (c[c.length - 1].t - c[0].t) / DAY, step = span > 400 ? 3 : 1;
      if (m % step || (i === 0 && d.getUTCDate() > 8)) return null;
      return m === 0 ? String(d.getUTCFullYear()) : MON[m];
    };
    const N = LQ.netliq && Object.fromEntries(LQ.netliq.series.map(r => [r.id, decode(r)]));
    const SW = LQ.swaps && decode(LQ.swaps), RP = LQ.repo && decode(LQ.repo), SO = LQ.sofr_iorb && decode(LQ.sofr_iorb);
    const EF = LQ.effr_iorb && decode(LQ.effr_iorb), VOL = LQ.repo_volume && decode(LQ.repo_volume);
    const RS = LQ.reserves && { ratio: decode(LQ.reserves.ratio), level: decode(LQ.reserves.level) };
    const CT = LQ.cot;
    // Where the latest reserves reading stands: the lowest (or highest) since the last month
    // that was as low (or high), when that is more than a year back; else against a year earlier.
    const standing = r => {
      const n = r.v.length - 1, x = r.v[n];
      let lo = -1, hi = -1;
      for (let i = n - 1; i >= 0 && (lo < 0 || hi < 0); i--) { if (lo < 0 && r.v[i] <= x) lo = i; if (hi < 0 && r.v[i] >= x) hi = i; }
      if (lo < 0) return `the lowest since the series began in ${monthName(r.t[0])}`;
      if (hi < 0) return `the highest since the series began in ${monthName(r.t[0])}`;
      if (r.t[n] - r.t[lo] > 366 * DAY) return `the lowest since ${monthName(r.t[lo])}`;
      if (r.t[n] - r.t[hi] > 366 * DAY) return `the highest since ${monthName(r.t[hi])}`;
      const y = r.v[Math.max(0, atOrBefore(r.t, anchor(r.t[n], '1Y')))];
      return `against ${a1(y)}% a year earlier`;
    };
    // Each market's name inside a sentence.
    const NAMEIN = { spx: 'the S&P 500', ust: 'Treasuries', dxy: 'the dollar index', jpy: 'the yen', wti: 'crude oil', gold: 'gold' };
    const MK = CT ? CT.markets.map(m => ({ ...m, pct: decode(m.pct), z: decode(m.z) })) : [];

    // The section's lead: liquidity, funding and the most stretched position.
    const parts = [];
    let netNow = null;
    if (N) {
      netNow = lastV(N.net);
      const y1 = N.net.v[Math.max(0, atOrBefore(N.net.t, anchor(lastT(N.net), '1Y')))];
      parts.push(`<b>US net liquidity was $${num(netNow / 1000, 2)} trillion on ${longDay(lastT(N.net))}</b>, ${bn(Math.abs(netNow - y1))} ${netNow >= y1 ? 'more' : 'less'} than a year earlier.`);
    }
    if (RS) parts.push(`Bank reserves covered ${a1(lastV(RS.ratio))}% of a day’s Fedwire payments in ${MONTHS[new Date(lastT(RS.ratio)).getUTCMonth()]}, ${standing(RS.ratio)}.`);
    if (SW && RP) parts.push(`Foreign central banks owed ${bn(lastV(SW))} on the Fed’s swap lines on ${longDay(lastT(SW))}, and banks borrowed ${bn(lastV(RP))} from its repo facility on ${longDay(lastT(RP))}.`);
    const zNow = MK.map(m => ({ m, z: lastV(m.z) })).sort((a, b) => Math.abs(b.z) - Math.abs(a.z));
    if (zNow.length) parts.push(`Of six futures markets, speculators’ positioning is most stretched in ${NAMEIN[zNow[0].m.id]}, ${signed(zNow[0].z, 1)} standard deviations from its three-year average.`);
    const grid = section('liquidity', 'Liquidity and positioning', parts.join(' '), netNow != null ? `Net liquidity $${num(netNow / 1000, 2)}tn` : 'Funding and positioning');

    /* 1. Net liquidity against the S&P 500, in stacked panels. */
    if (N) {
      const net = { ...N.net, id: 'net', name: 'Net liquidity', short: '', v: N.net.v.map(x => x / 1000) };
      const spx = { ...N.spx, id: 'spx', name: 'S&P 500', short: '' };
      const ip = net.v.indexOf(Math.max(...net.v));
      const tn = v => '$' + v.toFixed(2) + 'tn';
      const F = figure(grid, {
        span: 'c7', title: '',
        sub: 'The dollars the Fed’s balance sheet leaves in the financial system. The Fed’s total assets create bank reserves; money the Treasury keeps in its account at the Fed, and cash that money funds park at the Fed’s overnight reverse repo facility, take them back out. What is left, <b>net liquidity</b>, is a widely watched gauge of the liquidity behind risk assets, because it moved closely with the S&P 500 through much of 2020–23. The two can part for long spells, so read it as the backdrop rather than a timing signal. Net liquidity is the Fed’s total assets less the Treasury General Account less the reverse repo facility, each Wednesday; the S&P 500 is its close on the same day. The chart beside it splits each week’s change into those three parts.',
        source: `FRED (WALCL, WTREGEN, RRPONTSYD); Yahoo Finance · Wednesdays, to ${fmtDate(lastT(net))}`,
        csv: seriesCsv('us-net-liquidity', [{ ...net, name: 'Net liquidity, US$ tn' }, { ...N.fed, name: 'Fed total assets, US$ bn' }, { ...N.tga, name: 'Treasury General Account, US$ bn' }, { ...N.rrp, name: 'Overnight reverse repo, US$ bn' }, spx], 'value'),
      });
      let rk = '3Y';
      const chart = line(F.plot, {
        end: lastT(net), range: rk,
        panels: [
          { h: 1, label: 'Net liquidity, US$ trillion', series: [{ ...net, color: '--s1' }], fmt: tn, yfmt: v => '$' + num(v, 1) + 'tn',
            dots: [{ t: net.t[ip], v: net.v[ip], color: '--s1', label: `Peak ${tn(net.v[ip])}, ${fmtMonth(net.t[ip])}` }] },
          { h: 1, label: 'S&P 500', series: [{ ...spx, color: '--s2' }], fmt: v => num(v, 0), yfmt: v => num(v, 0) },
        ],
        height: W => Math.round(Math.max(400, Math.min(500, W * 0.74))),
        tipDate: t => 'Wednesday ' + fmtDate(t),
        endLabel: (r, v, f, small, p) => p.fmt(v),
      });
      const retitle = () => {
        const { tStart } = chart.visible();
        const at = (r, t) => r.v[Math.max(0, atOrBefore(r.t, t))];
        const dn = (lastV(net) - at(net, tStart)) * 1000, ds = (lastV(spx) / at(spx, tStart) - 1) * 100;
        const per = rk === 'MAX' ? `since ${yr(net.t[0])}` : `over ${PERIOD[rk]}`;
        F.title.textContent = `Net liquidity is ${tn(lastV(net))}: ${per} it has ${dn >= 0 ? 'risen' : 'fallen'} ${bn(Math.abs(dn))}, while the S&P 500 has ${ds >= 0 ? 'risen' : 'fallen'} ${a0(ds)}%`;
      };
      segmented(F.controls, [['1Y', '1Y'], ['3Y', '3Y'], ['5Y', '5Y'], ['MAX', `Since ${yr(net.t[0])}`]], rk, k => { rk = k; chart.setRange(k); retitle(); });
      retitle();

      /* 2. What moved it: each week's change, by part. */
      const dif = (r, sgn = 1) => r.v.map((x, i) => i ? sgn * (x - r.v[i - 1]) : null);
      const dFed = dif(N.fed), dTga = dif(N.tga, -1), dRrp = dif(N.rrp, -1), dNet = dif(N.net);
      const tEnd = lastT(N.net);
      const from = k => Math.max(1, N.net.t.length - k);     // the last k weekly changes
      const cut = k => {
        const i0 = from(k), ts = N.net.t.slice(i0);
        return [ts.map(tt => ({ t: tt, label: fmtDay(tt), tip: 'Week to Wednesday ' + fmtDate(tt) })),
          [{ id: 'fed', name: 'Fed’s assets', color: '--s1', v: dFed.slice(i0) },
            { id: 'tga', name: 'Treasury’s cash, inverted', color: '--s5', v: dTga.slice(i0) },
            { id: 'rrp', name: 'Reverse repo, inverted', color: '--s3', v: dRrp.slice(i0) }],
          [{ name: 'Change in net liquidity', color: '--ink', kind: 'dot', v: dNet.slice(i0) }]];
      };
      const sum = (a, i0) => a.slice(i0).reduce((x, y) => x + (y || 0), 0);
      const F2 = figure(grid, {
        span: 'c5', title: '',
        sub: 'Each week’s change in net liquidity, US$ billion, split into its three parts, which add up to the dot. <b>Blue</b>: the Fed’s total assets, which grow when it buys securities or lends and shrink as it lets them run off. <b>Gold</b>: the Treasury’s account at the Fed, inverted, since a rise drains reserves; tax dates and heavy debt issuance move it most. <b>Teal</b>: the overnight reverse repo facility, inverted for the same reason. Since 2023 most of the weekly swings have come from the Treasury’s cash, not from the Fed.',
        source: `FRED (WALCL, WTREGEN, RRPONTSYD) · Wednesdays, to ${fmtDate(tEnd)}`,
        csv: () => csv('us-net-liquidity-changes', ['week_to', 'fed_assets_bn', 'treasury_cash_inverted_bn', 'reverse_repo_inverted_bn', 'net_change_bn'],
          N.net.t.slice(1).map((tt, j) => [iso(tt), dFed[j + 1], dTga[j + 1], dRrp[j + 1], dNet[j + 1]])),
      });
      let k2 = 26;
      const [c0, s0, o0] = cut(k2);
      const C = columns(F2.plot, { cats: c0, series: s0, overlay: o0, legendOverlay: true, fmt: v => (v >= 0 ? '+' : '−') + bn(Math.abs(v)), yfmt: v => (v > 0 ? '+' : '') + num(v, 0), label: 'US$ billion', tick: monthTick,
        height: W => Math.round(Math.max(360, Math.min(450, W * 0.9))) });
      const retitle2 = () => {
        const i0 = from(k2), weeks = N.net.t.length - i0;
        const c = { fed: sum(dFed, i0), tga: sum(dTga, i0), rrp: sum(dRrp, i0) }, net = sum(dNet, i0);
        const say = { fed: `the Fed’s assets ${c.fed >= 0 ? 'grew' : 'shrank'} ${bn(Math.abs(c.fed))}`, tga: `the Treasury’s cash ${c.tga <= 0 ? 'rose' : 'fell'} ${bn(Math.abs(c.tga))}`, rrp: `the reverse repo ${c.rrp <= 0 ? 'took in' : 'released'} ${bn(Math.abs(c.rrp))}` };
        const lead = Object.keys(c).filter(k => Math.sign(c[k]) === Math.sign(net)).sort((a, b) => Math.abs(c[b]) - Math.abs(c[a]))[0];
        F2.title.textContent = Math.abs(net) < 1 ? `Net liquidity was little changed over ${weeks} weeks: ${say.fed}, and ${say.tga}`
          : `Net liquidity ${net >= 0 ? 'rose' : 'fell'} ${bn(Math.abs(net))} over ${weeks} weeks, mainly because ${say[lead]}`;
      };
      segmented(F2.controls, [[13, '13W'], [26, '26W'], [52, '52W']], k2, k => { k2 = k; C.set(...cut(k)); retitle2(); }, 'Range');
      retitle2();
    }

    /* 3–4. Are reserves still ample? Their quantity against payments, and their price. */
    if (RS) {
      const ra = RS.ratio, lv = RS.level, t1 = lastT(ra);
      const ilo = ra.v.indexOf(Math.min(...ra.v)), ihi = ra.v.indexOf(Math.max(...ra.v));
      const i19 = ra.t.findIndex(t => iso(t).startsWith('2019-09'));
      const F = figure(grid, {
        span: 'c7',
        title: `Bank reserves covered ${a1(lastV(ra))}% of a day’s Fedwire payments in ${monthName(t1)}, ${standing(ra)}; they stood at $${num(lastV(lv), 2)} trillion on ${fmtDay(lastT(lv))}`,
        sub: `Are reserves becoming scarce? Banks settle payments with one another in reserves, the money they hold at the Fed, so the amount they need grows with the payments they make. <b>Top</b>: each month’s average reserves as a share of the average day’s payments over Fedwire, the Fed’s own payment system, from ${monthName(ra.t[0])}, when its monthly figures begin. <b>Bottom</b>: reserves in US$ trillion, the average of each week to Wednesday. As the share falls, banks have less room to spare and start to bid up overnight rates, which the chart beside this one tracks.${i19 >= 0 ? ` In September 2019 the share fell to ${a1(ra.v[i19])}% and repo rates spiked, and the Fed began adding reserves again.` : ''}`,
        source: `FRED WRESBAL (Federal Reserve H.4.1); Federal Reserve Financial Services, Fedwire Funds statistics · reserves to ${fmtDate(lastT(lv))}, payments to ${monthName(t1)}`,
        csv: seriesCsv('us-bank-reserves', [{ ...ra, name: 'Reserves, % of average daily Fedwire payments' }, { ...lv, name: 'Reserve balances, US$ tn' }], 'value'),
      });
      const chart = line(F.plot, {
        end: lastT(lv), range: 'MAX',
        panels: [
          { h: 1.2, label: 'Reserves as a share of a day’s Fedwire payments', fmt: v => a1(v) + '%', yfmt: v => num(v, 0) + '%',
            series: [{ ...ra, id: 'ra', name: 'Share of a day’s payments', short: '', color: '--s3', width: 2 }],
            dots: [ilo, ihi].filter(i => i < ra.v.length - 1).map(i => ({ t: ra.t[i], v: ra.v[i], color: '--s3', label: `${i === ilo ? 'Low' : 'Peak'} ${a1(ra.v[i])}%, ${fmtMonth(ra.t[i])}`, below: i === ilo })) },
          { h: 1, label: 'Reserve balances, US$ trillion', fmt: v => '$' + num(v, 2) + 'tn', yfmt: v => '$' + num(v, 1) + 'tn',
            series: [{ ...lv, id: 'lv', name: 'Reserves', short: '', color: '--s1', width: 1.8 }] },
        ],
        height: W => Math.round(Math.max(400, Math.min(470, W * 0.7))),
        tipDate: t => fmtDate(t),
        endLabel: (r, v, f, small, p) => p.fmt(v),
      });
      segmented(F.controls, [['1Y', '1Y'], ['3Y', '3Y'], ['5Y', '5Y'], ['10Y', '10Y'], ['MAX', `Since ${yr(ra.t[0])}`]], 'MAX', k => chart.setRange(k), 'Range');
    }
    if (SO) {
      const y1 = yr(lastT(SO)), days = y => SO.t.filter((t, i) => yr(t) === y && SO.v[i] > 0).length;
      const gap = v => v > 0 ? `${a0(v)} bp above` : v < 0 ? `${a0(v)} bp below` : 'level with';
      const s1 = lastV(SO), e1 = EF && lastV(EF);
      // The median gap of the fed funds rate in a span of days.
      const med = (t0, t1) => { const a = EF.v.filter((v, i) => EF.t[i] > t0 && EF.t[i] <= t1).sort((x, y) => x - y); return a.length ? a[Math.floor(a.length / 2)] : null; };
      const mThen = EF && med(Date.UTC(y1 - 3, 11, 31), Date.UTC(y1 - 2, 11, 31)), mNow = EF && med(anchor(lastT(EF), '3M'), lastT(EF));
      const F = figure(grid, {
        span: 'c5',
        title: `SOFR was ${gap(s1)} the Fed’s rate on reserves on ${fmtDay(lastT(SO))}${EF ? `, fed funds ${gap(e1)}${lastT(EF) !== lastT(SO) ? ` on ${fmtDay(lastT(EF))}` : ''}` : ''}; SOFR has been above on ${days(y1)} days this year, against ${days(y1 - 1)} in ${y1 - 1} and ${days(y1 - 2)} in ${y1 - 2}`,
        sub: `Two overnight rates less the interest the Fed pays banks on their reserves (IORB; IOER before ${fmtDate(P(LQ.sofr_iorb.iorb_start))}), in basis points, each business day. <b>SOFR</b> is the rate on overnight loans backed by Treasuries; the <b>fed funds rate</b>, the Fed’s policy target, is the rate on unsecured overnight loans to banks. While reserves are plentiful, lenders that cannot earn IORB themselves, money funds and the Federal Home Loan Banks among them, lend below it, so both rates sit under IORB. When they climb towards it or above, cash has grown scarce enough that banks would rather lend it than hold reserves: the sign that reserves are no longer ample, which the Fed watches in deciding how far to shrink its balance sheet.${mThen != null && mNow != null ? ` Fed funds traded a median ${signed(mThen, 0)} bp from IORB in ${y1 - 2}, against ${signed(mNow, 0)} bp over the past three months.` : ''} Shaded: SOFR above IORB. In September 2019 SOFR reached ${num(Math.max(...SO.v), 0)} bp above, which the full range shows.`,
        source: `FRED (SOFR and EFFR, New York Fed; IORB and IOER, Federal Reserve) · daily, to ${fmtDate(lastT(SO))}`,
        csv: seriesCsv('overnight-rates-less-iorb', [{ ...SO, name: 'SOFR less IORB, bp' }, ...(EF ? [{ ...EF, name: 'EFFR less IORB, bp' }] : [])], 'value'),
      });
      const chart = line(F.plot, {
        end: lastT(SO), range: '3Y',
        panels: [{ h: 1, label: 'Less interest on reserves, basis points', base: 0, fmt: v => signed(v, 0) + ' bp', yfmt: v => (v > 0 ? '+' : '') + num(v, 0),
          zones: [{ lo: 0, color: '--loss', opacity: 0.07, label: 'Above: reserves scarce', at: 'top' }],
          series: [{ ...SO, id: 'so', name: 'SOFR', short: 'SOFR', color: '--s6', width: 1.1, fill: ['--loss', null], fillOpacity: 0.22 },
            ...(EF ? [{ ...EF, id: 'ef', name: 'Fed funds', short: 'Fed funds', color: '--s1', width: 2.4 }] : [])] }],
        height: W => Math.round(Math.max(400, Math.min(470, W * 0.98))),
        tipDate: t => fmtDate(t),
        endLabel: (r, v, f, small) => small ? signed(v, 0) : `${r.short} ${signed(v, 0)} bp`,
      });
      segmented(F.controls, [['6M', '6M'], ['1Y', '1Y'], ['3Y', '3Y'], ['MAX', `Since ${yr(SO.t[0])}`]], '3Y', k => chart.setRange(k));
    }

    /* 5–6. Dollar-funding stress: swap lines and the repo facility. */
    if (SW) {
      const pk = [...LQ.swaps.peaks].sort((a, b) => b.v - a.v).slice(0, 2).sort((a, b) => P(a.t) - P(b.t));
      const F = figure(grid, {
        span: 'c6',
        title: `Foreign central banks owed ${bn(lastV(SW))} on the Fed’s swap lines on ${fmtDay(lastT(SW))}, against ${list(pk.map(p => `${bn(p.v)} in ${fmtMonth(P(p.t))}`))}`,
        sub: `Dollars the Fed has lent to other central banks, among them the ECB, the Bank of Japan and the Swiss National Bank, through its standing swap lines; they lend them on to banks at home that cannot raise dollars in the market. Use is close to zero in normal times and jumps when offshore dollar funding seizes up: ${list(LQ.swaps.peaks.map(p => `${bn(p.v)} in ${fmtMonth(P(p.t))}`))}. That makes it one of the clearest early signs of a dollar shortage abroad. Amount outstanding each Wednesday, US$ billion. The full range shows the crises; the shorter ones show the small weekly operations of quiet times.`,
        source: `FRED SWPT (Federal Reserve H.4.1) · Wednesdays, to ${fmtDate(lastT(SW))}`,
        csv: seriesCsv('fed-swap-lines', [{ ...SW, name: 'Central bank liquidity swaps, US$ bn' }], 'value'),
      });
      const chart = line(F.plot, {
        end: lastT(SW), range: 'MAX',
        panels: [{ h: 1, label: 'Lent to foreign central banks, US$ billion', base: 0, fmt: bn, yfmt: bnTick, domain: vs => [0, Math.max(...vs) * 1.1 || 1],
          series: [{ ...SW, id: 'sw', name: 'Swap lines', short: '', color: '--s4', fill: ['--s4', null], fillOpacity: 0.16 }],
          dots: LQ.swaps.peaks.map(p => ({ t: P(p.t), v: p.v, color: '--s4', label: `${bn(p.v)}, ${fmtMonth(P(p.t))}` })) }],
        height: W => Math.round(Math.max(320, Math.min(420, W * 0.66))),
        tipDate: t => 'Wednesday ' + fmtDate(t),
        endLabel: (r, v) => bn(v),
      });
      segmented(F.controls, [['1Y', '1Y'], ['5Y', '5Y'], ['MAX', `Since ${yr(SW.t[0])}`]], 'MAX', k => chart.setRange(k));
    }
    if (RP) {
      const srf = P(LQ.repo.srf_start), t1 = lastT(RP);
      // The largest day in the past month, and the last day before it that was as large.
      const i30 = Math.max(0, atOrBefore(RP.t, t1 - 31 * DAY) + 1);
      let im = i30; for (let i = i30; i < RP.v.length; i++) if (RP.v[i] > RP.v[im]) im = i;
      let ib = -1; for (let i = im - 1; i >= 0; i--) if (RP.v[i] >= RP.v[im]) { ib = i; break; }
      const sp = LQ.repo.srf_peak;
      const title = RP.v[im] >= 10
        ? `Banks borrowed ${bn(RP.v[im])} from the Fed’s Standing Repo Facility on ${fmtDay(RP.t[im])}, ${ib >= 0 ? `the most since ${fmtDate(RP.t[ib])}` : 'a record'}; on ${fmtDay(t1)} they took ${bn(lastV(RP))}`
        : `Banks took ${bn(lastV(RP))} from the Fed’s Standing Repo Facility on ${fmtDay(t1)}; its busiest day was ${fmtDate(P(sp.t))}, at ${bn(sp.v)}`;
      const F = figure(grid, {
        span: 'c6', title,
        sub: `What banks and dealers borrowed overnight from the Fed against Treasury and agency collateral, US$ billion. Since July 2021 the <b>Standing Repo Facility</b> has offered this every day at a set rate, the top of the fed funds range, so it is used only when cash in the private repo market costs more: take-up is a direct reading of a cash shortage, most often at month-, quarter- and year-ends. Its busiest day was ${fmtDate(P(sp.t))}, at ${bn(sp.v)}. Shaded: before the facility, when the Fed ran temporary operations after repo rates spiked in September 2019 and through March 2020, peaking at ${bn(LQ.repo.peak.v)} outstanding on ${fmtDate(P(LQ.repo.peak.t))}. Amount outstanding on each operation day, including term loans not yet repaid.`,
        source: `Federal Reserve Bank of New York, Markets Data API · operation days, to ${fmtDate(t1)}`,
        csv: seriesCsv('fed-repo-operations', [{ ...RP, name: 'Repo outstanding, US$ bn' }], 'value'),
      });
      const chart = line(F.plot, {
        end: t1, range: 'MAX', bands: [[iso(RP.t[0]), LQ.repo.srf_start]],
        panels: [{ h: 1, label: 'Borrowed from the Fed in repo, US$ billion', base: 0, fmt: bn, yfmt: bnTick, domain: vs => [0, Math.max(...vs) * 1.1 || 1],
          series: [{ ...RP, id: 'rp', name: 'Repo', short: '', color: '--s4', width: 1.6, fill: ['--s4', null], fillOpacity: 0.2 }],
          dots: [{ t: P(LQ.repo.peak.t), v: LQ.repo.peak.v, color: '--s4', label: `${bn(LQ.repo.peak.v)}, ${fmtMonth(P(LQ.repo.peak.t))}` },
            { t: P(sp.t), v: sp.v, color: '--s4', label: `${bn(sp.v)}, ${fmtMonth(P(sp.t))}` }] }],
        height: W => Math.round(Math.max(320, Math.min(420, W * 0.66))),
        tipDate: t => fmtDate(t),
        endLabel: (r, v) => bn(v),
      });
      h('div', { class: 'ckey' }, F.plot).innerHTML = '<span><i class="sq" style="--c:var(--c2)"></i>Shaded: temporary operations, before the standing facility of July 2021</span>';
      segmented(F.controls, [['1Y', '1Y'], ['3Y', '3Y'], ['MAX', `Since ${yr(RP.t[0])}`]], 'MAX', k => chart.setRange(k));
    }

    /* 7–8. The Treasury basis trade, and the repo that funds it. */
    if (CT) {
      const lev = decode(CT.basis.lev), am = decode(CT.basis.am);
      const l1 = lastV(lev), ilo = lev.v.indexOf(Math.min(...lev.v)), a1 = lastV(am);
      const yAgo = lev.v[Math.max(0, atOrBefore(lev.t, anchor(lastT(lev), '1Y')))];
      const F = figure(grid, {
        span: 'c7',
        title: ilo === lev.v.length - 1 ? `Leveraged funds are net short a record ${bn(-l1)} of Treasury futures, the hedge-fund basis trade; asset managers hold ${bn(a1)} of net longs`
          : `Leveraged funds were net short ${bn(-l1)} of Treasury futures on ${fmtDay(lastT(lev))}, against ${bn(-yAgo)} a year earlier and a record ${bn(-lev.v[ilo])} in ${fmtMonth(lev.t[ilo])}`,
        sub: 'Net positions in Treasury futures at face value, summed across the 2-year, 5-year, 10-year, Ultra 10-year, bond and Ultra bond contracts (a 2-year contract is $200,000, the rest $100,000). Hedge funds sell futures against Treasuries they buy in the cash market with borrowed money, to earn the small gap between the two prices: the <b>basis trade</b>. Their net short, “leveraged funds” in the CFTC’s Traders in Financial Futures report, is the best public gauge of its size. Asset managers take the other side, buying futures as a cheap way to hold duration. The trade runs on repo funding at high leverage, so a funding squeeze can force it to unwind all at once, as in March 2020; that is why the Fed and regulators watch it.',
        source: `CFTC Commitments of Traders, Traders in Financial Futures, futures only · positions on Tuesdays, to ${fmtDate(lastT(lev))}`,
        csv: seriesCsv('treasury-futures-positioning', [{ ...lev, name: 'Leveraged funds net, US$ bn' }, { ...am, name: 'Asset managers net, US$ bn' }], 'value'),
      });
      const chart = line(F.plot, {
        end: lastT(lev), range: 'MAX',
        panels: [{ h: 1, label: 'Net long (+) or short (−), US$ billion at face value', base: 0, fmt: bn, yfmt: bnTick,
          series: [{ ...am, id: 'am', name: 'Asset managers', short: 'Asset managers', color: '--s1', fill: ['--s1', null], fillOpacity: 0.12 },
            { ...lev, id: 'lev', name: 'Leveraged funds', short: 'Leveraged funds', color: '--s2', fill: [null, '--s2'], fillOpacity: 0.16 }],
          dots: [{ t: lev.t[ilo], v: lev.v[ilo], color: '--s2', label: `Record ${bn(lev.v[ilo])}, ${fmtMonth(lev.t[ilo])}`, below: true }] }],
        height: W => Math.round(Math.max(340, Math.min(440, W * 0.62))),
        tipDate: t => 'Tuesday ' + fmtDate(t),
        endLabel: (r, v, f, small) => small ? bn(v) : `${r.short} ${bn(v)}`,
      });
      segmented(F.controls, [['3Y', '3Y'], ['5Y', '5Y'], ['10Y', '10Y'], ['MAX', `Since ${yr(lev.t[0])}`]], 'MAX', k => chart.setRange(k));
    }
    if (VOL) {
      const v1 = lastV(VOL), t1 = lastT(VOL), ipk = VOL.v.indexOf(Math.max(...VOL.v));
      // The average day over the past month, against the same month a year earlier: single days jump at month-ends.
      const avg = (a, b) => { const x = VOL.v.filter((v, i) => VOL.t[i] > a && VOL.t[i] <= b); return x.reduce((p, q) => p + q, 0) / x.length; };
      const mNow = avg(anchor(t1, '1M'), t1), t0 = anchor(t1, '1Y'), mThen = avg(anchor(t0, '1M'), t0), g = (mNow / mThen - 1) * 100;
      const F = figure(grid, {
        span: 'c5',
        title: `Overnight repo against Treasuries averaged ${bn(mNow)} a day over the past month, ${a0(g)}% ${g >= 0 ? 'more' : 'less'} than a year earlier; ` +
          (ipk === VOL.v.length - 1 ? `${fmtDay(t1)} was a record, ${bn(v1)}` : `the record day was ${bn(VOL.v[ipk])}, on ${fmtDate(VOL.t[ipk])}`),
        sub: `The value of overnight repo loans against Treasury collateral that the New York Fed uses to set SOFR, each business day, US$ billion: tri-party repo, the Fixed Income Clearing Corporation’s general collateral repo, and bilateral repo it clears. Money market funds are the main lenders. The borrowers are dealers and, through them, hedge funds financing the Treasuries they hold, among them the cash leg of the basis trade in the chart beside this one, so its growth is one measure of the leverage in the Treasury market. The first day, ${fmtDate(VOL.t[0])}, counted ${bn(VOL.v[0])}.`,
        source: `FRED SOFRVOL (Federal Reserve Bank of New York) · business days, to ${fmtDate(t1)}`,
        csv: seriesCsv('sofr-repo-volume', [{ ...VOL, name: 'Volume behind SOFR, US$ bn' }], 'value'),
      });
      const chart = line(F.plot, {
        end: t1, range: 'MAX',
        panels: [{ h: 1, label: 'Overnight Treasury repo, US$ billion a day', base: 0, fmt: bn, yfmt: bnTick, domain: vs => [0, Math.max(...vs) * 1.08 || 1],
          series: [{ ...VOL, id: 'vol', name: 'Repo volume', short: '', color: '--s3', width: 1.4, fill: ['--s3', null], fillOpacity: 0.14 }],
          dots: ipk === VOL.v.length - 1 ? [] : [{ t: VOL.t[ipk], v: VOL.v[ipk], color: '--s3', label: `Record ${bn(VOL.v[ipk])}` }] }],
        height: W => Math.round(Math.max(340, Math.min(440, W * 0.88))),
        tipDate: t => fmtDate(t),
        endLabel: (r, v) => bn(v),
      });
      segmented(F.controls, [['1Y', '1Y'], ['3Y', '3Y'], ['MAX', `Since ${yr(VOL.t[0])}`]], 'MAX', k => chart.setRange(k));
    }

    /* 9–10. Speculative positioning: where each market stands, and its history. */
    if (MK.length) {
      const asOf = P(CT.as_of);
      const SHORT = { spx: 'S&P 500', ust: 'Treasuries', dxy: 'Dollar', jpy: 'Yen', wti: 'Crude', gold: 'Gold' };
      const INS = { spx: 'S&P 500 futures', ust: 'Treasury futures', dxy: 'dollar index futures', jpy: 'yen futures', wti: 'crude oil futures', gold: 'gold futures' };
      const zs = MK.map(m => ({ m, z: lastV(m.z), p: lastV(m.pct) }));
      const ext = zs.filter(r => Math.abs(r.z) >= 2).sort((a, b) => Math.abs(b.z) - Math.abs(a.z));
      const top = [...zs].sort((a, b) => Math.abs(b.z) - Math.abs(a.z))[0];
      let pick = top.m.id;
      const F = figure(grid, {
        span: 'c5',
        title: ext.length ? `Speculators’ positioning in ${list(ext.map(r => `${NAMEIN[r.m.id]} (${signed(r.z, 1)}σ)`))} is at an extreme for the past three years`
          : `No market’s positioning is at a three-year extreme; the most stretched is ${NAMEIN[top.m.id]}, ${signed(top.z, 1)}σ from its average`,
        sub: `How far speculators’ net position in each market sits from its own average of the previous three years, in standard deviations (a z-score). The net position is long less short contracts as a share of open interest: for <b>leveraged funds</b> (hedge funds and commodity trading advisers, in the CFTC’s Traders in Financial Futures report) in the S&P 500, Treasuries, the dollar index and the yen, and for <b>managed money</b> (its Disaggregated report) in crude oil and gold. Beyond ±2 is an extreme for the past three years. Extremes tend to be contrarian signals: when speculators crowd onto one side, few are left to add to it, so the position is prone to a sharp reversal. Positive means more long, or less short, than usual. Choose a market to see its history.`,
        source: `CFTC Commitments of Traders, futures only · positions on ${fmtDate(asOf)}, published the following Friday`,
        csv: () => csv('cftc-positioning-zscores', ['market', 'trader_group', 'net_pct_of_open_interest', 'zscore_3y', 'as_of'], zs.map(r => [r.m.name, r.m.group, r.p, r.z, CT.as_of])),
      });
      const B = bars(F.plot, { cls: 'roomy', domain: [-2.5, 2.5], marks: [{ v: -2, label: '−2σ' }, { v: 2, label: '+2σ' }], onPick: id => choose(id) });
      // Each market's z-score four reports earlier, as the tick on its row.
      const ago = r => r.m.z.v.length > 4 ? r.m.z.v[r.m.z.v.length - 5] : null;
      const rowsNow = () => zs.map(r => ({ id: r.m.id, name: r.m.name, note: `Net ${r.p >= 0 ? 'long' : 'short'} ${a1(r.p)}%`, value: r.z, label: signed(r.z, 1) + 'σ', hl: r.m.id === pick, ref: ago(r),
        tip: `<b>${esc(r.m.name)}</b>: ${esc(r.m.group.toLowerCase())} net ${r.p >= 0 ? 'long' : 'short'} ${a1(r.p)}% of open interest; ${signed(r.z, 2)}σ from the three-year average, against ${signed(ago(r), 2)}σ four weeks earlier` }));
      h('div', { class: 'ckey' }, F.plot).innerHTML = '<span>Bar: z-score now</span><span><i class="tick"></i>Tick: four weeks earlier</span><span>Net position: % of open interest</span>';

      const F2 = figure(grid, { span: 'c7', title: '',
        sub: 'One market at a time: choose it above, or click its bar in the chart beside this one. <b>Top</b>: speculators’ net position, long less short contracts, as a share of all open contracts; above zero they are net long, below it net short. <b>Bottom</b>: the same position as a z-score against the previous three years of weekly reports, the measure the ranking uses. Dashed: ±2σ, an extreme for the past three years. For Treasuries the contracts are summed at face value. Some markets lean one way for years, the S&P 500 short and gold long, because hedge funds use futures to hedge or to fund other trades; the z-score measures each against its own habits.',
        source: `CFTC Commitments of Traders, futures only · positions on Tuesdays, to ${fmtDate(asOf)}`,
        csv: () => { const m = MK.find(x => x.id === pick); return seriesCsv(`cftc-${m.id}-positioning`, [{ ...m.pct, name: 'Net position, % of open interest' }, { ...m.z, name: 'Z-score, 3 years' }], 'value')(); } });
      let rk = '3Y', chart = null;
      const panelsFor = m => [
        { h: 1, label: `${m.group}, net position, % of open interest`, base: 0, fmt: v => signed(v, 1) + '%', yfmt: v => num(v, 0) + '%',
          series: [{ ...m.pct, id: 'p', name: 'Net position', short: '', color: '--s1', fill: ['--s1', '--loss'], fillOpacity: 0.14 }] },
        { h: 1, label: 'Z-score against the previous three years', base: 0, fmt: v => signed(v, 2) + 'σ', yfmt: v => (v > 0 ? '+' : '') + num(v, 0),
          domain: vs => [Math.min(-2.4, ...vs), Math.max(2.4, ...vs)],
          thresholds: [{ v: 2, label: '' }, { v: -2, label: '' }],
          series: [{ ...m.z, id: 'z', name: 'Z-score', short: '', color: '--s2', width: 2 }] },
      ];
      const retitle = () => {
        const m = MK.find(x => x.id === pick), z1 = lastV(m.z), p1 = lastV(m.pct);
        // The last report before this one at least as far from the average, on the same side.
        let ib = -1; for (let i = m.z.v.length - 2; i >= 0; i--) if (Math.sign(m.z.v[i]) === Math.sign(z1) && Math.abs(m.z.v[i]) >= Math.abs(z1)) { ib = i; break; }
        const since = Math.abs(z1) >= 1 && (ib < 0 || lastT(m.z) - m.z.t[ib] > 120 * DAY) ? (ib < 0 ? `, the furthest since ${yr(m.z.t[0])}` : `, the furthest since ${fmtMonth(m.z.t[ib])}`) : '';
        const who = m.group === 'Leveraged funds' ? 'Leveraged funds' : 'Money managers';
        // What the z-score means for this position: a short above its average is a smaller short.
        const how = Math.abs(z1) < 0.5 ? '' : p1 >= 0 ? (z1 > 0 ? ', more long than usual' : ', less long than usual') : (z1 > 0 ? ', less short than usual' : ', shorter than usual');
        F2.title.textContent = `${who} are net ${p1 >= 0 ? 'long' : 'short'} ${INS[m.id]}, ${a1(p1)}% of open interest: ${signed(z1, 1)}σ from their three-year average${how}${since}`;
      };
      const choose = id => {
        pick = id;
        const m = MK.find(x => x.id === id);
        chart.set(panelsFor(m));
        for (const b of mseg.querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.k === id));
        B.update(rowsNow()); retitle();
      };
      chart = line(F2.plot, {
        end: asOf, range: rk, panels: panelsFor(MK.find(x => x.id === pick)),
        height: W => Math.round(Math.max(360, Math.min(440, W * 0.64))),
        tipDate: t => 'Tuesday ' + fmtDate(t),
        endLabel: (r, v, f, small, p) => p.fmt(v),
      });
      const mseg = segmented(F2.controls, MK.map(m => [m.id, SHORT[m.id]]), pick, k => choose(k), 'Market');
      // Full names on wide screens, market codes on a phone.
      const CODE = { spx: 'S&P', ust: 'UST', dxy: 'DXY', jpy: 'JPY', wti: 'WTI', gold: 'Gold' };
      [...mseg.querySelectorAll('button')].forEach((b, i) => { const id = MK[i].id; b.dataset.k = id; b.setAttribute('aria-label', MK[i].name); b.innerHTML = `<span class="lw">${esc(SHORT[id])}</span><span class="ln">${esc(CODE[id])}</span>`; });
      segmented(F2.controls, [['1Y', '1Y'], ['3Y', '3Y'], ['5Y', '5Y'], ['MAX', `Since ${yr(MK[0].z.t[0])}`]], rk, k => { rk = k; chart.setRange(k); }, 'Range');
      B.update(rowsNow());
      retitle();
    }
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
    if (!fedPath(grid)) F.f.classList.replace('c7', 'c12');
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
      'The oil futures curves use each NYMEX monthly contract’s settlement; a contract that has stopped trading is left out. Commodity breadth counts 13 commodities above their own 200-day average, carrying a reading over at most five days of holidays and skipping days when fewer than 12 traded. The copper/gold ratio and the 10-year yield are weekly closes.',
      'Fed funds futures: the implied rate is 100 less the contract’s price, the average effective rate the market expects for its month. FOMC projections are FRED’s FEDTARMD (median), FEDTARRL and FEDTARRH (range of participants).',
      `The stock–bond correlation is the Pearson correlation of daily SPY and TLT returns over 60 trading days; the shares of days use every daily reading, and the chart shows one a week. VXEEM and the VIX in the EM chart are both CBOE closes from FRED, so they share dates.`,
      'Crypto: Coin Metrics’ community API supplies bitcoin’s price, market value and MVRV; realised value is market value divided by MVRV, and the Z-score is market less realised value, divided by the standard deviation of market value to date. Cycle peaks are the turns the weekly Z-score fell at least 3 from, dated on the highest day within six weeks. Global M2 is OECD broad money for seven economies, interpolated between monthly prints and held at the latest, in dollars at each week’s FRED exchange rate; its correlation with bitcoin uses 52 weekly closes in logs. ETH/BTC uses Yahoo Finance daily closes; its 52-week mean spans 365 calendar days.',
      'Credit spreads are ICE BofA option-adjusted spreads, published on FRED with three years of history only. The excess bond premium and its recession probability are the Federal Reserve Board’s monthly update; bank lending standards are the net share of banks tightening in the Fed’s quarterly Senior Loan Officer Opinion Survey, dated by FRED to the quarter of the survey.',
      ...(HIST ? ['Correlations are Pearson correlations of weekly log returns, Saturday to Friday, of the scoreboard’s total-return series in US dollars, over trailing windows of 13, 26 or 52 weeks; a window missing more than a tenth of its weeks is left blank. The band marks the correlation a window that short exceeds by chance 1 time in 20 when the true correlation is zero.'] : []),
      'Defensives against cyclicals: equal-weighted baskets of the SPDR sector ETFs, rebalanced daily (the mean of each day’s returns), as in the Weekly edition’s chart; rebasing the ratio at any date gives the baskets started on that date. The 26-week average covers 130 sessions.',
      ...(DATA.liquidity ? ['Net liquidity is the Fed’s total assets (FRED WALCL) less the Treasury General Account (WTREGEN) and the overnight reverse repo facility (RRPONTSYD), each Wednesday: the reverse repo on the latest day in the seven days to that Wednesday, the S&P 500 its close on or before it. It starts in September 2013, when the facility’s daily data begin, rather than read the gaps before as zero. Swap lines are FRED SWPT, Wednesday levels. Repo is the New York Fed’s repo operations, amount outstanding on each operation day, from its Markets Data API: temporary operations until 28 July 2021, the Standing Repo Facility since. Bank reserves are FRED WRESBAL, the average of each week to Wednesday; for the share of payments, each month’s reserves are the average over its days (a week spanning two months is split between them, and a month with a missing week is left out), divided by the average daily value of Fedwire Funds transfers that Federal Reserve Financial Services publishes each month. SOFR and the fed funds rate less IORB use IOER before IORB replaced it on 29 July 2021. Repo volume is FRED SOFRVOL, the volume behind each day’s SOFR. Positioning comes from the CFTC’s futures-only Commitments of Traders, positions on Tuesdays: leveraged funds (Traders in Financial Futures) for the S&P 500, Treasuries, the dollar index and the yen, managed money (Disaggregated) for WTI and gold. The net position is long less short as a share of open interest; Treasury contracts are summed at face value. The z-score compares it with the mean and standard deviation of the latest 156 weekly reports, this one included.'] : []),
      `The rate cycle counts moves by the ${DATA.rate_cycle.banks} central banks in the BIS policy-rate data; the weighted view uses PPP GDP weights for ${DATA.rate_cycle.weighted.gdp_year} and caps each bank's move at ${DATA.rate_cycle.weighted.cap_bp} bp a month.`,
      ...(WORLD ? [
        ...(DATA.world.real_rates ? ['Real policy rates are each central bank’s policy rate (BIS, carried to today with moves announced since; the middle of the Fed’s target range) less the latest year-on-year consumer price inflation. The year-ago figure uses the rate twelve months ago and inflation in the same month a year earlier. China’s row uses the overnight reverse repo rate and has no year-ago figure, because the PBoC changed its operating rate in between.'] : []),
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
  commoditiesFx();
  liquidity();
  volatility();
  crypto();
  correlations();
  centralBanks();
  if (WORLD) { WORLD.worldEconomy(); WORLD.usEconomy(); WORLD.valuationsRisk(); }
  method();
  PG.navigation();
})();
