/* Monetaria web edition: the RBI Sentinel page.
   Built from rbi.json, a read-only export of the Sentinel database: every MPC
   meeting since October 2016, its decision, the scored Resolution, Minutes and
   Governor's Statement, the document-weighted sub-dimensions, the stored
   executive summary and the live test log. Every sentence that quotes a number
   is computed here from that data. */
(() => {
  const { h, esc, signed, num, P, fmtDate, fmtMonth, iso, segmented, line, bars, placeTip, csv, MON } = MC;
  const { MONTHS, word, cap, OfN, longDate, section, figure, chips } = PG;
  const D = PG.data();
  const CONTENT = PG.content();     // the written headline and standfirst, when there is one
  const C = D.cycles.slice().sort((a, b) => a.cycle < b.cycle ? -1 : 1);
  const N = C.length - 1;
  const T = C.map(c => P(c.cycle));

  /* ── Words ───────────────────────────────────────── */
  const DOC = { res: 'Resolution', min: 'Minutes', gov: 'Governor’s Statement' };
  const DIM = {
    inflation_stance: ['Inflation concern', '−1 unconcerned · +1 alarmed', 'more alarmed', 'less concerned'],
    growth_stance: ['Growth assessment', '−1 worried about growth · +1 confident', 'more confident', 'more concerned'],
    liquidity_stance: ['Liquidity stance', '−1 easy liquidity · +1 tight', 'tighter', 'easier'],
    rate_guidance: ['Rate guidance', '−1 cuts ahead · +1 hikes ahead', 'tilting toward hikes', 'tilting toward cuts'],
    fx_external_stance: ['External stance', '−1 tolerant of rupee weakness · +1 defensive', 'more defensive', 'more tolerant'],
  };
  const DIM_SHORT = { inflation_stance: 'Inflation', growth_stance: 'Growth', liquidity_stance: 'Liquidity', rate_guidance: 'Rate guidance', fx_external_stance: 'External' };
  const DIM_COL = { inflation_stance: '--s2', growth_stance: '--s1', liquidity_stance: '--s3', rate_guidance: '--s4', fx_external_stance: '--s5' };
  const ORD = ['', 'first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth', 'ninth', 'tenth', 'eleventh', 'twelfth'];
  const ordWord = n => ORD[n] || `${n}th`;
  const dir = s => s > 0.05 ? 'hawkish' : s < -0.05 ? 'dovish' : 'neutral';
  const sg = v => v == null ? '–' : signed(v, 2);
  const meetingName = c => `${MONTHS[new Date(P(c.cycle)).getUTCMonth()]} ${new Date(P(c.cycle)).getUTCFullYear()}`;
  const bold = t => esc(t).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>');
  const plain = t => String(t || '').replace(/\*\*/g, '');
  const safeUrl = u => /^https:\/\/([a-z0-9-]+\.)*rbi\.org\.in\//i.test(u || '') ? u : null;
  const fyShort = fy => 'FY' + String(fy).slice(-2);
  const kv = (k, v) => `<div class="r"><i></i><span>${esc(k)}</span><em>${v}</em></div>`;

  // Decision words.
  const decided = c => c.action === 'hold' ? `held at ${num(c.repo, 2)}%`
    : `${c.action === 'hike' ? 'raised' : 'cut'} ${Math.abs(c.bps || 0)} bp to ${num(c.repo, 2)}%`;
  const decidedRepo = c => c.action === 'hold' ? `held the repo rate at ${num(c.repo, 2)}%`
    : `${c.action === 'hike' ? 'raised' : 'cut'} the repo rate ${Math.abs(c.bps || 0)} bp to ${num(c.repo, 2)}%`;
  const streak = i => { let k = 0; for (let j = i; j >= 0 && C[j].action === 'hold'; j--) k++; return k; };
  // The most recent earlier meeting whose tone was at least as far in the same direction.
  const toneSince = i => {
    const x = C[i].score; if (x == null) return null;
    for (let j = i - 1; j >= 0; j--) if (C[j].score != null && (x >= 0 ? C[j].score >= x : C[j].score <= x)) return j;
    return -1;
  };
  const docWeights = c => {
    const have = ['res', 'min', 'gov'].filter(k => c[k] != null), tot = have.reduce((a, k) => a + D.weights[k], 0);
    return Object.fromEntries(have.map(k => [k, D.weights[k] / tot]));
  };

  /* ── One meeting, as HTML ────────────────────────── */
  function gauge(score, prevScore) {
    const x = v => ((v + 1) / 2 * 100).toFixed(1) + '%';
    return `<div class="gauge" role="img" aria-label="Tone ${sg(score)} on a scale from −1 dovish to +1 hawkish${prevScore != null ? `, previously ${sg(prevScore)}` : ''}">
      <div class="gtrack"><span class="gmid"></span>${prevScore != null ? `<span class="gprev" style="left:${x(prevScore)}" title="Previous meeting ${sg(prevScore)}"></span>` : ''}<span class="gnow" style="left:${x(score)}"></span></div>
      <div class="gends"><span>−1 dovish</span><span>0</span><span>+1 hawkish</span></div></div>`;
  }

  function strip(i) {
    const c = C[i], p = C[i - 1], f = c.facts || {}, pf = (p && p.facts) || {};
    const act = c.action === 'hold' ? (streak(i) > 1 ? `Hold, ${ordWord(streak(i))} in a row` : 'Hold') : `${cap(c.action)} ${Math.abs(c.bps || 0)} bp`;
    const proj = ['cpi', 'gdp'].map(k => {
      const cur = f[k], old = pf[k]; if (!cur) return '';
      const was = old && old.fy === cur.fy && Math.round((cur.v - old.v) * 10) ? ` <em>from ${num(old.v, 1)}%</em>` : old && old.fy === cur.fy ? ' <em>unchanged</em>' : '';
      return `<div class="dsl"><span>${k === 'cpi' ? 'CPI inflation' : 'GDP growth'}, ${fyShort(cur.fy)}</span><b>${num(cur.v, 1)}%</b>${was}</div>`;
    }).join('');
    const nx = f.next;
    const nextTxt = nx ? (() => {
      const a = new Date(P(nx.start)), b = new Date(P(nx.end));
      return a.getUTCMonth() === b.getUTCMonth() ? `${a.getUTCDate()}–${b.getUTCDate()} ${MONTHS[b.getUTCMonth()]} ${b.getUTCFullYear()}` : `${longDate(P(nx.start))} to ${longDate(P(nx.end))}`;
    })() : null;
    return `<div class="ds">
      <div class="dsg"><div class="dsh">Decision</div><div class="dsv">${num(c.repo, 2)}%</div><div class="dss">${esc(act)}${c.vote ? ` · vote ${esc(c.vote)}` : ''}</div>
        <div class="dsl"><span>Stated stance</span><b>${f.stance ? esc(cap(f.stance)) : '–'}</b></div></div>
      <div class="dsg"><div class="dsh">Sentinel tone</div><div class="dsv">${sg(c.score)}</div><div class="dss">${c.score != null ? cap(dir(c.score)) : ''}${p && p.score != null && c.score != null ? ` · ${c.score > p.score ? 'up' : c.score < p.score ? 'down' : 'unchanged'} from ${sg(p.score)} in ${MONTHS[new Date(T[i - 1]).getUTCMonth()]}` : ''}</div>${c.score != null ? gauge(c.score, p && p.score) : ''}</div>
      <div class="dsg"><div class="dsh">MPC projections</div>${proj || '<div class="dss">Not stated in the Resolution</div>'}</div>
      ${i === N ? `<div class="dsg"><div class="dsh">Next meeting</div>${nextTxt ? `<div class="dsv sm">${esc(nextTxt)}</div>` : '<div class="dss">Not yet announced</div>'}</div>` : ''}
    </div>`;
  }

  function takeaways(i) {
    const c = C[i], p = C[i - 1], f = c.facts || {}, pf = (p && p.facts) || {};
    const pIn = p ? `in ${MONTHS[new Date(T[i - 1]).getUTCMonth()]}` : 'at the previous meeting';
    const pSince = p ? `since ${MONTHS[new Date(T[i - 1]).getUTCMonth()]}` : 'since the previous meeting';
    const rows = [];
    if (c.repo != null && c.action) {
      let lead = c.action === 'hold' ? `Repo rate held at <b>${num(c.repo, 2)}%</b>` + (streak(i) > 1 ? ` for a ${ordWord(streak(i))} straight meeting` : '')
        : `Repo rate ${c.action === 'hike' ? 'raised' : 'cut'} ${Math.abs(c.bps || 0)} bp to <b>${num(c.repo, 2)}%</b>`;
      if (c.vote) lead += ` by a ${esc(c.vote)} vote`;
      if (f.stance) lead += c.action === 'hold' ? `; ${esc(f.stance)} stance retained` : `; stance: ${esc(f.stance)}`;
      rows.push(['Decision', lead + '.']);
    }
    if (c.score != null) {
      const sd = dir(c.score);
      let t = `Language reads <b>${sd} (${sg(c.score)})</b>`;
      if (f.stance && !f.stance.includes(sd) && ['neutral', 'accommodative', 'hawkish', 'dovish'].includes(f.stance))
        t += sd === 'hawkish' && ['neutral', 'accommodative'].includes(f.stance) ? `, firmer than the stated ${esc(f.stance)} stance` : `, at odds with the stated ${esc(f.stance)} stance`;
      if (p && p.score != null) t += c.score === p.score ? `; unchanged ${pSince}` : `; ${c.score > p.score ? 'up' : 'down'} from ${sg(p.score)} ${pIn}`;
      rows.push(['Tone', t + '.']);
    }
    if (p && p.dims && c.dims) {
      const moves = Object.keys(DIM).filter(k => c.dims[k] != null && p.dims[k] != null)
        .map(k => [k, p.dims[k], c.dims[k]]).sort((a, b) => Math.abs(b[2] - b[1]) - Math.abs(a[2] - a[1])).filter(m => Math.abs(m[2] - m[1]) >= 0.10).slice(0, 2);
      if (moves.length) rows.push(['Shift', moves.map(([k, o, n], j) => `<b>${j ? DIM[k][0].toLowerCase() : DIM[k][0]}</b> <span class="tkfig" title="${esc(DIM[k][0])}: ${esc(DIM[k][1])}">${sg(o)} → ${sg(n)}</span> (${n > o ? DIM[k][2] : DIM[k][3]})`).join(' and ') + ` ${pSince}.`]);
      else rows.push(['Shift', `No sub-dimension moved by more than 0.10 ${pSince}.`]);
    }
    const proj = ['cpi', 'gdp'].map(k => {
      const cur = f[k], old = pf[k], name = k === 'cpi' ? 'CPI' : 'GDP growth'; if (!cur) return null;
      if (old && old.fy === cur.fy && Math.round((cur.v - old.v) * 10)) return `${fyShort(cur.fy)} ${name} ${cur.v > old.v ? 'raised' : 'trimmed'} to <b>${num(cur.v, 1)}%</b> from ${num(old.v, 1)}%`;
      if (old && old.fy === cur.fy) return `${fyShort(cur.fy)} ${name} kept at <b>${num(cur.v, 1)}%</b>`;
      return `${fyShort(cur.fy)} ${name} projected at <b>${num(cur.v, 1)}%</b>`;
    }).filter(Boolean);
    if (proj.length) rows.push(['Outlook', proj.join('; ') + '.']);
    const sm = c.summary || [];
    if (sm[1]) {
      const first = plain(sm[1]).split(/(?<=[.!?])\s+(?=[A-Z])/)[0];
      if (first) rows.push(['Implication', esc(first)]);
    }
    if (c.score != null && c.docs && c.docs.length) {
      const d = c.docs.filter(x => x.score != null && x.phrases && x.phrases.length).sort((a, b) => (b.score - a.score) * (c.score >= 0 ? 1 : -1))[0];
      if (d) rows.push(['In their words', `<q>${esc(d.phrases[0].trim().replace(/\.$/, ''))}</q> <span class="tksrc">— ${DOC[d.type]}</span>`]);
    }
    return `<ul class="tk">${rows.map(([l, t]) => `<li><span class="tkl">${l}</span><span class="tkt">${t}</span></li>`).join('')}</ul>`;
  }

  function summary(i) {
    const sm = C[i].summary || [];
    if (!sm.length) return '<p class="exec-none">No stored summary for this meeting.</p>';
    const heads = ['How to read this meeting', 'Practical takeaway'];
    return sm.map((t, j) => `<div class="exec-p">${heads[j] ? `<h4>${heads[j]}</h4>` : ''}<p>${bold(t)}</p></div>`).join('');
  }

  function docs(i) {
    const c = C[i], w = docWeights(c);
    return `<div class="docs">${['res', 'min', 'gov'].map(k => {
      const d = (c.docs || []).find(x => x.type === k);
      if (!d) return `<div class="doc none"><div class="doch"><b>${DOC[k]}</b></div><p>${k === 'min' && i === N ? 'Not yet published. The RBI releases the Minutes about two weeks after the meeting; until then the composite reweights the other two documents.' : 'Not in the archive for this meeting.'}</p></div>`;
      const url = safeUrl(d.url);
      return `<div class="doc"><div class="doch"><b>${DOC[k]}</b><span>${fmtDate(P(d.date))}</span></div>
        <div class="docs-n"><span class="dv">${sg(d.score)}</span><span>${cap(dir(d.score))}</span></div>
        <dl><div><dt>Weight in composite</dt><dd>${w[k] != null ? num(w[k] * 100, 0) + '%' : '–'}</dd></div>
        <div><dt>Model confidence</dt><dd>${d.conf != null ? num(d.conf, 2) : '–'}</dd></div>
        <div><dt>Length</dt><dd>${d.words != null ? num(d.words, 0) + ' words' : '–'}</dd></div></dl>
        ${d.phrases && d.phrases.length ? `<ul class="ph">${d.phrases.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}
        ${url ? `<a class="docl" href="${esc(url)}" target="_blank" rel="noopener">Read on rbi.org.in <span aria-hidden="true">↗</span></a>` : ''}</div>`;
    }).join('')}</div>`;
  }

  /* ── Lead ────────────────────────────────────────── */
  function lead() {
    const c = C[N], p = C[N - 1];
    const j = toneSince(N);
    const toneBit = c.score == null ? '' : j === -1 ? `; its language is the most ${dir(c.score)} in the archive` : j != null && N - j > 2 ? `; its language is the most ${dir(c.score)} since ${meetingName(C[j])}` : `; its language reads ${dir(c.score)}`;
    const head = `The RBI ${c.action === 'hold' ? 'holds' : c.action === 'hike' ? 'raises' : 'cuts'} the repo rate${c.action === 'hold' ? ' at' : ' ' + Math.abs(c.bps || 0) + ' bp to'} ${num(c.repo, 2)}%${toneBit}`;
    if (!CONTENT.headline) {
      document.getElementById('headline').textContent = head;
      document.title = `${head} | Monetaria RBI Sentinel`;
    }
    const sf = [`At its meeting ending ${longDate(T[N])}, the Monetary Policy Committee ${decidedRepo(c)}${c.vote ? ` by a ${c.vote} vote` : ''}.`];
    if (c.score != null) sf.push(`The Sentinel scores the meeting’s language at ${sg(c.score)} on a scale from −1 (dovish) to +1 (hawkish)` + (p && p.score != null ? `, against ${sg(p.score)} in ${MONTHS[new Date(T[N - 1]).getUTCMonth()]}.` : '.'));
    const f = c.facts || {};
    if (f.cpi) sf.push(`The MPC projects ${fyShort(f.cpi.fy)} inflation at ${num(f.cpi.v, 1)}%` + (f.gdp ? ` and growth at ${num(f.gdp.v, 1)}%.` : '.'));
    if (!CONTENT.standfirst) document.querySelector('.standfirst').textContent = sf.join(' ');
  }

  /* ── Key figures ─────────────────────────────────── */
  function keyFigures() {
    const box = document.getElementById('kfigs'), c = C[N], p = C[N - 1], f = c.facts || {}, pf = (p && p.facts) || {};
    const i0 = Math.max(0, N - 12);
    const when = t => 'Meeting of ' + fmtDate(t);
    PG.tile(box, { label: 'Repo rate', t: T.slice(i0), v: C.slice(i0).map(x => x.repo), fmt: v => num(v, 2) + '%', when,
      change: c.action === 'hold' ? `<em>held, ${fmtDate(T[N])}</em>` : PG.changeLine(c.action === 'hike' ? 'up' : 'dn', (c.action === 'hike' ? '+' : '−') + Math.abs(c.bps) + ' bp', fmtDate(T[N])) });
    const ts = C.slice(i0).filter(x => x.score != null);
    PG.tile(box, { label: 'Sentinel tone', t: ts.map(x => P(x.cycle)), v: ts.map(x => x.score), fmt: sg, when, base: 0,
      change: p && p.score != null ? PG.changeLine(c.score >= p.score ? 'up' : 'dn', signed(c.score - p.score, 2), 'from ' + MON[new Date(T[N - 1]).getUTCMonth()]) : '' });
    const nx = (c.facts || {}).next;
    if (nx) {
      const a = new Date(P(nx.start)), b = new Date(P(nx.end));
      PG.tile(box, { label: 'Next meeting', t: [P(nx.end)], v: [P(nx.end)], fmt: () => a.getUTCMonth() === b.getUTCMonth() ? `${a.getUTCDate()}–${b.getUTCDate()} ${MON[b.getUTCMonth()]}` : `${a.getUTCDate()} ${MON[a.getUTCMonth()]}–${b.getUTCDate()} ${MON[b.getUTCMonth()]}`,
        change: `<em>${b.getUTCFullYear()}</em>` });
    }
    if (c.vote) PG.tile(box, { label: 'MPC vote', t: [T[N]], v: [c.vote], fmt: v => v, change: `<em>for the ${c.action === 'hold' ? 'hold' : c.action}</em>` });
    for (const k of ['cpi', 'gdp']) {
      const cur = f[k], old = pf[k]; if (!cur) continue;
      const d = old && old.fy === cur.fy ? cur.v - old.v : null;
      PG.tile(box, { label: `${k === 'cpi' ? 'CPI projection' : 'GDP projection'}, ${fyShort(cur.fy)}`, t: [T[N]], v: [cur.v], fmt: v => num(v, 1) + '%',
        change: d == null ? '<em>new projection</em>' : Math.round(d * 10) ? PG.changeLine(d > 0 ? 'up' : 'dn', signed(d, 1) + ' pp', 'from ' + num(old.v, 1) + '%') : '<em>unchanged</em>' });
    }
  }

  /* ── 01 The latest meeting ───────────────────────── */
  function latest() {
    const grid = section('meeting', 'The latest meeting', '', '');
    const c = C[N];
    const F = figure(grid, { span: 'c7', title: `Key takeaways from the meeting of ${longDate(T[N])}`,
      sub: 'The decision, the Sentinel’s reading of the language, the biggest shifts in its sub-dimensions and the MPC’s projections, all from stored data. The tone gauge marks this meeting (filled) and the one before (hollow).',
      source: 'RBI; RBI Sentinel' });
    F.plot.innerHTML = strip(N) + takeaways(N);
    const E = figure(grid, { span: 'c5', title: 'Executive summary', sub: 'The Sentinel’s stored reading of the meeting’s documents.', source: `RBI Sentinel, model ${esc(D.model_version)}` });
    E.plot.innerHTML = `<div class="exec">${summary(N)}</div>`;
    const S = figure(grid, { span: 'c12', title: c.min == null ? 'Two of the three documents are scored so far' : 'The three documents behind the reading',
      sub: `Each document is scored from −1 (dovish) to +1 (hawkish). The composite weights the Minutes ${num(D.weights.min * 100, 0)}%, the Resolution ${num(D.weights.res * 100, 0)}% and the Governor’s Statement ${num(D.weights.gov * 100, 0)}%, reweighted over the documents available. Key phrases are those the model found most pivotal.`,
      source: 'RBI press releases' });
    S.plot.innerHTML = docs(N);
    grid.note(`<b>The repo rate was ${decided(c)}</b> on ${longDate(T[N])}${c.score != null ? `, and the Sentinel read the language as ${dir(c.score)} (${sg(c.score)})` : ''}.`);
    grid.summary(`${cap(c.action)}${c.action === 'hold' ? '' : ' ' + Math.abs(c.bps) + ' bp'}, tone ${sg(c.score)}`);
  }

  /* ── 02 Follow the RBI ───────────────────────────── */
  // Titles, dates and links read from rbi.org.in when the edition is built; the
  // documents themselves stay on the RBI's site.
  function follow() {
    const R = D.follow;
    if (!R || !R.releases) return;
    const KIND = { policy: ['Policy and liquidity', '--s1'], reports: ['Reports and surveys', '--s2'], data: ['Data releases', '--s3'], rules: ['Regulation', '--s4'] };
    const now = Date.now();
    const days = d => Math.floor((now - P(d)) / 864e5);
    const ago = d => { const n = days(d); return n <= 0 ? 'today' : n === 1 ? 'yesterday' : n < 45 ? `${n} days ago` : n < 548 ? `${Math.round(n / 30.44)} months ago` : `${num(n / 365.25, 1)} years ago`; };
    const short = d => { const x = new Date(P(d)); return `${x.getUTCDate()} ${MON[x.getUTCMonth()]}`; };
    const out = (label, url, cls) => safeUrl(url) ? `<a class="${cls || ''}" href="${esc(url)}" target="_blank" rel="noopener">${label}<span class="ext" aria-hidden="true">↗</span></a>` : '';
    const nWord = (n, one, many) => `${n === 1 ? 'one' : n < 10 ? word(n) : num(n, 0)} ${n === 1 ? one : many}`;
    const meet = C[N].cycle, since = r => r.date > meet;
    const rel = R.releases, sp = R.speeches;

    // The section's lede: what the RBI has put out since the latest meeting.
    const after = rel.filter(since), spAfter = sp.filter(since);
    const parts = [
      spAfter.length && nWord(spAfter.length, 'speech', 'speeches'),
      ...['reports', 'data', 'rules', 'policy'].map(k => { const n = after.filter(r => r.kind === k).length; return n && nWord(n, { reports: 'report or survey', data: 'data release', rules: 'regulatory notice', policy: 'policy or liquidity notice' }[k], { reports: 'reports and surveys', data: 'data releases', rules: 'regulatory notices', policy: 'policy and liquidity notices' }[k]); }),
    ].filter(Boolean);
    const newest = [...rel, ...sp].sort((a, b) => a.date < b.date ? 1 : -1)[0];
    const lede = parts.length
      ? `Since the policy meeting of ${longDate(T[N])}, the RBI has published ${parts.length > 1 ? parts.slice(0, -1).join(', ') + ' and ' + parts[parts.length - 1] : parts[0]}. Titles and links are read from rbi.org.in each time this page is rebuilt; every document opens on the RBI’s own site.`
      : `Nothing beyond routine operations has been published since the policy meeting of ${longDate(T[N])}. Titles and links are read from rbi.org.in each time this page is rebuilt.`;
    const grid = section('follow', 'Follow the RBI', lede, newest ? `Latest ${short(newest.date)}` : '');

    // Flagship publications.
    const fl = (R.flagships || []).slice();
    if (fl.length) {
      const NAME = { mpr: 'the Monetary Policy Report', fsr: 'the Financial Stability Report', bulletin: 'the Bulletin', annual: 'the Annual Report', surveys: 'the forward-looking surveys', bop: 'the balance of payments', banking: 'the Trend and Progress report', states: 'State Finances' };
      const WHAT = { mpr: 'the forecasts and analysis behind the rate decisions', fsr: 'risks to the banks, markets and the wider financial system', bulletin: 'opens with the RBI staff’s State of the Economy', annual: 'the RBI’s year: its balance sheet, policy record and agenda', surveys: 'consumer confidence, households’ inflation expectations and the business outlook', bop: 'the current account, capital flows and reserves', banking: 'the condition of India’s banks, in depth', states: 'the states’ budgets, deficits and debt' };
      const recent = fl.filter(f => days(f.date) <= 31).sort((a, b) => a.date < b.date ? 1 : -1);
      const names = recent.map(f => NAME[f.id] || f.name);
      const list = names.length > 1 ? names.slice(0, -1).join(', ') + ' and ' + names[names.length - 1] : names[0];
      const top = fl.slice().sort((a, b) => a.date < b.date ? 1 : -1)[0];
      const S = figure(grid, {
        span: 'c12', title: recent.length ? `${cap(recent.length === 1 ? 'one' : word(recent.length))} of the RBI’s ${word(fl.length)} flagship publications came out in the past month: ${list}`
          : `None of the RBI’s ${word(fl.length)} flagship publications came out in the past month; the latest was ${NAME[top.id] || top.name}, on ${longDate(P(top.date))}`,
        sub: 'The publications that set out how the RBI reads the economy, each with its latest edition and the RBI’s schedule for it; <b>New</b> marks one out in the past 14 days.<br>' +
          fl.map(f => `<b>${esc(f.name)}</b>: ${WHAT[f.id] || ''}.`).join('<br>'),
        source: 'Reserve Bank of India: press releases and publications',
        csv: () => csv('rbi-flagship-publications', ['publication', 'edition', 'released', 'schedule', 'page', 'pdf'], fl.map(f => [f.name, f.edition || '', f.date, f.cadence, f.url, f.pdf || ''])),
      });
      const shelf = h('div', { class: 'rf-shelf' }, S.plot);
      shelf.innerHTML = fl.map(f => {
        const fresh = days(f.date) <= 14;
        return `<article class="rf-card${fresh ? ' fresh' : ''}">
          <p class="rf-cad">${esc(f.cadence)}</p>
          <h4 class="rf-name">${safeUrl(f.url) ? `<a href="${esc(f.url)}" target="_blank" rel="noopener">${esc(f.name)}</a>` : esc(f.name)}</h4>
          <p class="rf-ed">${fresh ? '<span class="rf-new">New</span>' : ''}${esc(f.edition ? f.edition + ' edition' : fmtMonth(P(f.date)) + ' round')}</p>
          <p class="rf-when"><b>${fmtDate(P(f.date))}</b><span>${ago(f.date)}</span></p>
          ${f.pdf ? `<p class="rf-links">${out('PDF', f.pdf, 'rf-l')}</p>` : ''}
        </article>`;
      }).join('');
    }

    // Press releases worth reading.
    const A = figure(grid, {
      span: 'c7', title: `Of the ${num(R.releases_seen, 0)} press releases the RBI issued in the past year, ${num(rel.length, 0)} are worth reading; the rest are routine auctions and operations`,
      sub: 'Each press release is sorted by its title. <b>Policy and liquidity</b>: policy statements, minutes, open market operations, swaps and liquidity measures. <b>Reports and surveys</b>: the Bulletin, the flagship reports, surveys and working papers. <b>Data releases</b>: balance of payments, external debt, bank credit, money supply, lending rates and the like. <b>Regulation</b>: directions, drafts for comment and frameworks. Left out: daily market operations, auctions and their results, penalties, licences and co-operative bank notices.',
      source: 'Reserve Bank of India, press releases',
      csv: () => csv('rbi-press-releases', ['date', 'kind', 'title', 'page', 'pdf'], rel.map(r => [r.date, KIND[r.kind][0], r.title, r.url, r.pdf || ''])),
    });
    let kind = 'all', query = '', shown = 12;
    const tools = h('div', { class: 'rf-tools' }, A.controls);
    const kinds = [['all', 'All', rel.length], ...Object.entries(KIND).map(([k, [name]]) => [k, name.split(' ')[0], rel.filter(r => r.kind === k).length])];
    const seg = segmented(tools, kinds.map(([k, name, n]) => [k, `${name} ${n}`]), kind, k => { kind = k; shown = 12; draw(); }, 'Kind of release');
    // Counts drop on phones (.lw), so the five buttons fit on one line.
    [...seg.querySelectorAll('button')].forEach((b, i) => { b.innerHTML = `${kinds[i][1]}<span class="lw"> ${kinds[i][2]}</span>`; });
    const search = h('input', { class: 'rf-search', type: 'search', placeholder: 'Search titles', 'aria-label': 'Search press release titles' }, tools);
    search.addEventListener('input', () => { query = search.value.trim().toLowerCase(); shown = 12; draw(); });
    const list = h('ol', { class: 'rf-feed' }, A.plot);
    const more = h('button', { class: 'rf-more', type: 'button' }, A.plot);
    more.addEventListener('click', () => { shown += 12; draw(); });
    function draw() {
      const rows = rel.filter(r => (kind === 'all' || r.kind === kind) && (!query || r.title.toLowerCase().includes(query)));
      let month = '';
      list.innerHTML = rows.slice(0, shown).map(r => {
        const m = fmtMonth(P(r.date)), headRow = m !== month ? `<li class="rf-month">${m}</li>` : '';
        month = m;
        const [name, col] = KIND[r.kind];
        return `${headRow}<li class="rf-item"><time datetime="${r.date}">${short(r.date)}</time><div>
          ${out(esc(r.title), r.url, 'rf-t')}
          <span class="rf-meta"><i style="--c:var(${col})"></i>${name}${since(r) ? '<em>Since the meeting</em>' : ''}${r.pdf ? out(`PDF${r.kb ? ' · ' + (r.kb >= 1000 ? num(r.kb / 1024, 1) + ' MB' : r.kb + ' KB') : ''}`, r.pdf, 'rf-pdf') : ''}</span></div></li>`;
      }).join('') || '<li class="rf-none">No release matches.</li>';
      const left = rows.length - shown;
      more.hidden = left <= 0;
      more.textContent = `Show ${Math.min(12, left)} more of ${left}`;
    }
    draw();

    // Speeches.
    const yr = sp.filter(s => days(s.date) <= 365), gov = yr.filter(s => s.role === 'Governor');
    const lastGov = sp.find(s => s.role === 'Governor');
    const B = figure(grid, {
      span: 'c5', title: `The Governor gave ${gov.length < 10 ? word(gov.length) : gov.length} of the RBI’s ${yr.length} speeches in the past year${lastGov ? `, the latest on ${short(lastGov.date)}` : ''}`,
      sub: 'Speeches by the Governor and Deputy Governors, newest first. Speakers, roles and occasions are read from each speech’s title; where the title does not name them, the page shows only what it does.',
      source: 'Reserve Bank of India, speeches',
      csv: () => csv('rbi-speeches', ['date', 'speaker', 'role', 'title', 'occasion', 'page', 'pdf'], sp.map(s => [s.date, s.who || '', s.role || '', s.title, s.at || '', s.url, s.pdf || ''])),
    });
    let who = 'all', shownS = 8;
    segmented(B.controls, [['all', 'All'], ['Governor', 'Governor'], ['Deputy Governor', 'Deputy Governors']], who, k => { who = k; shownS = 8; drawS(); }, 'Speaker');
    const slist = h('ol', { class: 'rf-talks' }, B.plot);
    const smore = h('button', { class: 'rf-more', type: 'button' }, B.plot);
    smore.addEventListener('click', () => { shownS += 8; drawS(); });
    function drawS() {
      const rows = sp.filter(s => who === 'all' || s.role === who);
      slist.innerHTML = rows.slice(0, shownS).map(s => `<li class="${s.role === 'Governor' ? 'gov' : ''}">
        <time datetime="${s.date}">${fmtDate(P(s.date))}</time>
        ${out(esc(s.title), s.url, 'rf-t')}
        <span class="rf-who">${s.who ? `<b>${esc(s.who)}</b>${s.role ? ', ' + esc(s.role) : ''}` : s.role ? `<b>${esc(s.role)}</b>` : ''}${s.at ? `<span> · ${esc(s.at)}</span>` : ''}</span>
      </li>`).join('') || '<li class="rf-none">No speech matches.</li>';
      const left = rows.length - shownS;
      smore.hidden = left <= 0;
      smore.textContent = `Show ${Math.min(8, left)} more of ${left}`;
    }
    drawS();
  }

  /* ── 03 What the language foretells ──────────────── */
  const ACT = [{ k: 'hike', name: 'Hike', color: '--s4', text: '--paper' }, { k: 'hold', name: 'Hold', color: '--c1', text: '--ink' }, { k: 'cut', name: 'Cut', color: '--s3', text: '--paper' }];
  // Meetings where the policy rate turned: the first move against the direction of the last one.
  const pivots = (() => {
    const out = []; let last = null;
    C.forEach((c, i) => {
      if (c.action === 'hold') return;
      if (last && c.action !== last) {
        const want = c.action === 'hike' ? 'hawkish' : 'dovish';
        let j = i; while (j > 0 && C[j - 1].score != null && dir(C[j - 1].score) === want) j--;
        out.push({ i, j, lead: i - j });
      }
      last = c.action;
    });
    return out;
  })();

  function splitBars(root, rows) {
    const box = h('div', { class: 'split' }, root);
    const tip = h('div', { class: 'tip', 'aria-hidden': 'true' }, root);
    for (const r of rows) {
      const n = ACT.reduce((a, x) => a + (r.counts[x.k] || 0), 0);
      const row = h('div', { class: 'sprow' + (r.now ? ' now' : '') }, box);
      row.innerHTML = `<div class="spn">${esc(r.name)}<small>${esc(r.note)}</small></div>`;
      const bar = h('div', { class: 'spbar' }, row);
      for (const x of ACT) {
        const k = r.counts[x.k] || 0; if (!k) continue;
        const share = k / n * 100;
        const seg = h('div', { class: 'spseg', tabindex: 0, style: `flex:${k};background:var(${x.color});color:var(${x.text})` }, bar);
        if (share >= 10) seg.textContent = num(share, 0) + '%';
        const over = () => {
          tip.innerHTML = `<b>${esc(r.name)}</b>` + kv(`Next decision: ${x.name.toLowerCase()}`, `${k} of ${n} (${num(share, 0)}%)`);
          const a = seg.getBoundingClientRect(), b = root.getBoundingClientRect();
          placeTip(tip, root, a.left - b.left + a.width / 2, a.bottom - b.top + 4, root.clientWidth);
        };
        seg.addEventListener('pointerenter', over); seg.addEventListener('focus', over);
        seg.addEventListener('pointerleave', () => tip.classList.remove('on')); seg.addEventListener('blur', () => tip.classList.remove('on'));
      }
    }
    h('div', { class: 'ckey' }, root).innerHTML = ACT.map(x => `<span><i style="--c:var(${x.color})"></i>Next decision: ${x.name.toLowerCase()}</span>`).join('');
  }

  function signals() {
    const grid = section('signals', 'What the language foretells', '', '');
    const c = C[N], now = dir(c.score);
    const pairs = C.slice(0, N).map((x, i) => [dir(x.score), C[i + 1].action]).filter(x => x[0]);
    const count = f => { const o = { hike: 0, hold: 0, cut: 0 }; for (const [d, a] of pairs) if (f(d)) o[a]++; return o; };
    const hawk = count(d => d === 'hawkish'), dove = count(d => d === 'dovish'), all = count(() => true);
    const nH = hawk.hike + hawk.hold + hawk.cut, nD = dove.hike + dove.hold + dove.cut;
    const against = hawk.cut + dove.hike;
    const cur = now === 'hawkish' ? hawk : now === 'dovish' ? dove : null, nC = now === 'hawkish' ? nH : nD;

    /* A. The next decision, by the tone of the meeting before it. */
    const A = figure(grid, {
      span: 'c6', title: `The next move has gone against the Sentinel’s tone ${against === 0 ? 'never' : against === 1 ? 'once' : word(against) + ' times'} in ${pairs.length} meetings`,
      sub: `What the MPC did at the following meeting, by how the Sentinel read the meeting before it. Hawkish is a composite above +0.05, dovish below −0.05; no meeting has scored in between. The top bar is the base rate across all meetings.${cur ? ` The latest meeting reads ${now}: after such meetings the next move was a ${now === 'hawkish' ? 'hike' : 'cut'} ${num((now === 'hawkish' ? cur.hike : cur.cut) / nC * 100, 0)}% of the time and a hold ${num(cur.hold / nC * 100, 0)}%.` : ''}`,
      source: 'RBI; RBI Sentinel',
      csv: () => csv('rbi-next-decision-by-tone', ['tone_at_meeting', 'next_hike', 'next_hold', 'next_cut'], [['all', all.hike, all.hold, all.cut], ['hawkish', hawk.hike, hawk.hold, hawk.cut], ['dovish', dove.hike, dove.hold, dove.cut]]),
    });
    A.controls.remove();
    splitBars(A.plot, [
      { name: 'Every meeting', note: `${pairs.length} meetings`, counts: all },
      { name: 'After a hawkish meeting', note: `${nH} meetings`, counts: hawk, now: now === 'hawkish' },
      { name: 'After a dovish meeting', note: `${nD} meetings`, counts: dove, now: now === 'dovish' },
    ]);

    /* B. Lead time: how early the tone turned before each policy pivot. */
    const early = pivots.filter(x => x.lead > 0).length;
    const leads = pivots.map(x => x.lead).sort((a, b) => a - b), med = leads[Math.floor((leads.length - 1) / 2)];
    const months = x => Math.round((T[x.i] - T[x.j]) / (30.44 * 864e5));
    const B = figure(grid, {
      span: 'c6', title: `The tone turned before the rate at ${word(early)} of the last ${word(pivots.length)} policy pivots, a median ${word(med)} meeting${med === 1 ? '' : 's'} early`,
      sub: 'Each pivot is the first hike after a cut, or the first cut after a hike. The bar counts the meetings in a row before it at which the Sentinel already read the language in the new direction: hawkish before a hike, dovish before a cut.',
      source: 'RBI; RBI Sentinel',
      csv: () => csv('rbi-pivot-lead-times', ['pivot_meeting', 'decision', 'tone_turned_at', 'meetings_ahead', 'months_ahead'], pivots.map(x => [C[x.i].cycle, C[x.i].action, C[x.j].cycle, x.lead, months(x)])),
    });
    B.controls.remove();
    bars(B.plot, { keepOrder: true }).update(pivots.slice().reverse().map(x => ({
      id: C[x.i].cycle, name: `${cap(C[x.i].action)}, ${meetingName(C[x.i])}`, value: x.lead,
      label: x.lead ? `${x.lead} meeting${x.lead > 1 ? 's' : ''}` : 'Same meeting',
      color: `var(${C[x.i].action === 'hike' ? '--s4' : '--s3'})`,
      tip: `<b>${cap(C[x.i].action)} of ${Math.abs(C[x.i].bps)} bp, ${fmtDate(T[x.i])}</b>` + kv('Tone turned', x.lead ? `${meetingName(C[x.j])} (${sg(C[x.j].score)})` : 'at the same meeting') + (x.lead ? kv('Lead', `${x.lead} meeting${x.lead > 1 ? 's' : ''}, about ${months(x)} month${months(x) === 1 ? '' : 's'}`) : '') + kv('Tone at the pivot', sg(C[x.i].score)),
    })));

    grid.note(`<b>After a ${cur ? now : 'hawkish'} meeting the RBI’s next move was ${now === 'dovish' ? 'a cut or a hold' : 'a hike or a hold'} ${now === 'dovish' ? dove.cut + dove.hold : hawk.hike + hawk.hold} times in ${now === 'dovish' ? nD : nH}</b>, and the tone turned before the rate at ${word(early)} of ${word(pivots.length)} pivots. A record, not a forecast: ${pairs.length} meetings is a short history.`);
    grid.summary(`Next move against the tone: ${against} of ${pairs.length}`);
  }

  /* ── 04 Tone over time ───────────────────────────── */
  function history() {
    const grid = section('tone', 'Tone and rates since 2016', '', '');
    const sc = C.filter(c => c.score != null), st = sc.map(c => P(c.cycle)), sv = sc.map(c => c.score);
    const hi = Math.max(...sv), lo = Math.min(...sv), hiC = sc[sv.indexOf(hi)], loC = sc[sv.indexOf(lo)];
    const dots = C.map((c, i) => c.action !== 'hold' && c.score != null ? { t: T[i], v: c.score, color: c.action === 'hike' ? '--s4' : '--s3' } : null).filter(Boolean);
    const F = figure(grid, {
      span: 'c7', title: `The language ranged from ${sg(lo)} in ${meetingName(loC)} to ${sg(hi)} in ${meetingName(hiC)}; the latest meeting reads ${sg(C[N].score)}`,
      sub: 'Composite tone of each MPC meeting, −1 dovish to +1 hawkish, with the repo rate in the lower panel. Hover for each meeting’s decision and vote.',
      source: 'RBI; RBI Sentinel',
      csv: () => csv('rbi-sentinel-tone', ['meeting', 'repo_pct', 'decision', 'change_bps', 'vote', 'composite', 'resolution', 'minutes', 'governor'], C.map(c => [c.cycle, c.repo, c.action, c.bps, c.vote, c.score, c.res, c.min, c.gov])),
    });
    const repoT = [], repoV = [];
    C.forEach((c, i) => { if (i) { repoT.push(T[i] - 1); repoV.push(C[i - 1].repo); } repoT.push(T[i]); repoV.push(c.repo); });
    const byT = new Map(T.map((t, i) => [t, C[i]]));
    const L = line(F.plot, {
      range: '5Y', aria: 'RBI Sentinel tone and the repo rate',
      // Beside the two stacked sub-dimension figures, the chart grows to their height.
      height: W => innerWidth > 900 ? Math.round(Math.max(470, Math.min(720, W * 1.12))) : Math.round(Math.max(360, Math.min(470, W * 0.8))),
      endLabel: (r, q, f0, small, p) => `${small ? r.short || r.name : r.name} ${p.fmt(q)}`,
      tipNote: null,
      tipfmt: (v, raw, p) => p.fmt(v),
      panels: [
        { h: 1.6, label: 'Composite tone, −1 dovish to +1 hawkish', fmt: sg, yfmt: v => num(v, 1), base: 0, dots, series: [{ id: 's', name: 'Tone', t: st, v: sv, color: '--s1', width: 2.1 }] },
        { h: 1, label: 'Repo rate, %', fmt: v => num(v, 2) + '%', series: [{ id: 'r', name: 'Repo', t: repoT, v: repoV, color: '--s2' }] },
      ],
      tipDate: t => { const c = byT.get(t); return c ? `Meeting of ${fmtDate(t)}: ${c.action === 'hold' ? 'hold' : c.action + ' ' + Math.abs(c.bps) + ' bp'}${c.vote ? ', ' + c.vote : ''}` : fmtDate(t); },
    });
    segmented(F.controls, [['3Y', '3Y'], ['5Y', '5Y'], ['MAX', 'Since 2016']], '5Y', k => L.setRange(k), 'Range');
    h('div', { class: 'ckey' }, F.controls).innerHTML = '<span><i class="dot" style="--c:var(--s4)"></i>Meeting with a hike</span><span><i class="dot" style="--c:var(--s3)"></i>Meeting with a cut</span>';
    const side = h('div', { class: 'c5 fstack' }, grid);
    const dimNote = dimLatest(side);
    dimHistory(side);

    const hikes = C.filter(c => c.action === 'hike').length, cuts = C.filter(c => c.action === 'cut').length, holds = C.length - hikes - cuts;
    grid.note(`<b>${C.length} meetings since ${meetingName(C[0])}</b>: ${hikes} hikes, ${cuts} cuts and ${holds} holds. ${dimNote}`);
    grid.summary(`${C.length} meetings scored`);
  }

  /* Sub-dimensions: the latest meeting, then their history. */
  function dimLatest(grid) {
    const c = C[N], p = C[N - 1];
    const keys = Object.keys(DIM).filter(k => c.dims && c.dims[k] != null);
    const big = p && p.dims ? keys.slice().sort((a, b) => Math.abs(c.dims[b] - (p.dims[b] ?? c.dims[b])) - Math.abs(c.dims[a] - (p.dims[a] ?? c.dims[a])))[0] : null;
    const top = keys.slice().sort((a, b) => Math.abs(c.dims[b]) - Math.abs(c.dims[a]))[0];
    const F = figure(grid, {
      span: 'c5', title: `${DIM[top][0]} is the strongest signal, at ${sg(c.dims[top])}` + (big && p.dims[big] != null && Math.abs(c.dims[big] - p.dims[big]) >= 0.1 ? `; ${DIM[big][0].toLowerCase()} moved most` : ''),
      sub: 'The five sub-dimensions of the latest meeting, weighted across documents like the composite. Each runs from −1 to +1; hover for its scale and the previous meeting.',
      source: 'RBI Sentinel',
      csv: () => csv('rbi-sentinel-dimensions-latest', ['dimension', 'scale', 'latest', 'previous'], keys.map(k => [DIM[k][0], DIM[k][1], c.dims[k], p && p.dims ? p.dims[k] : ''])),
    });
    bars(F.plot, { keepOrder: true, marks: [{ v: 0, label: '0' }] }).update(keys.map(k => ({
      id: k, name: DIM_SHORT[k], value: c.dims[k], label: sg(c.dims[k]), color: `var(${DIM_COL[k]})`,
      tip: `<b>${esc(DIM[k][0])}</b>` + kv('Scale', esc(DIM[k][1])) + kv('This meeting', sg(c.dims[k])) + (p && p.dims && p.dims[k] != null ? kv('Previous meeting', sg(p.dims[k])) : ''),
    })));
    return `${DIM[top][0]} is the strongest of the five sub-dimensions at the latest meeting, at ${sg(c.dims[top])}.`;
  }

  function dimHistory(grid) {
    const c = C[N];
    const keys = Object.keys(DIM).filter(k => c.dims && c.dims[k] != null);
    const series = keys.map(k => {
      const rows = C.map((x, i) => [T[i], x.dims ? x.dims[k] : null]).filter(r => r[1] != null);
      return { id: k, name: DIM[k][0], short: DIM_SHORT[k], t: rows.map(r => r[0]), v: rows.map(r => r[1]), color: DIM_COL[k] };
    });
    const off = ['liquidity_stance', 'fx_external_stance'];
    const G = figure(grid, {
      span: 'c6', title: `Rate guidance reads ${sg(c.dims.rate_guidance)}, ${c.dims.rate_guidance > 0.05 ? 'pointing to hikes' : c.dims.rate_guidance < -0.05 ? 'pointing to cuts' : 'pointing neither way'}`,
      sub: 'Each sub-dimension at every meeting. Inflation concern: −1 unconcerned, +1 alarmed. Growth: −1 worried, +1 confident. Liquidity: −1 easy, +1 tight. Rate guidance: −1 cuts ahead, +1 hikes ahead. External: −1 tolerant of rupee weakness, +1 defensive.',
      source: 'RBI Sentinel',
      csv: () => csv('rbi-sentinel-dimensions', ['meeting', ...keys], C.map(x => [x.cycle, ...keys.map(k => x.dims ? x.dims[k] : '')])),
    });
    const L = line(G.plot, { range: '5Y', hidden: off, aria: 'Sentinel sub-dimensions over time', endLabel: (r, q, f0, small, p) => `${small ? r.short : r.name} ${p.fmt(q)}`,
      panels: [{ fmt: sg, yfmt: v => num(v, 1), base: 0, series }] });
    segmented(G.controls, [['3Y', '3Y'], ['5Y', '5Y'], ['MAX', 'Since 2016']], '5Y', k => L.setRange(k), 'Range');
    chips(G.controls, series.map(r => ({ id: r.id, name: r.name, color: r.color, off: off.includes(r.id) })), (id, on) => L.toggle(id, on));
  }

  /* ── 05 Archive ──────────────────────────────────── */
  function archive() {
    const grid = section('archive', 'Archive of every meeting', '', '');
    const years = [...new Set(C.map(c => c.cycle.slice(0, 4)))];
    const F = figure(grid, {
      span: 'c12', title: `Every MPC meeting since ${meetingName(C[0])}: decision, tone, summary and documents`,
      sub: 'Choose a year and a meeting. Everything shown is stored: the decision and vote, the document scores, the takeaways and the executive summary written when the meeting was scored.',
      source: 'RBI; RBI Sentinel',
      csv: () => csv('rbi-sentinel-archive', ['meeting', 'repo_pct', 'decision', 'change_bps', 'vote', 'stance', 'composite', 'resolution', 'minutes', 'governor', ...Object.keys(DIM)],
        C.map(c => [c.cycle, c.repo, c.action, c.bps, c.vote, (c.facts || {}).stance || '', c.score, c.res, c.min, c.gov, ...Object.keys(DIM).map(k => c.dims ? c.dims[k] : '')])),
    });
    const yearBox = h('div', { class: 'arow' }, F.controls), meetBox = h('div', { class: 'arow' }, F.controls);
    const view = h('div', { class: 'arch' }, F.plot);
    let year = years[years.length - 1], cur = N - 1 >= 0 ? N - 1 : N;
    function show(i) {
      cur = i;
      const c = C[i];
      view.innerHTML = `<h4 class="arch-h">Meeting of ${longDate(T[i])}</h4>` + strip(i) + takeaways(i) +
        `<details class="arch-more" open><summary>Executive summary</summary><div class="exec">${summary(i)}</div></details>` +
        `<details class="arch-more"><summary>Documents and key phrases</summary>${docs(i)}</details>`;
      for (const b of meetBox.querySelectorAll('button')) b.setAttribute('aria-pressed', String(+b.dataset.i === i));
    }
    function meetings() {
      meetBox.innerHTML = '';
      const idx = C.map((c, i) => i).filter(i => C[i].cycle.startsWith(year));
      h('span', { class: 'alab' }, meetBox, 'Meeting');
      for (const i of idx) {
        const c = C[i], b = h('button', { type: 'button', class: 'mtg', 'data-i': i, 'aria-pressed': 'false', title: `${fmtDate(T[i])}: ${c.action}${c.score != null ? ', tone ' + sg(c.score) : ''}` }, meetBox);
        b.innerHTML = `<span>${MON[new Date(T[i]).getUTCMonth()]}</span><i class="${c.action}">${c.action === 'hold' ? '–' : c.action === 'hike' ? '▲' : '▼'}</i>`;
        b.addEventListener('click', () => show(i));
      }
      if (!C[cur].cycle.startsWith(year)) show(idx[idx.length - 1]); else show(cur);
    }
    h('span', { class: 'alab' }, yearBox, 'Year');
    const sel = h('select', { 'aria-label': 'Year' }, yearBox);
    sel.innerHTML = years.map(y => `<option${y === year ? ' selected' : ''}>${y}</option>`).join('');
    sel.addEventListener('change', () => { year = sel.value; meetings(); });
    year = C[cur].cycle.slice(0, 4); sel.value = year;
    meetings();

    // Every meeting at a glance.
    const G = figure(grid, {
      span: 'c12', title: 'Every meeting at a glance',
      sub: 'Decision, vote and tone of each meeting, newest first. The bar runs left for dovish language and right for hawkish. Click a row to open it above.',
      source: 'RBI; RBI Sentinel',
    });
    const wrap = h('div', { class: 'mxwrap' }, G.plot);
    const t = h('table', { class: 'mx mtgs' }, wrap);
    t.innerHTML = '<thead><tr><th>Meeting</th><th>Decision</th><th>Repo</th><th>Vote</th><th class="tb">Tone</th><th>Resolution</th><th>Minutes</th><th>Governor</th></tr></thead>';
    const tb = h('tbody', {}, t);
    for (let i = N; i >= 0; i--) {
      const c = C[i];
      const tr = h('tr', { class: 'm', tabindex: 0, role: 'button' }, tb);
      const w = c.score == null ? 0 : Math.abs(c.score) * 50;
      tr.innerHTML = `<td><span class="nm">${fmtDate(T[i])}</span></td><td>${c.action === 'hold' ? 'Hold' : `${cap(c.action)} ${Math.abs(c.bps)} bp`}</td><td>${num(c.repo, 2)}%</td><td>${c.vote ? esc(c.vote) : '–'}</td>` +
        `<td class="tb"><span class="tbar"><span class="tz"></span><span class="tf ${c.score >= 0 ? 'hk' : 'dv'}" style="${c.score >= 0 ? 'left:50%' : `left:${50 - w}%`};width:${w}%"></span></span><em>${sg(c.score)}</em></td>` +
        `<td>${sg(c.res)}</td><td>${sg(c.min)}</td><td>${sg(c.gov)}</td>`;
      const go = () => { year = c.cycle.slice(0, 4); sel.value = year; cur = i; meetings(); F.f.scrollIntoView({ behavior: 'smooth', block: 'start' }); };
      tr.addEventListener('click', go);
      tr.addEventListener('keydown', ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); go(); } });
    }
    grid.note(`<b>${C.length} meetings</b> from ${meetingName(C[0])} to ${meetingName(C[N])}, each with its stored summary, scores and source documents.`);
    grid.summary(`${C.length} meetings since ${new Date(T[0]).getUTCFullYear()}`);
  }

  /* ── 06 Live test ────────────────────────────────── */
  function live() {
    const rows = D.live || [];
    if (!rows.length) return;
    const grid = section('live', 'The live test', '', '');
    const n = rows.length;
    const agree = rows.filter(r => Math.sign(+r.tone_change) === Math.sign(+r.y10_change_bps) && +r.tone_change !== 0).length;
    const before = rows.filter(r => r.scored_before_close === 'yes').length;
    const F = figure(grid, {
      span: 'c12', title: `${cap(word(n))} meeting${n > 1 ? 's' : ''} scored live; the 10-year yield moved the way the tone did ${agree === n ? (n === 1 ? 'that day' : n === 2 ? 'both times' : 'every time') : `${word(agree)} time${agree === 1 ? '' : 's'} out of ${word(n)}`}`,
      sub: `Since October 2026 each new meeting is scored as soon as its documents appear and the score is logged with a timestamp, before the bond market closes, so the record cannot be fitted after the fact. ${cap(word(before))} of ${word(n)} were scored before the close. The tone logged is the reading at that moment, usually before the Minutes exist, so it can differ from the composite above. Too few meetings yet to judge; the table only grows.`,
      source: 'RBI Sentinel live log; 10-year government bond closing yields',
      csv: () => csv('rbi-sentinel-live-log', Object.keys(rows[0]), rows.map(r => Object.values(r))),
    });
    const wrap = h('div', { class: 'mxwrap' }, F.plot);
    const t = h('table', { class: 'mx live' }, wrap);
    t.innerHTML = '<thead><tr><th>Meeting</th><th>Scored at (IST)</th><th>Before close</th><th>Decision</th><th>Tone</th><th>Change</th><th>10-year yield</th><th>Change</th></tr></thead>';
    h('tbody', {}, t).innerHTML = rows.map(r => `<tr class="m nolink"><td><span class="nm">${fmtDate(P(r.policy_cycle))}</span></td><td>${esc(r.scored_at_ist)}</td><td>${r.scored_before_close === 'yes' ? 'Yes' : 'No'}</td>` +
      `<td>${esc(cap(r.rate_action))}${r.rate_action !== 'hold' ? ' ' + esc(r.rate_change_bps) + ' bp' : ''}</td><td>${sg(+r.tone)}</td><td>${signed(+r.tone_change, 2)}</td>` +
      `<td>${num(+r.y10_close, 3)}%</td><td>${signed(+r.y10_change_bps, 1)} bp</td></tr>`).join('');
    grid.note(`<b>Each new meeting is scored live</b> and logged before the bond market closes.`);
    grid.summary(`${cap(word(n))} live meeting${n > 1 ? 's' : ''}`);
  }

  /* ── Notes ───────────────────────────────────────── */
  function method() {
    PG.notes([
      `Each Resolution, set of Minutes and Governor’s Statement is scored from −1 (dovish) to +1 (hawkish) by model ${esc(D.model_version)}. The meeting’s composite weights the Minutes ${num(D.weights.min * 100, 0)}%, the Resolution ${num(D.weights.res * 100, 0)}% and the Governor’s Statement ${num(D.weights.gov * 100, 0)}%, reweighted over the documents available.`,
      'A composite above +0.05 reads hawkish, below −0.05 dovish, and in between neutral.',
      'The five sub-dimensions are scored on the same −1 to +1 scale and weighted across documents in the same way.',
      'Decisions, votes, stances, projections and the next meeting date are read from the documents by pattern matching. Where a pattern does not match, the page shows a dash rather than a guess.',
      'The executive summary and takeaways are the ones stored when each meeting was scored; the takeaways are assembled from stored facts and scores.',
      'Follow the RBI is read from rbi.org.in each time this page is rebuilt (every weekday evening and on Saturdays): the press-release and speech archives for this year and last, and the Monetary Policy Report’s page. Only titles, dates and links are kept; each document opens on the RBI’s site.',
      'Press releases are sorted by their titles into four kinds. Daily market operations, auctions and their results, penalties, licences and co-operative bank notices are left out as routine. Each flagship card shows the newest edition found; speakers and occasions are read from each speech’s title.',
      'Scores are quantitative estimates for research. They are not investment advice.',
    ], D.problems);
  }

  PG.theme();
  lead();
  keyFigures();
  latest();
  follow();
  signals();
  history();
  archive();
  live();
  method();
  PG.navigation();
})();
