/* Bizkaibus dashboard. Reads only the pipeline tables in data/ (copied from
   data/derived/bus/ by tools/sync_data.py). Text figures come from numbers.json;
   charts and the line card read the pipeline CSVs as they are. */
(() => {
  'use strict';

  const FAMS = ['Creditrans', 'Gizatrans', 'Gazte 70 / Gazte Oro', 'Bidai 50 / 70 / Oro',
    'Billete ocasional', 'BAT / MUGI', 'Bilbao Bizkaia Card', 'Otros'];
  // Reference categorical palette, dark steps, fixed order (validated: adjacent CVD dE >= 8.4).
  const FAM_COL = ['#3987e5', '#d95926', '#199e70', '#c98500', '#d55181', '#008300', '#9085e9', '#e66767'];
  const C = { riders: '#d95926', trips: '#3987e5', ink: '#f0efec', ink2: '#c3c2b7', muted: '#9a988f', grid: '#2c2c2a', surface: '#1a1a19', nodata: '#55554f' };
  // Sequential amber ramp for the dark map: the lowest step is still a clear amber on the
  // near-black panel, the highest is pale yellow. The selected line uses a separate cyan accent.
  const RPT_STEPS = [10, 20, 30, 40, 50];
  const RPT_COLS = ['#8c5a1c', '#b06c19', '#d08619', '#e8a32e', '#f6c45d', '#fde69b'];
  const rptColor = d3.scaleThreshold(RPT_STEPS, RPT_COLS);
  // Riders change 2022-2025: blue for a fall, then the same amber ramp for growth.
  const CHG_STEPS = [0, 20, 40, 60, 80];
  const CHG_COLS = ['#9085e9', '#8c5a1c', '#b06c19', '#d08619', '#f6c45d', '#fde69b'];
  const chgColor = d3.scaleThreshold(CHG_STEPS, CHG_COLS);
  const SEL = '#5fd3f3';
  // Public repository with the pipeline (pipeline/bus/, numbers.json);
  // when set, the popover and the footer link to the files there.
  const REPO = 'https://github.com/GeiserX/bizkaia-datos-2026';
  // File URL prefix in that repository, e.g. 'https://github.com/<owner>/<repo>/blob/main/'.
  const REPO_BLOB = 'https://github.com/GeiserX/bizkaia-datos-2026/blob/main/';
  // Human names and links for the dataset tags of numbers.json.
  const DS = {
    'ODB:bizkaibus#personas-viajeras-por-tipo-de-titulo': ['Open Data Bizkaia, «Bizkaibus»: personas viajeras por tipo de título', 'https://www.opendatabizkaia.eus/es/dataset/bizkaibus'],
    'ODB:bizkaibus-expediciones-refuerzos#programadas+refuerzos': ['Open Data Bizkaia, «Bizkaibus: expediciones y refuerzos» (planificados)', 'https://www.opendatabizkaia.eus/es/dataset/bizkaibus-expediciones-refuerzos'],
    'ODB:informacion-geografica-de-rutas-y-paradas-de-bizkaibus': ['Open Data Bizkaia, rutas y paradas de Bizkaibus', 'https://www.opendatabizkaia.eus/es/dataset/informacion-geografica-de-rutas-y-paradas-de-bizkaibus'],
    'ODB:memoria-anual-hacienda-foral-irpf#AV111-2023': ['Open Data Bizkaia, memoria de Hacienda Foral: IRPF, tabla AV111 (2023)', 'https://www.opendatabizkaia.eus/es/dataset/memoria-anual-hacienda-foral-irpf'],
    'DFB:memoria-bizkaibus-2024': ['Diputación Foral de Bizkaia, Memoria Bizkaibus 2024', 'https://www.bizkaia.eus/documents/d/bizkaibus/05-memoria-2024_c'],
    'DFB:memoria-bizkaibus-2025': ['Diputación Foral de Bizkaia, Memoria Bizkaibus 2025', 'https://www.bizkaia.eus/documents/d/bizkaibus/05-memoria-2025_c'],
    'DFB:acuerdos-descuentos-barik-bizkaibus': ['Acuerdos y avisos de la Diputación Foral de Bizkaia y prensa (ver «Fuentes»)', '#fuentes'],
  };
  const TOWNS = [['BILBAO', 'Bilbao'], ['BARAKALDO', 'Barakaldo'], ['GETXO', 'Getxo'], ['DURANGO', 'Durango'],
    ['MUNGIA', 'Mungia'], ['GERNIKA-LUMO', 'Gernika'], ['BERMEO', 'Bermeo'], ['BALMASEDA', 'Balmaseda'],
    ['LEKEITIO', 'Lekeitio'], ['SANTURTZI', 'Santurtzi'], ['GALDAKAO', 'Galdakao'], ['ONDARROA', 'Ondarroa'],
    ['IGORRE', 'Igorre'], ['PLENTZIA', 'Plentzia'], ['MARKINA-XEMEIN', 'Markina'], ['MUSKIZ', 'Muskiz'],
    ['ORDUÑA', 'Urduña'], ['URDUÑA/ORDUÑA', 'Urduña'], ['KARRANTZA HARANA/VALLE DE CARRANZA', 'Karrantza']];
  const DOWNLOADS = ['numbers.json', 'system_year.csv', 'riders_month.csv', 'riders_line_month.csv', 'lines.csv',
    'trips_line_year.csv', 'groups_year.csv', 'tickets_year_detail.csv', 'line_municipios.csv', 'fleet.csv',
    'irpf_av111_2023.csv', 'routes.geojson', 'stops.geojson'];
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  const D = {};
  const S = { lang: 'es', mode: 'total', year: null, line: null, muni: null, group: '', hidden: new Set(),
    sort: { key: 'riders_2025', dir: -1 }, filter: '', mapZoom: null, mapMode: 'rpt', monthPlay: null, yearTimer: null };

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const isTrue = (v) => v === true || v === 'True' || v === 'true';
  const has = (v) => v !== null && v !== undefined && v !== '' && !Number.isNaN(v);
  const norm = (s) => String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

  // ---------- i18n and formatting ----------
  // Numbers use Spanish separators in both languages (Basque writes 1.328.218 and 41,4 too).
  // Browsers often ship no Basque number data and fall back to English, so we never ask Intl for 'eu'.
  const t = (k) => (I18N[S.lang] && I18N[S.lang][k] !== undefined ? I18N[S.lang][k] : (I18N.es[k] !== undefined ? I18N.es[k] : k));
  const hasOwn = (k) => I18N[S.lang] && I18N[S.lang][k] !== undefined;
  const nf = (d, o = {}) => new Intl.NumberFormat('es-ES', { minimumFractionDigits: d, maximumFractionDigits: d, useGrouping: 'always', ...o });
  const MONTHS_EU = ['urtarrila', 'otsaila', 'martxoa', 'apirila', 'maiatza', 'ekaina', 'uztaila', 'abuztua', 'iraila', 'urria', 'azaroa', 'abendua'];
  const MONTHS_EU_IN = ['urtarrilean', 'otsailean', 'martxoan', 'apirilean', 'maiatzean', 'ekainean', 'uztailean', 'abuztuan', 'irailean', 'urrian', 'azaroan', 'abenduan'];
  const euYearKo = (y) => { const d = y % 100; return `${y}${(d % 10 === 1 || d % 10 === 5 || d % 20 === 10) ? 'eko' : 'ko'}`; };
  function monthLabel(y, m, inessive = false) {
    if ((fmtLang || S.lang) === 'eu') return `${euYearKo(y)} ${(inessive ? MONTHS_EU_IN : MONTHS_EU)[m - 1]}`;
    return new Intl.DateTimeFormat('es-ES', { month: 'long', year: 'numeric' }).format(new Date(y, m - 1, 15));
  }
  // Official spellings the uppercase source loses.
  const NAME_FIX = { 'Valle de Trapaga-Trapagaran': 'Valle de Trápaga-Trapagaran' };
  function titleCase(s) {
    const r = String(s).toLowerCase()
      .replace(/(^|[\s\-/(])(\p{L})/gu, (m, a, b) => a + b.toUpperCase())
      .replace(/ (De|Del|Y|La|Las|Los) /g, (m) => m.toLowerCase());
    return NAME_FIX[r] || r;
  }
  function listFmt(items) {
    return items.length < 2 ? items.join('') : `${items.slice(0, -1).join(', ')} ${t('and')} ${items[items.length - 1]}`;
  }
  // Percent: Spanish "41,4 %", Basque "% 41,4" (Euskara Batuaren Eskuliburua: the symbol goes
  // before the number, with a space). A sign belongs to the number: "+15,7 %" / "% +15,7".
  // Round first, so a value that rounds to zero never prints as "−0,0 %".
  // fmtLang lets a Spanish fallback string keep Spanish formats inside the Basque view.
  let fmtLang = null;
  function pctText(v, d, signed) {
    const r = Number(Math.abs(v).toFixed(d));
    const sign = r === 0 ? '' : (v < 0 ? '−' : (signed ? '+' : ''));
    const n = nf(d).format(r);
    return (fmtLang || S.lang) === 'eu' ? `%\u00a0${sign}${n}` : `${sign}${n}\u00a0%`;
  }
  const F = {
    int: (v) => nf(0).format(v),
    dec1: (v) => nf(1).format(v),
    dec2: (v) => nf(2).format(v),
    pct: (v) => pctText(v, 1, false),
    pct0: (v) => pctText(v, 0, false),
    spct: (v) => pctText(v, 1, true),
    mill: (v) => `${nf(2).format(v / 1e6)} ${t('million')}`,
    millv: (v) => nf(2).format(v / 1e6),
    eur: (v) => `${nf(0).format(v)}\u00a0€`,
    month: (v) => { const [y, m] = String(v).split('-').map(Number); return monthLabel(y, m); },
    monthin: (v) => { const [y, m] = String(v).split('-').map(Number); return monthLabel(y, m, true); },
    ratio: (v) => `${nf(1).format(v)} ${t('times')}`,
    list: (v) => listFmt(String(v).split('; ').map(titleCase)),
    code: (v) => String(v),
  };
  // Axis ticks: 500 mil / 500 mila, 1,5 M.
  const compact = (v) => {
    if (Math.abs(v) >= 1e6) return `${nf(Math.abs(v) % 1e6 ? 1 : 0).format(v / 1e6)} M`;
    if (Math.abs(v) >= 1e3) return `${nf(0).format(v / 1e3)} ${S.lang === 'eu' ? 'mila' : 'mil'}`;
    return nf(0).format(v);
  };
  const fmtOr = (v, f) => (has(v) ? F[f](v) : '—');

  function num(id) {
    const e = D.numMap.get(id);
    if (!e) throw new Error(`numbers.json has no entry "${id}"`);
    return e;
  }
  function numBtn(id, fmt) {
    const e = num(id);
    if (!F[fmt]) throw new Error(`unknown format ${fmt}`);
    return `<button type="button" class="num${fmt === 'list' ? ' wrap' : ''}" data-n="${esc(id)}" aria-haspopup="dialog">${esc(F[fmt](e.value))}</button>`;
  }
  function tpl(key) {
    fmtLang = hasOwn(key) ? null : 'es';
    try { return tplInner(key); } finally { fmtLang = null; }
  }
  function tplInner(key) {
    return esc(t(key)).replace(/\{([^}|]+)(?:\|([a-z0-9]+))?\}/g, (m, id, fmt) => {
      if (id.startsWith('@')) {
        const l = D.lineMap.get(id.slice(1));
        return `<button type="button" class="num wrap" data-pick="line:${esc(l.line)}">${esc(`${l.line} (${l.name})`)}</button>`;
      }
      return numBtn(id, fmt || 'int');
    });
  }

  function applyText() {
    document.documentElement.lang = S.lang;
    document.title = t('doc.title');
    $$('[data-i18n]').forEach((el) => { el.textContent = t(el.dataset.i18n); });
    $$('[data-i18n-tpl]').forEach((el) => {
      el.innerHTML = tpl(el.dataset.i18nTpl);
      if (!hasOwn(el.dataset.i18nTpl)) el.setAttribute('lang', 'es'); else el.removeAttribute('lang');
    });
    $$('[data-n-direct]').forEach((el) => { const [id, f] = el.dataset.nDirect.split('|'); el.innerHTML = numBtn(id, f) + (f === 'millv' ? ` <span class="kpi-u">${esc(t('million'))}</span>` : ''); });
    $$('[data-i18n-ph]').forEach((el) => { el.placeholder = t(el.dataset.i18nPh); });
    $$('[data-i18n-aria]').forEach((el) => { el.setAttribute('aria-label', t(el.dataset.i18nAria)); });
    $$('.lang button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.lang === S.lang)));
    setPlayLabel($('#play-months'), !!S.monthPlay, 's2.play');
    setPlayLabel($('#play-years'), !!S.yearTimer, 's3.play');
    renderDownloads();
    renderEventSources();
    renderHeatLegend();
    const fr = $('#foot-repo');
    if (REPO) { fr.hidden = false; const a = $('a', fr); a.href = REPO; a.textContent = REPO; }
  }
  function renderHeatLegend() {
    const el = $('#legend-heat');
    const labels = [''].concat(RPT_STEPS.map((v) => nf(0).format(v)));
    el.innerHTML = `<span>${esc(t('s3.legend'))}</span>
      <span><span class="ramp" aria-hidden="true">${RPT_COLS.map((c) => `<span style="background:${c}"></span>`).join('')}</span><br>
      <span class="ramp-l" aria-hidden="true">${labels.map((l) => `<span>${l}</span>`).join('')}</span></span>
      <span><span class="sw" style="background:${SEL}"></span>${esc(t('s3.legend.sel'))}</span>`;
  }
  function setPlayLabel(btn, playing, key) {
    btn.setAttribute('aria-pressed', String(playing));
    $('.ico', btn).textContent = playing ? '❚❚' : '▶';
    $('span[data-i18n]', btn).textContent = playing ? t('s2.pause') : t(key);
  }

  // ---------- tooltip and number popover ----------
  const tip = $('#tip');
  function showTip(html, x, y) {
    tip.innerHTML = html;
    tip.hidden = false;
    const r = tip.getBoundingClientRect();
    let L = x + 14; let T = y + 14;
    if (L + r.width > innerWidth - 8) L = x - r.width - 14;
    if (T + r.height > innerHeight - 8) T = y - r.height - 14;
    tip.style.left = `${Math.max(8, L)}px`;
    tip.style.top = `${Math.max(8, T)}px`;
  }
  const hideTip = () => { tip.hidden = true; };
  const row = (k, v, sw) => `<div class="row"><span>${sw ? `<span class="sw" style="background:${sw}"></span>` : ''}${esc(k)}</span><b>${esc(v)}</b></div>`;

  const pop = $('#pop');
  let popReturn = null;
  function openPop(id, anchor) {
    const e = num(id);
    $('#pop-h').textContent = e.label_es;
    const ds = (e.datasets || []).map((d) => {
      const m = DS[d];
      return m ? `<a href="${esc(m[1])}"${m[1].startsWith('#') ? '' : ' rel="noopener"'}>${esc(m[0])}</a>` : `<code>${esc(d)}</code>`;
    }).join('<br>');
    const script = REPO_BLOB ? `<a href="${esc(`${REPO_BLOB}${e.script}`)}" rel="noopener"><code>${esc(e.script || '')}</code></a>` : `<code>${esc(e.script || '')}</code>`;
    $('#pop-b').innerHTML = `<dl>
      <dt>${esc(t('pop.def'))}</dt><dd lang="es">${esc(e.definition || '')}</dd>
      <dt>${esc(t('pop.src'))}</dt><dd lang="es">${ds}</dd>
      ${e.caveat ? `<dt>${esc(t('pop.caveat'))}</dt><dd lang="es">${esc(e.caveat)}</dd>` : ''}
      <dt>${esc(t('pop.script'))}</dt><dd>${script} · ${esc(t('pop.entry'))} <a href="data/numbers.json"><code>${esc(id)}</code></a></dd></dl>`;
    pop.hidden = false;
    const a = anchor.getBoundingClientRect();
    const p = pop.getBoundingClientRect();
    let L = Math.min(a.left, innerWidth - p.width - 12);
    let T = a.bottom + 8;
    if (T + p.height > innerHeight - 8) T = Math.max(8, a.top - p.height - 8);
    pop.style.left = `${Math.max(12, L)}px`;
    pop.style.top = `${T}px`;
    popReturn = anchor;
    $('#pop-x').focus();
  }
  function closePop() {
    if (pop.hidden) return;
    pop.hidden = true;
    if (popReturn && document.contains(popReturn)) popReturn.focus();
    popReturn = null;
  }

  // ---------- chart scaffolding ----------
  function frame(el, m) {
    el.innerHTML = '';
    const w = Math.max(240, el.clientWidth);
    const h = Math.max(140, el.clientHeight);
    const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${w} ${h}`).attr('preserveAspectRatio', 'none').attr('focusable', 'false');
    const g = svg.append('g').attr('transform', `translate(${m.l},${m.t})`);
    return { svg, g, w, h, iw: w - m.l - m.r, ih: h - m.t - m.b };
  }
  function yGrid(g, y, iw, ticks, fmt) {
    g.append('g').attr('class', 'grid').call(d3.axisLeft(y).ticks(ticks).tickSize(-iw).tickFormat(''));
    g.append('g').attr('class', 'axis').call(d3.axisLeft(y).ticks(ticks).tickSize(0).tickPadding(8).tickFormat(fmt)).call((a) => a.select('.domain').remove());
  }
  const narrow = () => innerWidth < 600;

  // ---------- section 1: two curves ----------
  function drawIndex() {
    const el = $('#c-index');
    el.setAttribute('aria-label', t('s1.chart'));
    const rows = D.system.filter((r) => r.year >= 2021);
    const base = rows.find((r) => r.year === 2022);
    const m = { t: 16, r: narrow() ? 104 : 150, b: 28, l: 40 };
    const f = frame(el, m);
    const x = d3.scalePoint(rows.map((r) => r.year), [0, f.iw]).padding(0.15);
    const series = [
      { key: 'riders', col: C.riders, label: t('s1.riders'), n: 'riders_growth_2022_2025_pct', v: (r) => r.riders_odb / base.riders_odb * 100 },
      { key: 'trips', col: C.trips, label: t('s1.trips'), n: 'trips_matched_growth_2022_2025_pct', v: (r) => r.trips_matched_lines / base.trips_matched_lines * 100 },
    ];
    const all = rows.flatMap((r) => series.map((s) => s.v(r)));
    const y = d3.scaleLinear([Math.min(80, d3.min(all)), d3.max(all)], [f.ih, 0]).nice();
    yGrid(f.g, y, f.iw, 5, (d) => nf(0).format(d));
    f.g.append('g').attr('class', 'axis').attr('transform', `translate(0,${f.ih})`).call(d3.axisBottom(x).tickSize(0).tickPadding(10)).call((a) => a.select('.domain').attr('stroke', '#4a4a46'));
    f.g.append('line').attr('x1', 0).attr('x2', f.iw).attr('y1', y(100)).attr('y2', y(100)).attr('stroke', '#4a4a46');
    series.forEach((s) => {
      const line = d3.line().x((r) => x(r.year)).y((r) => y(s.v(r))).curve(d3.curveMonotoneX);
      const p = f.g.append('path').datum(rows).attr('fill', 'none').attr('stroke', s.col).attr('stroke-width', 2.5).attr('d', line);
      if (!reduceMotion) {
        const L = p.node().getTotalLength();
        p.attr('stroke-dasharray', `${L} ${L}`).attr('stroke-dashoffset', L).transition().duration(1400).ease(d3.easeCubicOut).attr('stroke-dashoffset', 0);
      }
      f.g.selectAll(null).data(rows).join('circle').attr('cx', (r) => x(r.year)).attr('cy', (r) => y(s.v(r))).attr('r', 4).attr('fill', s.col).attr('stroke', C.surface).attr('stroke-width', 2);
      const last = rows[rows.length - 1];
      const tx = f.g.append('text').attr('class', 'dlabel halo').attr('x', x(last.year) + 10).attr('y', y(s.v(last)) + 4);
      tx.append('tspan').text(`${F.spct(num(s.n).value)}`).attr('fill', s.col);
      f.g.append('text').attr('class', 'dlabel sub halo').attr('x', x(last.year) + 10).attr('y', y(s.v(last)) + 20).text(s.label);
    });
    hoverYears(f, rows, x, (r) => `<b>${r.year}</b>${row(t('tip.riders'), F.int(r.riders_odb), C.riders)}${row(t('tip.trips'), F.int(r.trips_matched_lines), C.trips)}`);
  }
  function hoverYears(f, rows, x, html) {
    const rule = f.g.append('line').attr('y1', 0).attr('y2', f.ih).attr('stroke', C.ink2).attr('stroke-width', 1).attr('opacity', 0);
    f.g.append('rect').attr('width', f.iw).attr('height', f.ih).attr('fill', 'transparent')
      .on('pointermove', (ev) => {
        const [mx] = d3.pointer(ev);
        const r = rows.reduce((a, b) => (Math.abs(x(b.year) - mx) < Math.abs(x(a.year) - mx) ? b : a));
        rule.attr('x1', x(r.year)).attr('x2', x(r.year)).attr('opacity', 0.5);
        showTip(html(r), ev.clientX, ev.clientY);
      })
      .on('pointerleave', () => { rule.attr('opacity', 0); hideTip(); });
  }

  function drawRpt() {
    const el = $('#c-rpt');
    el.setAttribute('aria-label', t('s1.rpt.chart'));
    const rows = D.system.filter((r) => has(r.riders_per_trip_matched));
    const m = { t: 24, r: 10, b: 28, l: 36 };
    const f = frame(el, m);
    const x = d3.scaleBand(rows.map((r) => r.year), [0, f.iw]).padding(0.35);
    const y = d3.scaleLinear([0, d3.max(rows, (r) => r.riders_per_trip_matched)], [f.ih, 0]).nice();
    yGrid(f.g, y, f.iw, 4, (d) => nf(0).format(d));
    f.g.append('g').attr('class', 'axis').attr('transform', `translate(0,${f.ih})`).call(d3.axisBottom(x).tickSize(0).tickPadding(10)).call((a) => a.select('.domain').attr('stroke', '#4a4a46'));
    const bw = x.bandwidth();
    const bars = f.g.selectAll(null).data(rows).join('path').attr('fill', C.riders)
      .attr('d', (r) => barPath(x(r.year), f.ih, bw, reduceMotion ? f.ih - y(r.riders_per_trip_matched) : 0));
    if (!reduceMotion) bars.transition().duration(900).delay((r, i) => i * 120).attrTween('d', (r) => (k) => barPath(x(r.year), f.ih, bw, k * (f.ih - y(r.riders_per_trip_matched))));
    [rows[0], rows[rows.length - 1]].forEach((r) => {
      f.g.append('text').attr('class', 'dlabel').attr('text-anchor', 'middle').attr('x', x(r.year) + bw / 2).attr('y', y(r.riders_per_trip_matched) - 8).text(F.dec2(r.riders_per_trip_matched));
    });
    f.g.selectAll(null).data(rows).join('rect').attr('x', (r) => x(r.year) - x.step() * x.paddingInner() / 2).attr('width', x.step()).attr('y', 0).attr('height', f.ih).attr('fill', 'transparent')
      .on('pointermove', (ev, r) => showTip(`<b>${r.year}</b>${row(t('tip.rpt'), F.dec2(r.riders_per_trip_matched))}${row(t('tip.riders'), F.int(r.riders_odb))}${row(t('tip.trips'), F.int(r.trips_matched_lines))}`, ev.clientX, ev.clientY))
      .on('pointerleave', hideTip);
  }
  // Bar with 4px rounded data end, square at the baseline.
  function barPath(x0, base, w, h) {
    const r = Math.min(4, w / 2, h);
    if (h <= 0) return `M${x0},${base}h${w}v0h${-w}Z`;
    return `M${x0},${base}V${base - h + r}Q${x0},${base - h} ${x0 + r},${base - h}H${x0 + w - r}Q${x0 + w},${base - h} ${x0 + w},${base - h + r}V${base}Z`;
  }

  // ---------- section 2: months and ticket mix ----------
  function renderTixLegend() {
    const el = $('#legend-tix');
    if (S.mode === 'total') {
      el.innerHTML = `<span><span class="sw" style="background:${C.riders}"></span>${esc(t('s2.total'))}</span>`;
      return;
    }
    el.innerHTML = FAMS.map((f, i) => `<button type="button" aria-pressed="${!S.hidden.has(f)}" data-fam="${esc(f)}"><span class="sw" style="background:${FAM_COL[i]}"></span>${esc(t(`fam.${f}`))}</button>`).join('');
  }
  function drawMonths(animateFrom) {
    renderTixLegend();
    const el = $('#c-months');
    el.setAttribute('aria-label', t('s2.chart'));
    const rows = D.months;
    const m = { t: 40, r: 14, b: 28, l: narrow() ? 40 : 52 };
    const f = frame(el, m);
    const x = d3.scaleTime([new Date(rows[0].year, rows[0].month - 1, 1), new Date(rows[rows.length - 1].year, rows[rows.length - 1].month, 1)], [0, f.iw]);
    const xm = (r) => x(new Date(r.year, r.month - 1, 15));
    const keys = FAMS.filter((k) => !S.hidden.has(k));
    let y; let layers = null;
    if (S.mode === 'total') {
      y = d3.scaleLinear([0, d3.max(rows, (r) => r.riders)], [f.ih, 0]).nice();
    } else {
      const st = d3.stack().keys(keys).value((r, k) => r[k] || 0);
      if (S.mode === 'share') st.offset(d3.stackOffsetExpand);
      layers = st(rows);
      y = d3.scaleLinear([0, S.mode === 'share' ? 1 : d3.max(layers.length ? layers[layers.length - 1] : [[0, 1]], (d) => d[1])], [f.ih, 0]).nice();
    }
    const yfmt = S.mode === 'share' ? (d) => pctText(d * 100, 0, false) : (d) => compact(d);
    yGrid(f.g, y, f.iw, 5, yfmt);
    f.g.append('g').attr('class', 'axis').attr('transform', `translate(0,${f.ih})`)
      .call(d3.axisBottom(x).ticks(d3.timeYear.every(1)).tickSize(4).tickFormat(d3.timeFormat('%Y'))).call((a) => a.select('.domain').attr('stroke', '#4a4a46'));

    // policy markers from events.json
    // Barik discount bands on the lower label row, the Bidai launch on the upper one, so they never collide.
    const ev = D.events;
    const point = ev.find((e) => e.kind === 'point');
    const ann = f.g.append('g');
    const xMax = x.range()[1];
    ev.filter((e) => e.kind === 'range').forEach((band, i) => {
      const x0 = Math.max(0, x(new Date(band.date))); const x1 = Math.min(xMax, x(new Date(band.end)));
      if (x1 <= x0) return;
      const pc = Number((band.label_es.match(/(\d+)\s*%/) || [])[1]);
      ann.append('rect').attr('x', x0).attr('width', x1 - x0).attr('y', 0).attr('height', f.ih).attr('fill', '#ffffff').attr('opacity', i ? 0.035 : 0.065)
        .append('title').text(band.label_es);
      ann.append('line').attr('x1', x0).attr('x2', x0).attr('y1', -8).attr('y2', f.ih).attr('stroke', C.muted).attr('stroke-dasharray', '2 3');
      const lab = ann.append('text').attr('class', 'lbl halo').attr('x', x0 + 4).attr('y', -4).text(`Barik −${pctText(pc, 0, false)}`);
      lab.append('title').text(band.label_es);
      if (x0 + 4 + lab.node().getComputedTextLength() > xMax + m.r) lab.attr('x', xMax + m.r - 2).attr('text-anchor', 'end');
    });
    if (point) {
      const px = x(new Date(point.date));
      ann.append('line').attr('x1', px).attr('x2', px).attr('y1', -22).attr('y2', f.ih).attr('stroke', C.ink2).attr('stroke-width', 1.5);
      ann.append('text').attr('class', 'lbl halo').attr('x', px + 4).attr('y', -20).text(narrow() ? t('ev.bidai.short') : t('ev.bidai')).append('title').text(point.label_es);
    }

    const clipId = 'clip-months';
    f.svg.append('defs').append('clipPath').attr('id', clipId).append('rect').attr('x', 0).attr('y', -m.t).attr('height', f.h).attr('width', f.iw);
    const plot = f.g.append('g').attr('clip-path', `url(#${clipId})`);
    if (S.mode === 'total') {
      const area = d3.area().x(xm).y0(f.ih).y1((r) => y(r.riders)).curve(d3.curveMonotoneX);
      const line = d3.line().x(xm).y((r) => y(r.riders)).curve(d3.curveMonotoneX);
      plot.append('path').datum(rows).attr('fill', C.riders).attr('opacity', 0.16).attr('d', area);
      plot.append('path').datum(rows).attr('fill', 'none').attr('stroke', C.riders).attr('stroke-width', 2).attr('d', line);
      const rec = num('record_month').value; const low = num('lowest_month').value;
      [[rec, t('s2.record')], [low, t('s2.lowest')]].forEach(([ym, lab]) => {
        const [yy, mm] = ym.split('-').map(Number);
        const r = rows.find((d) => d.year === yy && d.month === mm);
        if (!r) return;
        plot.append('circle').attr('cx', xm(r)).attr('cy', y(r.riders)).attr('r', 5).attr('fill', C.riders).attr('stroke', C.surface).attr('stroke-width', 2);
        // record label sits left of its dot, so it never reaches the event labels above the plot
        plot.append('text').attr('class', 'dlabel halo').attr('x', xm(r) + (ym === low ? 10 : -10)).attr('y', y(r.riders) + 4).attr('text-anchor', ym === low ? 'start' : 'end').text(lab);
      });
    } else {
      const area = d3.area().x((d) => xm(d.data)).y0((d) => y(d[0])).y1((d) => y(d[1])).curve(d3.curveMonotoneX);
      const flat = d3.area().x((d) => xm(d.data)).y0((d) => y(d[0])).y1((d) => y(d[0])).curve(d3.curveMonotoneX);
      plot.selectAll(null).data(layers).join('path')
        .attr('fill', (L) => FAM_COL[FAMS.indexOf(L.key)]).attr('stroke', C.surface).attr('stroke-width', 0.8)
        .attr('d', animateFrom && !reduceMotion ? flat : area)
        .call((p) => { if (animateFrom && !reduceMotion) p.transition().duration(700).ease(d3.easeCubicOut).attr('d', area); });
    }

    // crosshair + tooltip
    const rule = f.g.append('line').attr('y1', 0).attr('y2', f.ih).attr('stroke', C.ink).attr('opacity', 0);
    const bis = d3.bisector((r) => new Date(r.year, r.month - 1, 15)).center;
    f.g.append('rect').attr('width', f.iw).attr('height', f.ih).attr('fill', 'transparent')
      .on('pointermove', (e) => {
        const [mx] = d3.pointer(e);
        const r = rows[bis(rows, x.invert(mx))];
        rule.attr('x1', xm(r)).attr('x2', xm(r)).attr('opacity', 0.4);
        let html = `<b>${esc(monthLabel(r.year, r.month))}</b>${row(t('s2.total'), F.int(r.riders))}`;
        if (S.mode !== 'total') html += keys.slice().reverse().map((k) => row(t(`fam.${k}`), F.int(r[k] || 0), FAM_COL[FAMS.indexOf(k)])).join('');
        showTip(html, e.clientX, e.clientY);
      })
      .on('pointerleave', () => { rule.attr('opacity', 0); hideTip(); });

    // playback layer
    const readout = f.g.append('text').attr('class', 'dlabel halo').attr('x', 8).attr('y', 18).attr('opacity', 0);
    D.monthsChart = { f, x, xm, rows, clip: f.svg.select(`#${clipId} rect`), readout };
    if (S.monthPlay) resumeMonthPlay();
  }
  function toggleMonthPlay() {
    if (S.monthPlay) { stopMonthPlay(); return; }
    S.monthPlay = { k: 0 };
    setPlayLabel($('#play-months'), true, 's2.play');
    resumeMonthPlay(true);
  }
  function resumeMonthPlay(fromStart) {
    const c = D.monthsChart;
    if (!c || !S.monthPlay) return;
    if (reduceMotion) { stopMonthPlay(); return; }
    const k0 = fromStart ? 0 : S.monthPlay.k;
    const dur = 9000 * (1 - k0);
    c.readout.attr('opacity', 1);
    c.clip.interrupt().transition().duration(dur).ease(d3.easeLinear)
      .tween('play', () => (tt) => {
        const k = k0 + (1 - k0) * tt;
        S.monthPlay.k = k;
        const w = c.f.iw * k;
        c.clip.attr('width', w);
        const r = c.rows[Math.max(0, Math.min(c.rows.length - 1, Math.round(k * (c.rows.length - 1))))];
        c.readout.text(`${monthLabel(r.year, r.month)} · ${F.int(r.riders)}`);
      })
      .on('end', () => { stopMonthPlay(); });
  }
  function stopMonthPlay() {
    const c = D.monthsChart;
    if (c) { c.clip.interrupt().attr('width', c.f.iw); c.readout.attr('opacity', 0); }
    S.monthPlay = null;
    setPlayLabel($('#play-months'), false, 's2.play');
  }

  // ---------- section 3: map ----------
  const rptOf = (code, year) => { const l = D.lineMap.get(code); return l && isTrue(l.in_odb_riders) ? l[`riders_per_trip_${year}`] : null; };
  const chgOf = (code) => { const l = D.lineMap.get(code); return l && isTrue(l.in_odb_riders) ? l.riders_growth_2022_2025_pct : null; };
  const mapVal = (code) => (S.mapMode === 'chg' ? chgOf(code) : rptOf(code, S.year));
  const mapColor = (v) => (S.mapMode === 'chg' ? chgColor(v) : rptColor(v));
  function drawMap() {
    const el = $('#c-map');
    el.innerHTML = '';
    const w = el.clientWidth; const h = el.clientHeight;
    const proj = d3.geoMercator().fitExtent([[12, 12], [w - 12, h - 12]], D.routes);
    const path = d3.geoPath(proj);
    const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${w} ${h}`);
    svg.append('rect').attr('width', w).attr('height', h).attr('fill', 'transparent').on('click', () => { if (S.line || S.muni) select(null, null); });
    const g = svg.append('g');
    const val = (d) => { const v = mapVal(d.properties.line); return has(v) ? v : -1e9; };
    const feats = D.routes.features.slice().sort((a, b) => val(a) - val(b));
    const gr = g.append('g');
    gr.selectAll('path').data(feats).join('path')
      .attr('class', (d) => `route${has(mapVal(d.properties.line)) ? '' : ' nodata'}`)
      .attr('data-line', (d) => d.properties.line)
      .attr('d', path).attr('vector-effect', 'non-scaling-stroke')
      .attr('stroke', (d) => { const v = mapVal(d.properties.line); return has(v) ? mapColor(v) : C.nodata; })
      .attr('stroke-width', 1.6)
      .on('pointermove', (ev, d) => showTip(lineTip(d.properties.line), ev.clientX, ev.clientY))
      .on('pointerleave', hideTip)
      .on('click', (ev, d) => { ev.stopPropagation(); select(d.properties.line, null); });
    const gStops = g.append('g');
    const gTowns = g.append('g');
    const seen = new Set();
    TOWNS.forEach(([key, label]) => {
      if (seen.has(label)) return;
      const pts = D.stopsByMuni.get(key);
      if (!pts || !pts.length) return;
      seen.add(label);
      const c = proj([d3.mean(pts, (p) => p.geometry.coordinates[0]), d3.mean(pts, (p) => p.geometry.coordinates[1])]);
      gTowns.append('text').attr('class', 'town').attr('x', c[0]).attr('y', c[1]).attr('text-anchor', 'middle').text(label);
    });
    const zoom = d3.zoom().scaleExtent([1, 12]).translateExtent([[0, 0], [w, h]]).on('zoom', (e) => {
      g.attr('transform', e.transform);
      gTowns.selectAll('text').style('font-size', `${12 / e.transform.k}px`).style('stroke-width', `${3.5 / e.transform.k}px`);
      gStops.selectAll('circle').attr('r', 3 / e.transform.k).style('stroke-width', `${1 / e.transform.k}px`);
    });
    svg.call(zoom).on('dblclick.zoom', null);
    D.map = { svg, g, gStops, path, proj, zoom, w, h };
    renderMapLegend();
    updateSelection(false);
  }
  function lineTip(code) {
    const l = D.lineMap.get(code);
    if (!l) return esc(code);
    let html = `<b>${esc(code)}</b> ${esc(l.name)}`;
    if (!isTrue(l.in_odb_riders)) return `${html}<div>${esc(t('s3.nodata'))}</div>${row(`${t('tip.trips')} ${S.year}`, fmtOr(l[`trips_${S.year}`], 'int'))}`;
    if (S.mapMode === 'chg') html += row(t('s3.color.chg'), fmtOr(l.riders_growth_2022_2025_pct, 'spct'));
    html += row(`${t('tip.rpt')} ${S.year}`, fmtOr(l[`riders_per_trip_${S.year}`], 'dec2'));
    html += row(`${t('tip.riders')} ${S.year}`, fmtOr(l[`riders_${S.year}`], 'int'));
    html += row(`${t('tip.trips')} ${S.year}`, fmtOr(l[`trips_${S.year}`], 'int'));
    return html;
  }
  function renderMapLegend() {
    const el = $('#legend-map');
    el.setAttribute('data-src', 'scale');
    const chg = S.mapMode === 'chg';
    const cols = chg ? CHG_COLS.slice(1) : RPT_COLS;
    const labels = chg ? CHG_STEPS.map((v) => pctText(v, 0, v > 0)) : [''].concat(RPT_STEPS.map((v) => nf(0).format(v)));
    el.innerHTML = `<span>${esc(chg ? t('s3.color.chg') : t('s3.legend'))}</span>
      ${chg ? `<span><span class="sw" style="background:${CHG_COLS[0]}"></span>${esc(t('s3.neg'))}</span>` : ''}
      <span${chg ? ' class="wide"' : ''}><span class="ramp" aria-hidden="true">${cols.map((c) => `<span style="background:${c}"></span>`).join('')}</span><br>
      <span class="ramp-l" aria-hidden="true">${labels.map((l) => `<span>${l}</span>`).join('')}</span></span>
      <span><span class="sw" style="background:${SEL}"></span>${esc(t('s3.legend.sel'))}</span>
      <span><span class="sw" style="background:${C.nodata}"></span>${esc(t('s3.nodata'))}</span>`;
  }
  function recolorMap() {
    if (!D.map) return;
    D.map.g.selectAll('.route').each(function (d) {
      const v = mapVal(d.properties.line);
      const p = d3.select(this).classed('nodata', !has(v));
      (reduceMotion ? p : p.transition().duration(500)).attr('stroke', has(v) ? mapColor(v) : C.nodata);
    });
    $('#year-out').textContent = S.year;
    renderMapLegend();
    const off = S.mapMode === 'chg';
    $('#year').disabled = off; $('#play-years').disabled = off;
  }
  function zoomTo(features) {
    const m = D.map;
    if (!m) return;
    if (!features || !features.length) {
      m.svg.transition().duration(reduceMotion ? 0 : 700).call(m.zoom.transform, d3.zoomIdentity);
      return;
    }
    const [[x0, y0], [x1, y1]] = m.path.bounds({ type: 'FeatureCollection', features });
    const k = Math.max(1, Math.min(8, 0.8 / Math.max((x1 - x0) / m.w, (y1 - y0) / m.h)));
    const tr = d3.zoomIdentity.translate(m.w / 2, m.h / 2).scale(k).translate(-(x0 + x1) / 2, -(y0 + y1) / 2);
    m.svg.transition().duration(reduceMotion ? 0 : 750).call(m.zoom.transform, tr);
  }

  // ---------- selection (linked views) ----------
  function select(line, muni, opts = {}) {
    S.line = line;
    S.muni = muni;
    if (muni && !line) {
      const ls = linesOfMuni(muni);
      if (ls.length) S.line = ls[0].line;
    }
    const h = S.line ? `#linea=${encodeURIComponent(S.line)}${S.muni ? `&municipio=${encodeURIComponent(S.muni)}` : ''}` : ' ';
    if (!opts.nohash) history.replaceState(null, '', `${location.pathname}${location.search}${h.trim()}`);
    updateSelection(opts.zoom !== false);
    if (opts.scroll) $('#linea').scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
  }
  function linesOfMuni(muni) {
    const codes = new Set(D.lineMunis.filter((r) => r.municipio === muni).map((r) => r.line));
    return Array.from(codes).map((c) => D.lineMap.get(c)).filter(Boolean)
      .sort((a, b) => (b.riders_2025 || -1) - (a.riders_2025 || -1) || d3.ascending(a.line, b.line));
  }
  function updateSelection(zoom) {
    const m = D.map;
    if (m) {
      const on = new Set();
      if (S.muni) linesOfMuni(S.muni).forEach((l) => on.add(l.line));
      if (S.line) on.add(S.line);
      m.svg.classed('map-dim', on.size > 0);
      m.g.selectAll('.route').classed('on', (d) => on.has(d.properties.line)).classed('sel', (d) => d.properties.line === S.line)
        .filter((d) => on.has(d.properties.line)).raise();
      m.g.selectAll('.route.sel').raise();
      const k = d3.zoomTransform(m.svg.node()).k;
      const stops = S.muni ? (D.stopsByMuni.get(S.muni) || []) : (S.line ? (D.stopsByLine.get(S.line) || []) : []);
      m.gStops.selectAll('circle').data(stops).join('circle').attr('class', 'stop')
        .attr('cx', (s) => m.proj(s.geometry.coordinates)[0]).attr('cy', (s) => m.proj(s.geometry.coordinates)[1]).attr('r', 3 / k).style('stroke-width', `${1 / k}px`);
      if (zoom) {
        const feats = S.muni ? stops : D.routes.features.filter((f) => f.properties.line === S.line);
        zoomTo(feats);
      }
    }
    renderCard();
    styleScatter();
    styleHeat();
    $$('#t-lines tbody tr').forEach((tr) => tr.classList.toggle('sel', tr.dataset.line === S.line));
    $$('.chip[data-pick]').forEach((c) => c.setAttribute('aria-pressed', String(c.dataset.pick === (S.muni ? `muni:${S.muni}` : `line:${S.line}`))));
  }

  function renderCard() {
    const el = $('#card');
    if (!S.line && !S.muni) { el.innerHTML = `<p class="msg">${esc(t('card.empty'))}</p>`; return; }
    let html = '';
    if (S.muni) {
      const ls = linesOfMuni(S.muni);
      html += `<p class="mini-t">${esc(t('s3.lines.in').replace('{name}', titleCase(S.muni)))}</p><div class="linelist">${ls.map((l) => `<button type="button" class="chip" data-pick="line:${esc(l.line)}" data-keepmuni="1" aria-pressed="${l.line === S.line}">${esc(l.line)}</button>`).join('')}</div>`;
    }
    const l = S.line && D.lineMap.get(S.line);
    if (l) {
      const y = S.year;
      const odb = isTrue(l.in_odb_riders);
      const ghost = odb && !has(l.trips_2025) && !(l.riders_2025 > 0);
      html += `<div data-src="lines.csv"><h3><span class="code">${esc(l.line)}</span> ${esc(l.name)}</h3>
        <p class="meta">${esc(t('card.concession'))}: ${esc(l.concession || '—')} · ${esc(t('card.group'))}: ${esc(l.group)}</p>`;
      if (!odb) html += `<p class="msg">${esc(t('card.uribe'))}</p>`;
      else if (ghost) html += `<p class="msg">${esc(t('card.ghost'))}</p>`;
      if (odb && !ghost) {
        html += `<div class="stats">
          <div class="stat"><span class="l">${esc(t('card.riders'))} ${y}</span><span class="v">${fmtOr(l[`riders_${y}`], 'int')}</span></div>
          <div class="stat"><span class="l">${esc(t('card.rpt'))} ${y}</span><span class="v">${fmtOr(l[`riders_per_trip_${y}`], 'dec2')}</span></div>
          <div class="stat"><span class="l">${esc(t('card.riders.growth'))}</span><span class="v"><span class="up">${fmtOr(l.riders_growth_2022_2025_pct, 'spct')}</span></span></div>
          <div class="stat"><span class="l">${esc(t('card.trips.growth'))}</span><span class="v">${fmtOr(l.trips_growth_2022_2025_pct, 'spct')}</span></div>
          <div class="stat"><span class="l">${esc(t('card.km'))}</span><span class="v">${fmtOr(l.km_growth_2024_2025_pct, 'spct')}</span></div>
        </div>
        ${has(l.rank_rpt_2025) && has(l.riders_growth_beats_pct) ? `<p class="rank">${esc(t('card.rank').replace('{rank}', F.int(l.rank_rpt_2025)).replace('{of}', F.int(l.rank_rpt_2025_of)).replace('{beats}', pctText(l.riders_growth_beats_pct, 0, false)))}</p>` : ''}
        <p class="mini-t">${esc(t('card.month'))}</p><div class="chart mini" id="mini-months"></div>`;
      }
      if (!ghost) html += `<p class="mini-t">${esc(t('card.tripsyear'))}</p><div class="chart mini" id="mini-trips"></div>`;
      const munis = D.lineMunis.filter((r) => r.line === l.line).map((r) => titleCase(r.municipio));
      if (munis.length) html += `<p class="mini-t">${esc(t('card.munis'))}</p><p class="munis">${esc(listFmt(munis))}</p>`;
      html += '</div>';
    }
    html += `<div class="card-actions"><button type="button" class="btn" id="copy-link">${esc(t('s3.copy'))}</button><button type="button" class="btn" id="clear-sel">${esc(t('s3.clear'))}</button></div>`;
    el.innerHTML = html;
    if (l) { drawMiniMonths(l); drawMiniTrips(l); }
  }
  function drawMiniMonths(l) {
    const el = $('#mini-months');
    if (!el) return;
    const rows = D.lineMonths.get(l.line) || [];
    if (!rows.length) return;
    const m = { t: 8, r: 8, b: 20, l: 38 };
    const f = frame(el, m);
    const x = d3.scaleTime([new Date(rows[0].year, rows[0].month - 1, 1), new Date(rows[rows.length - 1].year, rows[rows.length - 1].month, 1)], [0, f.iw]);
    const xm = (r) => x(new Date(r.year, r.month - 1, 15));
    const y = d3.scaleLinear([0, d3.max(rows, (r) => r.riders) || 1], [f.ih, 0]).nice();
    yGrid(f.g, y, f.iw, 2, compact);
    f.g.append('g').attr('class', 'axis').attr('transform', `translate(0,${f.ih})`).call(d3.axisBottom(x).ticks(d3.timeYear.every(narrow() ? 2 : 1)).tickSize(3).tickFormat(d3.timeFormat('%Y'))).call((a) => a.select('.domain').attr('stroke', '#4a4a46'));
    const pt = D.events.find((e) => e.kind === 'point');
    if (pt) f.g.append('line').attr('x1', x(new Date(pt.date))).attr('x2', x(new Date(pt.date))).attr('y1', 0).attr('y2', f.ih).attr('stroke', C.ink2).attr('stroke-width', 1).attr('opacity', 0.6);
    f.g.append('path').datum(rows).attr('fill', C.riders).attr('opacity', 0.15).attr('d', d3.area().x(xm).y0(f.ih).y1((r) => y(r.riders)));
    f.g.append('path').datum(rows).attr('fill', 'none').attr('stroke', C.riders).attr('stroke-width', 1.6).attr('d', d3.line().x(xm).y((r) => y(r.riders)));
    const bis = d3.bisector((r) => new Date(r.year, r.month - 1, 15)).center;
    const dot = f.g.append('circle').attr('r', 4).attr('fill', C.riders).attr('stroke', C.surface).attr('stroke-width', 2).attr('opacity', 0);
    f.g.append('rect').attr('width', f.iw).attr('height', f.ih).attr('fill', 'transparent')
      .on('pointermove', (e) => { const r = rows[bis(rows, x.invert(d3.pointer(e)[0]))]; dot.attr('cx', xm(r)).attr('cy', y(r.riders)).attr('opacity', 1); showTip(`<b>${esc(monthLabel(r.year, r.month))}</b>${row(t('tip.riders'), F.int(r.riders))}`, e.clientX, e.clientY); })
      .on('pointerleave', () => { dot.attr('opacity', 0); hideTip(); });
  }
  function drawMiniTrips(l) {
    const el = $('#mini-trips');
    if (!el) return;
    const years = D.tripYears.filter((y) => has(l[`trips_${y}`]));
    if (!years.length) { el.remove(); return; }
    const m = { t: 8, r: 8, b: 20, l: 38 };
    const f = frame(el, m);
    const x = d3.scaleBand(years, [0, f.iw]).padding(0.3);
    const y = d3.scaleLinear([0, d3.max(years, (yy) => l[`trips_${yy}`])], [f.ih, 0]).nice();
    yGrid(f.g, y, f.iw, 2, compact);
    f.g.append('g').attr('class', 'axis').attr('transform', `translate(0,${f.ih})`).call(d3.axisBottom(x).tickSize(0).tickPadding(6)).call((a) => a.select('.domain').attr('stroke', '#4a4a46'));
    f.g.selectAll(null).data(years).join('path').attr('fill', C.trips).attr('d', (yy) => barPath(x(yy), f.ih, x.bandwidth(), f.ih - y(l[`trips_${yy}`])))
      .attr('opacity', (yy) => (yy === S.year ? 1 : 0.75));
    f.g.selectAll(null).data(years).join('rect').attr('x', (yy) => x(yy)).attr('width', x.bandwidth()).attr('y', 0).attr('height', f.ih).attr('fill', 'transparent')
      .on('pointermove', (e, yy) => showTip(`<b>${yy}</b>${row(t('tip.trips'), F.int(l[`trips_${yy}`]))}`, e.clientX, e.clientY)).on('pointerleave', hideTip);
  }

  // ---------- search combobox ----------
  let opts = []; let active = -1;
  function buildOptions(q) {
    const n = norm(q.trim());
    if (!n) return [];
    const ms = D.munis.filter((mu) => norm(mu).includes(n)).slice(0, 8).map((mu) => ({ kind: 'muni', id: mu, label: titleCase(mu) }));
    const ls = D.lines.filter((l) => norm(l.line).includes(n) || norm(l.name).includes(n)).slice(0, 12).map((l) => ({ kind: 'line', id: l.line, label: `${l.line} · ${l.name}` }));
    return n.startsWith('a') && /\d/.test(n) ? ls.concat(ms) : ms.concat(ls);
  }
  function renderOptions() {
    const list = $('#q-list'); const input = $('#q');
    if (!opts.length) {
      list.innerHTML = input.value.trim() ? `<li role="option" aria-disabled="true">${esc(t('s3.none'))}</li>` : '';
    } else {
      list.innerHTML = opts.map((o, i) => `<li role="option" id="opt-${i}" aria-selected="${i === active}" data-i="${i}"><span class="k">${esc(t(`kind.${o.kind}`))}</span><span>${esc(o.label)}</span></li>`).join('');
    }
    const open = !!input.value.trim();
    list.hidden = !open;
    input.setAttribute('aria-expanded', String(open));
    if (active >= 0) input.setAttribute('aria-activedescendant', `opt-${active}`); else input.removeAttribute('aria-activedescendant');
    const a = $(`#opt-${active}`); if (a) a.scrollIntoView({ block: 'nearest' });
  }
  function choose(o) {
    const input = $('#q');
    input.value = o.label;
    opts = []; active = -1; renderOptions();
    $('#q-list').hidden = true; input.setAttribute('aria-expanded', 'false');
    if (o.kind === 'muni') select(null, o.id); else select(o.id, null);
  }
  function initSearch() {
    const input = $('#q'); const list = $('#q-list');
    input.addEventListener('input', () => { opts = buildOptions(input.value); active = opts.length ? 0 : -1; renderOptions(); });
    input.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowDown') { e.preventDefault(); if (opts.length) { active = (active + 1) % opts.length; renderOptions(); } }
      else if (e.key === 'ArrowUp') { e.preventDefault(); if (opts.length) { active = (active - 1 + opts.length) % opts.length; renderOptions(); } }
      else if (e.key === 'Enter') { if (opts[active]) { e.preventDefault(); choose(opts[active]); } }
      else if (e.key === 'Escape') { list.hidden = true; input.setAttribute('aria-expanded', 'false'); }
    });
    input.addEventListener('blur', () => setTimeout(() => { list.hidden = true; input.setAttribute('aria-expanded', 'false'); }, 150));
    list.addEventListener('pointerdown', (e) => { const li = e.target.closest('li[data-i]'); if (li) { e.preventDefault(); choose(opts[+li.dataset.i]); } });
  }

  // ---------- section 4: scatter and groups ----------
  function scatterData() {
    return D.lines.filter((l) => isTrue(l.in_odb_riders) && has(l.riders_growth_2022_2025_pct) && has(l.trips_growth_2022_2025_pct));
  }
  function drawScatter() {
    const el = $('#c-scatter');
    el.setAttribute('aria-label', `${t('s4.y')} / ${t('s4.x')}`);
    const data = scatterData().slice().sort((a, b) => b.riders_2025 - a.riders_2025);
    const m = { t: 14, r: 16, b: 44, l: 80 };
    const f = frame(el, m);
    const XL = 40; const YMIN = -10; const YMAX = 150;
    // Two thirds of the lines changed their trips by less than 1 %: a symmetric-log x axis
    // spreads the band around zero so those lines can be told apart.
    const x = d3.scaleSymlog([-XL, XL], [0, f.iw]).constant(1);
    const XT = narrow() ? [-20, -5, 0, 5, 20] : [-40, -20, -10, -5, -2, 0, 2, 5, 10, 20, 40];
    const y = d3.scaleLinear([YMIN, YMAX], [f.ih, 0]);
    const r = d3.scaleSqrt([0, d3.max(data, (d) => d.riders_2025)], [2.5, narrow() ? 11 : 15]);
    const pf = (d) => pctText(d, 0, true);
    yGrid(f.g, y, f.iw, 6, pf);
    f.g.append('g').attr('class', 'grid').attr('transform', `translate(0,${f.ih})`).call(d3.axisBottom(x).tickValues(XT).tickSize(-f.ih).tickFormat(''));
    f.g.append('g').attr('class', 'axis').attr('transform', `translate(0,${f.ih})`).call(d3.axisBottom(x).tickValues(XT).tickSize(0).tickPadding(8).tickFormat(pf)).call((a) => a.select('.domain').remove());
    f.g.append('line').attr('x1', x(0)).attr('x2', x(0)).attr('y1', 0).attr('y2', f.ih).attr('stroke', C.ink2).attr('opacity', 0.6);
    f.g.append('line').attr('x1', 0).attr('x2', f.iw).attr('y1', y(0)).attr('y2', y(0)).attr('stroke', C.ink2).attr('opacity', 0.6);
    const dlo = Math.max(-XL, YMIN); const dhi = Math.min(XL, YMAX);
    const diag = d3.range(0, 101).map((i) => dlo + (dhi - dlo) * i / 100);
    f.g.append('path').attr('d', d3.line().x((v) => x(v)).y((v) => y(v))(diag)).attr('fill', 'none').attr('stroke', C.muted).attr('stroke-width', 1.2).attr('stroke-dasharray', '4 3');
    f.g.append('text').attr('class', 'lbl halo').attr('x', x(dhi) - 4).attr('y', y(dhi) - 6).attr('text-anchor', 'end').text(t('s4.equal'));
    f.g.append('text').attr('class', 'lbl').attr('x', f.iw / 2).attr('y', f.ih + 36).attr('text-anchor', 'middle').text(t('s4.x'));
    f.g.append('text').attr('class', 'lbl').attr('transform', `translate(${-70},${f.ih / 2}) rotate(-90)`).attr('text-anchor', 'middle').text(t('s4.y'));
    const cx = (d) => x(Math.max(-XL, Math.min(XL, d.trips_growth_2022_2025_pct)));
    const cy = (d) => y(Math.max(YMIN, Math.min(YMAX, d.riders_growth_2022_2025_pct)));
    const out = (d) => d.riders_growth_2022_2025_pct > YMAX || d.riders_growth_2022_2025_pct < YMIN || Math.abs(d.trips_growth_2022_2025_pct) > XL;
    // Many lines have exactly the same trips both years (x = 0). A short collision pass nudges
    // overlapping bubbles sideways so each one can be seen and hovered; the y value is kept.
    const nodes = data.map((d) => ({ d, x: cx(d), y: cy(d), tx: cx(d), ty: cy(d) }));
    const free = nodes.filter((n) => !out(n.d));
    const sim = d3.forceSimulation(free).stop()
      .force('x', d3.forceX((n) => n.tx).strength(0.25))
      .force('y', d3.forceY((n) => n.ty).strength(1))
      .force('c', d3.forceCollide((n) => r(n.d.riders_2025) + 0.8).strength(0.9));
    for (let i = 0; i < 160; i += 1) sim.tick();
    free.forEach((n) => { n.y = n.ty; });
    const gd = f.g.append('g');
    gd.selectAll(null).data(nodes).join((en) => en.append((n) => document.createElementNS('http://www.w3.org/2000/svg', out(n.d) ? 'path' : 'circle')))
      .attr('class', 'dot').attr('data-line', (n) => n.d.line)
      .each(function (n) {
        const s = d3.select(this);
        if (out(n.d)) s.attr('d', d3.symbol(d3.symbolTriangle, 90)()).attr('transform', `translate(${n.x},${n.y + (n.d.riders_growth_2022_2025_pct < YMIN ? -6 : 6)})${n.d.riders_growth_2022_2025_pct < YMIN ? ' rotate(180)' : ''}`);
        else s.attr('cx', n.x).attr('cy', n.y).attr('r', reduceMotion ? r(n.d.riders_2025) : 0);
      });
    if (!reduceMotion) gd.selectAll('circle').transition().duration(700).delay((n, i) => i * 6).attr('r', (n) => r(n.d.riders_2025));
    const pts = nodes.map((n) => [n.x, n.y]);
    // direct labels: the two biggest riders gains, the biggest fall and the two largest trip changes
    const pick = new Set();
    const add = (arr, n) => { let k = 0; for (const d of arr) { if (k >= n) break; if (!pick.has(d.line)) { pick.add(d.line); k += 1; } } };
    add(data.slice().sort((a, b) => b.riders_growth_2022_2025_pct - a.riders_growth_2022_2025_pct), 2);
    add(data.slice().sort((a, b) => a.riders_growth_2022_2025_pct - b.riders_growth_2022_2025_pct), 1);
    add(data.slice().sort((a, b) => Math.abs(b.trips_growth_2022_2025_pct) - Math.abs(a.trips_growth_2022_2025_pct)), 2);
    const gl = f.g.append('g').attr('pointer-events', 'none');
    data.forEach((d, i) => {
      if (!pick.has(d.line)) return;
      const right = pts[i][0] < f.iw * 0.7;
      const low = d.riders_growth_2022_2025_pct < YMIN;
      gl.append('text').attr('class', 'dlabel halo').attr('x', pts[i][0] + (right ? 10 : -10)).attr('y', pts[i][1] + (low ? -10 : 4))
        .attr('text-anchor', right ? 'start' : 'end').text(d.line);
    });
    const del = d3.Delaunay.from(pts);
    const ring = f.g.append('circle').attr('fill', 'none').attr('stroke', C.ink).attr('stroke-width', 1.5).attr('opacity', 0).attr('pointer-events', 'none');
    let hov = null;
    f.g.append('rect').attr('width', f.iw).attr('height', f.ih).attr('fill', 'transparent').style('cursor', 'pointer')
      .on('pointermove', (e) => {
        const [mx, my] = d3.pointer(e);
        const i = del.find(mx, my);
        const d = data[i];
        if (Math.hypot(pts[i][0] - mx, pts[i][1] - my) > 30) { hov = null; ring.attr('opacity', 0); hideTip(); return; }
        hov = d;
        ring.attr('cx', pts[i][0]).attr('cy', pts[i][1]).attr('r', (out(d) ? 7 : r(d.riders_2025)) + 3).attr('opacity', 1);
        showTip(`<b>${esc(d.line)}</b> ${esc(d.name)}${row(`${t('tip.riders')} 2022`, F.int(d.riders_2022))}${row(`${t('tip.riders')} 2025`, F.int(d.riders_2025))}${row(t('s1.riders'), F.spct(d.riders_growth_2022_2025_pct))}${row(t('s1.trips'), F.spct(d.trips_growth_2022_2025_pct))}`, e.clientX, e.clientY);
      })
      .on('pointerleave', () => { hov = null; ring.attr('opacity', 0); hideTip(); })
      .on('click', () => { if (hov) select(hov.line, null, { scroll: true }); });
    D.scatter = { gd };
    styleScatter();
  }
  function styleScatter() {
    if (!D.scatter) return;
    D.scatter.gd.selectAll('.dot').each(function (n) {
      const d = n.d;
      const inG = S.group && d.group === S.group;
      const s = d3.select(this);
      s.attr('fill', S.group ? (inG ? C.riders : '#6b6a64') : C.trips)
        .attr('fill-opacity', S.group ? (inG ? 0.95 : 0.35) : 0.75)
        .attr('stroke', d.line === S.line ? SEL : C.surface).attr('stroke-width', d.line === S.line ? 2.5 : 1);
      if (d.line === S.line || inG) s.raise();
    });
  }
  function initGroupSelect() {
    const sel = $('#grp');
    const groups = Array.from(new Set(scatterData().map((l) => l.group))).sort();
    sel.innerHTML = `<option value="">${esc(t('s4.all'))}</option>${groups.map((g) => `<option value="${esc(g)}"${g === S.group ? ' selected' : ''}>${esc(g)}</option>`).join('')}`;
  }
  function drawGroups() {
    const el = $('#c-groups');
    el.setAttribute('aria-label', t('s4.groups'));
    const by = d3.group(D.groups, (r) => r.group);
    const data = Array.from(by, ([g, rs]) => ({ g, a: rs.find((r) => r.year === 2022), b: rs.find((r) => r.year === 2025) }))
      .filter((d) => d.a && d.b).sort((p, q) => q.b.riders_per_trip - p.b.riders_per_trip);
    el.style.height = `${Math.max(260, data.length * 30 + 60)}px`;
    const m = { t: 28, r: 20, b: 28, l: 48 };
    const f = frame(el, m);
    const y = d3.scaleBand(data.map((d) => d.g), [0, f.ih]).padding(0.4);
    const x = d3.scaleLinear([0, d3.max(data, (d) => Math.max(d.a.riders_per_trip, d.b.riders_per_trip))], [0, f.iw]).nice();
    f.g.append('g').attr('class', 'grid').attr('transform', `translate(0,${f.ih})`).call(d3.axisBottom(x).ticks(5).tickSize(-f.ih).tickFormat(''));
    f.g.append('g').attr('class', 'axis').attr('transform', `translate(0,${f.ih})`).call(d3.axisBottom(x).ticks(5).tickSize(0).tickPadding(8)).call((a) => a.select('.domain').remove());
    f.g.append('g').attr('class', 'axis').call(d3.axisLeft(y).tickSize(0).tickPadding(8)).call((a) => a.select('.domain').remove());
    const lg = f.g.append('g').attr('transform', 'translate(0,-16)');
    lg.append('circle').attr('cx', 5).attr('cy', 0).attr('r', 5).attr('fill', 'none').attr('stroke', C.ink2).attr('stroke-width', 2);
    lg.append('text').attr('class', 'lbl').attr('x', 14).attr('y', 4).text('2022');
    lg.append('circle').attr('cx', 64).attr('cy', 0).attr('r', 5).attr('fill', C.riders);
    lg.append('text').attr('class', 'lbl').attr('x', 73).attr('y', 4).text('2025');
    const rowG = f.g.selectAll(null).data(data).join('g').attr('transform', (d) => `translate(0,${y(d.g) + y.bandwidth() / 2})`).style('cursor', 'pointer');
    rowG.append('line').attr('x1', (d) => x(d.a.riders_per_trip)).attr('x2', (d) => x(d.b.riders_per_trip)).attr('stroke', '#5a5953').attr('stroke-width', 2);
    rowG.append('circle').attr('cx', (d) => x(d.a.riders_per_trip)).attr('r', 5).attr('fill', C.surface).attr('stroke', C.ink2).attr('stroke-width', 2);
    rowG.append('circle').attr('cx', (d) => x(d.b.riders_per_trip)).attr('r', 6).attr('fill', C.riders).attr('stroke', (d) => (d.g === S.group ? C.ink : C.surface)).attr('stroke-width', 2);
    rowG.append('rect').attr('x', -m.l).attr('width', f.iw + m.l).attr('y', -y.step() / 2).attr('height', y.step()).attr('fill', 'transparent')
      .on('pointermove', (e, d) => showTip(`<b>${esc(d.g)}</b>${row(t('tip.lines'), F.int(d.b.lines))}${row(`${t('tip.rpt')} 2022`, F.dec2(d.a.riders_per_trip))}${row(`${t('tip.rpt')} 2025`, F.dec2(d.b.riders_per_trip))}${row(`${t('tip.riders')} 2022`, F.int(d.a.riders))}${row(`${t('tip.riders')} 2025`, F.int(d.b.riders))}${row(`${t('tip.trips')} 2022`, F.int(d.a.trips))}${row(`${t('tip.trips')} 2025`, F.int(d.b.trips))}`, e.clientX, e.clientY))
      .on('pointerleave', hideTip)
      .on('click', (e, d) => { S.group = S.group === d.g ? '' : d.g; $('#grp').value = S.group; styleScatter(); drawGroups(); });
  }

  // ---------- heatmap: every line, every year ----------
  function drawHeat() {
    const el = $('#c-heat');
    el.setAttribute('aria-label', t('hm.chart'));
    const years = D.rptYears;
    const last = years[years.length - 1];
    const lines = D.lines.filter((l) => isTrue(l.in_odb_riders) && has(l[`riders_per_trip_${last}`]))
      .sort((a, b) => d3.ascending(a.group, b.group) || b[`riders_per_trip_${last}`] - a[`riders_per_trip_${last}`]);
    const groups = Array.from(d3.group(lines, (l) => l.group), ([g, ls]) => ({ g, n: ls.length }));
    const gap = narrow() ? 2 : 5;
    const m = { t: 22, r: 4, b: 6, l: 40 };
    const f = frame(el, m);
    const cw = (f.iw - gap * (groups.length - 1)) / lines.length;
    const ch = f.ih / years.length;
    const xs = new Map(); let xo = 0; let prev = null;
    lines.forEach((l) => { if (prev && l.group !== prev) xo += gap; xs.set(l.line, xo); xo += cw; prev = l.group; });
    years.forEach((y, j) => f.g.append('text').attr('class', 'lbl').attr('x', -6).attr('y', j * ch + ch / 2 + 4).attr('text-anchor', 'end').text(y));
    let gx = 0;
    groups.forEach((g) => {
      const w = g.n * cw;
      if (w > 22) f.g.append('text').attr('class', 'lbl').attr('x', gx + w / 2).attr('y', -8).attr('text-anchor', 'middle').text(g.g);
      gx += w + gap;
    });
    const cells = lines.flatMap((l) => years.map((y, j) => ({ l, y, j, v: l[`riders_per_trip_${y}`] })));
    f.g.append('g').selectAll('rect').data(cells).join('rect')
      .attr('x', (c) => xs.get(c.l.line)).attr('y', (c) => c.j * ch).attr('width', Math.max(1, cw - (cw > 4 ? 1 : 0))).attr('height', ch - 1)
      .attr('fill', (c) => (has(c.v) ? rptColor(c.v) : C.nodata));
    const ring = f.g.append('rect').attr('class', 'heat-sel').attr('fill', 'none').attr('stroke', SEL).attr('stroke-width', 2).attr('y', -2).attr('height', f.ih + 3).attr('opacity', 0).attr('pointer-events', 'none');
    const hover = f.g.append('rect').attr('fill', 'none').attr('stroke', C.ink).attr('stroke-width', 1).attr('opacity', 0).attr('pointer-events', 'none');
    const find = (mx) => lines.find((l) => mx >= xs.get(l.line) - gap / 2 && mx < xs.get(l.line) + cw + gap / 2);
    f.g.append('rect').attr('width', f.iw).attr('height', f.ih).attr('fill', 'transparent').style('cursor', 'pointer')
      .on('pointermove', (e) => {
        const [mx, my] = d3.pointer(e);
        const l = find(mx); if (!l) { hideTip(); hover.attr('opacity', 0); return; }
        const j = Math.max(0, Math.min(years.length - 1, Math.floor(my / ch)));
        hover.attr('x', xs.get(l.line) - 0.5).attr('width', cw).attr('y', j * ch - 0.5).attr('height', ch).attr('opacity', 1);
        showTip(`<b>${esc(l.line)}</b> ${esc(l.name)}${years.map((y) => row(`${t('tip.rpt')} ${y}`, fmtOr(l[`riders_per_trip_${y}`], 'dec2'))).join('')}`, e.clientX, e.clientY);
      })
      .on('pointerleave', () => { hover.attr('opacity', 0); hideTip(); })
      .on('click', (e) => { const l = find(d3.pointer(e)[0]); if (l) select(l.line, null, { scroll: true }); });
    D.heat = { ring, xs, cw };
    styleHeat();
  }
  function styleHeat() {
    if (!D.heat) return;
    const x = S.line ? D.heat.xs.get(S.line) : undefined;
    D.heat.ring.attr('opacity', x === undefined ? 0 : 1).attr('x', (x || 0) - 1.5).attr('width', D.heat.cw + 2);
  }

  // ---------- table ----------
  const COLS = [
    { k: 'line', l: 'col.line', f: null },
    { k: 'name', l: 'col.name', f: null },
    { k: 'riders_2022', l: 'col.r22', f: 'int' },
    { k: 'riders_2025', l: 'col.r25', f: 'int' },
    { k: 'riders_growth_2022_2025_pct', l: 'col.dr', f: 'spct' },
    { k: 'trips_growth_2022_2025_pct', l: 'col.dt', f: 'spct' },
    { k: 'riders_per_trip_2025', l: 'col.rpt', f: 'dec2' },
    { k: 'km_growth_2024_2025_pct', l: 'col.dk', f: 'spct' },
  ];
  function renderTable() {
    const tbl = $('#t-lines');
    $('thead', tbl).innerHTML = `<tr>${COLS.map((c) => `<th scope="col" aria-sort="${S.sort.key === c.k ? (S.sort.dir > 0 ? 'ascending' : 'descending') : 'none'}"><button type="button" data-sort="${c.k}">${esc(t(c.l))}</button></th>`).join('')}</tr>`;
    const n = norm(S.filter.trim());
    let rows = D.lines.filter((l) => has(l.trips_2025) || l.riders_2025 > 0);
    if (n) rows = rows.filter((l) => norm(`${l.line} ${l.name} ${l.municipios || ''}`).includes(n));
    const k = S.sort.key;
    rows.sort((a, b) => {
      const va = a[k]; const vb = b[k];
      if (!has(va) && !has(vb)) return 0;
      if (!has(va)) return 1;
      if (!has(vb)) return -1;
      return (typeof va === 'string' ? va.localeCompare(vb) : va - vb) * S.sort.dir;
    });
    $('tbody', tbl).innerHTML = rows.map((l) => `<tr data-line="${esc(l.line)}"${l.line === S.line ? ' class="sel"' : ''}>${COLS.map((c, i) => {
      if (i === 0) return `<th scope="row"><button type="button" class="lb" data-pick="line:${esc(l.line)}">${esc(l.line)}</button></th>`;
      if (!c.f) return `<td>${esc(l[c.k] || '')}</td>`;
      const v = isTrue(l.in_odb_riders) || c.k.startsWith('trips') ? l[c.k] : null;
      return `<td${has(v) ? '' : ' class="na"'}>${fmtOr(v, c.f)}</td>`;
    }).join('')}</tr>`).join('');
  }

  function renderDownloads() {
    const el = $('#downloads');
    el.setAttribute('data-src', 'files');
    el.innerHTML = DOWNLOADS.map((f) => `<li><a href="data/${f}" download><code>${f}</code></a>: ${esc(t(`dl.${f}`))}</li>`).join('');
  }
  function renderEventSources() {
    const el = $('#src-events');
    if (!D.events) return;
    const urls = Array.from(new Set(D.events.flatMap((e) => e.sources || [])));
    el.innerHTML = `${esc(t('ev.src'))} ${urls.map((u) => `<a href="${esc(u)}">${esc(u)}</a>`).join(' · ')}`;
  }

  // ---------- year playback ----------
  function setYear(y) {
    S.year = y;
    $('#year').value = String(y);
    recolorMap();
    renderCard();
  }
  function toggleYearPlay() {
    if (S.yearTimer) { clearInterval(S.yearTimer); S.yearTimer = null; setPlayLabel($('#play-years'), false, 's3.play'); return; }
    let y = S.year >= D.rptYears[D.rptYears.length - 1] ? D.rptYears[0] : S.year + 1;
    setYear(y);
    S.yearTimer = setInterval(() => {
      if (y >= D.rptYears[D.rptYears.length - 1]) { clearInterval(S.yearTimer); S.yearTimer = null; setPlayLabel($('#play-years'), false, 's3.play'); return; }
      y += 1; setYear(y);
    }, reduceMotion ? 400 : 1200);
    setPlayLabel($('#play-years'), true, 's3.play');
  }

  // ---------- events ----------
  function bind() {
    document.addEventListener('click', (e) => {
      const n = e.target.closest('.num[data-n]');
      if (n) { e.preventDefault(); openPop(n.dataset.n, n); return; }
      const p = e.target.closest('[data-pick]');
      if (p) {
        const [kind, id] = p.dataset.pick.split(/:(.+)/);
        if (kind === 'muni') select(null, id, { scroll: !p.closest('#linea') });
        else select(id, p.dataset.keepmuni ? S.muni : null, { scroll: !p.closest('#linea') || !!p.closest('.callout') });
        return;
      }
      if (!pop.hidden && !e.target.closest('#pop')) closePop();
      const lb = e.target.closest('.lang button');
      if (lb && lb.dataset.lang !== S.lang) { S.lang = lb.dataset.lang; try { localStorage.setItem('bb-lang', S.lang); } catch (er) { /* private mode */ } const u = new URL(location.href); u.searchParams.set('lang', S.lang); history.replaceState(null, '', u); applyText(); redraw(); return; }
      const mb = e.target.closest('[data-mode]');
      if (mb) { S.mode = mb.dataset.mode; $$('[data-mode]').forEach((b) => b.setAttribute('aria-checked', String(b === mb))); stopMonthPlay(); drawMonths(true); return; }
      const fb = e.target.closest('#legend-tix button[data-fam]');
      if (fb) { const k = fb.dataset.fam; if (S.hidden.has(k)) S.hidden.delete(k); else if (S.hidden.size < FAMS.length - 1) S.hidden.add(k); drawMonths(false); return; }
      const sb = e.target.closest('th button[data-sort]');
      if (sb) { const k = sb.dataset.sort; S.sort = { key: k, dir: S.sort.key === k ? -S.sort.dir : (k === 'line' || k === 'name' ? 1 : -1) }; renderTable(); return; }
      const tr = e.target.closest('#t-lines tbody tr');
      if (tr) { select(tr.dataset.line, null, { scroll: true }); return; }
      if (e.target.closest('#copy-link')) {
        const url = location.href;
        const done = () => { const b = $('#copy-link'); if (b) b.textContent = t('s3.copied'); };
        if (navigator.clipboard) navigator.clipboard.writeText(url).then(done, done); else done();
        return;
      }
      if (e.target.closest('#clear-sel')) { $('#q').value = ''; select(null, null); zoomTo(null); }
    });
    // keyboard on the segmented control (radio group)
    $('#meses .seg').addEventListener('keydown', (e) => {
      if (!['ArrowLeft', 'ArrowRight'].includes(e.key)) return;
      const bs = $$('[data-mode]'); const i = bs.findIndex((b) => b.getAttribute('aria-checked') === 'true');
      const j = (i + (e.key === 'ArrowRight' ? 1 : -1) + bs.length) % bs.length;
      bs[j].focus(); bs[j].click();
    });
    $$('[data-mapmode]').forEach((b) => b.addEventListener('click', () => {
      if (S.mapMode === b.dataset.mapmode) return;
      if (S.yearTimer) toggleYearPlay();
      S.mapMode = b.dataset.mapmode;
      $$('[data-mapmode]').forEach((o) => o.setAttribute('aria-checked', String(o === b)));
      recolorMap();
    }));
    $('#mapmode').addEventListener('keydown', (e) => {
      if (!['ArrowLeft', 'ArrowRight'].includes(e.key)) return;
      const bs = $$('[data-mapmode]'); const i = bs.findIndex((b) => b.getAttribute('aria-checked') === 'true');
      const j = (i + 1) % bs.length; bs[j].focus(); bs[j].click();
    });
    $('#pop-x').addEventListener('click', closePop);
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') { closePop(); hideTip(); } });
    $('#play-months').addEventListener('click', toggleMonthPlay);
    $('#play-years').addEventListener('click', toggleYearPlay);
    $('#year').addEventListener('input', (e) => setYear(+e.target.value));
    $('#zin').addEventListener('click', () => D.map.svg.transition().duration(300).call(D.map.zoom.scaleBy, 1.6));
    $('#zout').addEventListener('click', () => D.map.svg.transition().duration(300).call(D.map.zoom.scaleBy, 1 / 1.6));
    $('#zreset').addEventListener('click', () => zoomTo(null));
    $('#grp').addEventListener('change', (e) => { S.group = e.target.value; styleScatter(); drawGroups(); });
    $('#tfilter').addEventListener('input', (e) => { S.filter = e.target.value; renderTable(); });
    window.addEventListener('scroll', hideTip, { passive: true });
    let lastW = innerWidth; let tm = null;
    window.addEventListener('resize', () => { if (innerWidth === lastW) return; lastW = innerWidth; clearTimeout(tm); tm = setTimeout(redraw, 200); });
    window.addEventListener('hashchange', readHash);
  }
  function readHash() {
    const p = new URLSearchParams(location.hash.slice(1));
    const l = p.get('linea'); const mu = p.get('municipio');
    if (l && D.lineMap.has(l)) select(l, mu && D.munis.includes(mu) ? mu : null);
    else if (mu && D.munis.includes(mu)) select(null, mu);
  }

  function redraw() {
    drawIndex(); drawRpt(); drawMonths(false); drawMap(); initGroupSelect(); drawScatter(); drawGroups(); drawHeat(); renderTable();
  }

  async function load() {
    const csv = (f) => d3.csv(`data/${f}`, d3.autoType);
    const [numbers, events, system, months, lineMonth, lines, groups, lineMunis, routes, stops] = await Promise.all([
      d3.json('data/numbers.json'), d3.json('data/events.json'), csv('system_year.csv'), csv('riders_month.csv'),
      csv('riders_line_month.csv'), csv('lines.csv'), csv('groups_year.csv'), csv('line_municipios.csv'),
      d3.json('data/routes.geojson'), d3.json('data/stops.geojson')]);
    D.numMap = new Map(numbers.map((e) => [e.id, e]));
    D.events = events;
    D.system = system;
    D.months = months.map((r) => ({ ...r, year: +r.year, month: +r.month }));
    D.lineMonths = d3.group(lineMonth.map((r) => ({ ...r, line: String(r.line) })), (r) => r.line);
    D.lines = lines.map((l) => ({ ...l, line: String(l.line), name: String(l.name || '') }));
    D.lineMap = new Map(D.lines.map((l) => [l.line, l]));
    D.groups = groups;
    D.lineMunis = lineMunis.map((r) => ({ ...r, line: String(r.line), municipio: String(r.municipio) }));
    D.munis = Array.from(new Set(D.lineMunis.map((r) => r.municipio))).sort((a, b) => a.localeCompare(b, 'es'));
    D.routes = routes;
    D.stopsByMuni = d3.group(stops.features, (s) => s.properties.municipio);
    D.stopsByLine = new Map();
    stops.features.forEach((s) => (s.properties.lines || []).forEach((l) => { if (!D.stopsByLine.has(l)) D.stopsByLine.set(l, []); D.stopsByLine.get(l).push(s); }));
    D.rptYears = Object.keys(D.lines[0]).filter((k) => /^riders_per_trip_\d{4}$/.test(k)).map((k) => +k.slice(-4)).sort();
    D.tripYears = Object.keys(D.lines[0]).filter((k) => /^trips_\d{4}$/.test(k)).map((k) => +k.slice(-4)).sort();
    S.year = D.rptYears[D.rptYears.length - 1];
    const yr = $('#year');
    yr.min = String(D.rptYears[0]); yr.max = String(S.year); yr.value = String(S.year);
    $('#year-out').textContent = S.year;
  }

  async function main() {
    const qp = new URLSearchParams(location.search).get('lang');
    let saved = null; try { saved = localStorage.getItem('bb-lang'); } catch (e) { /* private mode */ }
    S.lang = qp === 'eu' || qp === 'es' ? qp : (saved === 'eu' ? 'eu' : 'es');
    try { await load(); } catch (e) {
      $('#main').insertAdjacentHTML('afterbegin', `<p class="wrap msg">No se pudieron cargar los datos (${esc(e.message)}). Abre la página desde un servidor web.</p>`);
      throw e;
    }
    applyText();
    initSearch();
    bind();
    redraw();
    if (location.hash.length > 1) readHash(); else select('A3136', null, { zoom: false, nohash: true });
    document.documentElement.dataset.ready = '1';
  }
  main();
})();
