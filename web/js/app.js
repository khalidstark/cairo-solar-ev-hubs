(() => {
'use strict';
const BUDGETS = [0.5, 1, 2, 3, 5, 8, 12, 20, 30];
const STYLES = {
  dark: 'https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json',
  light: 'https://basemaps.cartocdn.com/gl/positron-gl-style/style.json'
};
const FRC = ['Motorway', 'Major road', 'Other major road', 'Secondary road', 'Local connecting road', 'Local, high importance', 'Local street', 'Other road'];
const TYPES = {mall: 'Shopping mall', hospital: 'Hospital', university: 'University', compound: 'Residential compound', fuel: 'Fuel station', parking: 'Public parking'};
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const isMobile = () => matchMedia('(max-width: 820px)').matches;
const noEmoji = s => (s || '').replace(/[\u{1F000}-\u{1FFFF}☀-➿️]/gu, '').replace(/\s+/g, ' ').trim();

const S = {
  obj: 'coverage', bi: 5, tab: 'plan', sel: null, heat: 'demand', rings: false, grid: false, before: false,
  theme: 'dark', data: null, sites: {}, play: null
};

/* ---------- formatting ---------- */
const NA = 'n/a';
const has = v => v !== null && v !== undefined && v !== '' && isFinite(Number(v));
const nf = (n, d = 0) => has(n) ? Number(n).toLocaleString('en-US', {minimumFractionDigits: d, maximumFractionDigits: d}) : NA;
const MINUS = '−';
const fmtM = (usd, d = 2, sign = false) => { const v = usd / 1e6; return (v < 0 ? MINUS : (sign && v > 0 ? '+' : '')) + '$' + nf(Math.abs(v), d) + 'M'; };
const fmtK = usd => !has(usd) ? NA : (usd < 0 ? MINUS : '') + '$' + nf(Math.abs(usd) / 1000, 0) + 'k';
const pct = (v, d = 1) => has(v) ? nf(v * 100, d) + '%' : NA;
const bLabel = b => '$' + b + ' M';

function animateNum(el, to, fmt, dur = 700) {
  const from = el._v ?? to; el._v = to;
  cancelAnimationFrame(el._raf);
  if (reduce || from === to) { el.textContent = fmt(to); return; }
  const t0 = performance.now();
  const step = t => {
    const k = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - k, 3);
    el.textContent = fmt(from + (to - from) * e);
    if (k < 1) el._raf = requestAnimationFrame(step);
  };
  el._raf = requestAnimationFrame(step);
}

/* ---------- state helpers ---------- */
const key = () => `${S.obj}_${BUDGETS[S.bi]}`;
const cur = () => S.data.solutions[key()];
const hubs = () => cur().sites.map(s => ({...s, ...S.sites[s.cid]}));
const accent = () => S.theme === 'dark'
  ? (S.obj === 'coverage' ? [34, 230, 200] : [255, 182, 55])
  : (S.obj === 'coverage' ? [0, 132, 111] : [184, 110, 0]);
const tierPx = {S: 5, M: 7.5, L: 11};

/* ---------- map ---------- */
let map, overlay, glowOv, tNow = 0;
function initMap() {
  const mob = isMobile();
  map = new maplibregl.Map({
    container: 'map', style: STYLES[S.theme], center: [31.3, 30.0], zoom: mob ? 8.6 : 9.4,
    attributionControl: {compact: true}, maxZoom: 16, minZoom: 7, pitchWithRotate: false, dragRotate: false
  });
  map.touchZoomRotate.disableRotation();
  glowOv = new deck.MapboxOverlay({interleaved: false, layers: []});
  map.addControl(glowOv);
  overlay = new deck.MapboxOverlay({interleaved: false, layers: []});
  map.addControl(overlay);
  map.addControl(new maplibregl.NavigationControl({showCompass: false}), 'bottom-right');
  return new Promise(res => map.once('load', res));
}
const padding = () => isMobile()
  ? {top: 110, left: 20, right: 20, bottom: ({peek: 280, half: Math.round(innerHeight * .58) + 20, full: Math.round(innerHeight * .58) + 20}[$('#dock').dataset.state])}
  : {top: 90, bottom: 60, right: 40, left: 470};

function fitHubs() {
  const h = hubs(); if (!h.length) return;
  const b = new maplibregl.LngLatBounds();
  h.forEach(s => b.extend([s.lon, s.lat]));
  map.fitBounds(b, {padding: padding(), maxZoom: 10.8, duration: reduce ? 0 : 1300, essential: true});
}
function flyTo(s) {
  map.flyTo({center: [s.lon, s.lat], zoom: Math.max(map.getZoom(), 12.2), padding: padding(), duration: reduce ? 0 : 1600, essential: true, curve: 1.5});
}

const _hc = {};
function heatColors() {
  const k = S.heat + S.theme; return _hc[k] || (_hc[k] = heatColors0());
}
function heatColors0() {
  const dk = S.theme === 'dark';
  if (S.heat === 'unserved') return dk
    ? [[255,90,140,0],[255,90,140,70],[240,70,150,130],[215,60,185,180],[185,80,230,220],[255,210,245,245]]
    : [[214,50,100,0],[214,50,100,80],[200,40,120,140],[175,40,150,190],[130,50,190,225],[70,20,130,245]];
  return dk
    ? [[255,176,46,0],[255,176,46,70],[255,150,30,130],[255,115,30,180],[255,85,50,220],[255,235,170,245]]
    : [[230,140,10,0],[230,140,10,90],[225,110,10,150],[215,80,20,195],[190,50,30,225],[120,20,20,245]];
}

function layers() {
  const D = S.data, dk = S.theme === 'dark', ac = accent();
  const L = [];
  if (S.heat !== 'off') {
    L.push(new deck.HeatmapLayer({
      id: 'heat-' + S.heat + S.theme, data: D.cells, getPosition: d => [d.lon, d.lat],
      getWeight: d => S.heat === 'demand' ? d.d2030 : d.resid, radiusPixels: isMobile() ? 44 : 62,
      intensity: 1.3, threshold: 0.03, colorRange: heatColors(), aggregation: 'SUM', opacity: dk ? .85 : .6
    }));
  }
  if (S.grid) {
    L.push(new deck.GeoJsonLayer({
      id: 'lines', data: D.lines, stroked: true, filled: false, lineWidthUnits: 'pixels', getLineWidth: 1.2,
      getLineColor: dk ? [120, 160, 255, 120] : [60, 90, 190, 150]
    }));
    L.push(new deck.ScatterplotLayer({
      id: 'subs', data: D.subs, getPosition: d => [d.lon, d.lat], radiusUnits: 'pixels',
      getRadius: d => d.kind === 'plant' ? 4.5 : 3, getFillColor: d => d.kind === 'plant' ? [255, 110, 150, 230] : (dk ? [140, 180, 255, 210] : [50, 80, 200, 220])
    }));
  }
  L.push(new deck.ScatterplotLayer({
    id: 'existing', data: D.existing, getPosition: d => [d.lon, d.lat], radiusUnits: 'pixels', getRadius: 2.6,
    getFillColor: dk ? [170, 185, 210, 135] : [60, 80, 115, 160], pickable: true,
    onHover: i => tip(i, 'ex')
  }));
  if (!S.before) {
    const h = hubs();
    const sel = S.sel;
    if (S.rings) L.push(new deck.ScatterplotLayer({
      id: 'rings', data: h, getPosition: d => [d.lon, d.lat], radiusUnits: 'meters', getRadius: 3000,
      filled: true, stroked: true, getFillColor: [...ac, 9], getLineColor: [...ac, 120], lineWidthUnits: 'pixels', getLineWidth: 1.3,
      transitions: {getRadius: {duration: 700, enter: () => [0]}}
    }));
    L.push(new deck.ScatterplotLayer({
      id: 'hubs', data: h, getPosition: d => [d.lon, d.lat], radiusUnits: 'pixels', getRadius: d => tierPx[d.tier],
      getFillColor: [...ac, 255], stroked: true, getLineColor: d => d.cid === sel ? [255, 255, 255, 255] : (dk ? [8, 14, 28, 255] : [255, 255, 255, 255]),
      lineWidthUnits: 'pixels', getLineWidth: d => d.cid === sel ? 3 : 1.6, pickable: true, autoHighlight: true, highlightColor: [255, 255, 255, 90],
      transitions: {getRadius: {duration: 650, easing: t => 1 - Math.pow(1 - t, 3), enter: () => [0]}},
      updateTriggers: {getLineColor: [sel, S.theme], getLineWidth: [sel]},
      onHover: i => tip(i, 'hub'), onClick: i => { if (i.object) selectSite(i.object.cid, true); }
    }));
  }
  return L;
}
function glowLayer() {
  if (S.before) return [];
  const dk = S.theme === 'dark';
  return [new deck.ScatterplotLayer({
    id: 'glow', data: hubs(), getPosition: d => [d.lon, d.lat], radiusUnits: 'pixels', radiusScale: 1 + .22 * Math.sin(tNow / 520),
    getRadius: d => tierPx[d.tier] * 2.6, getFillColor: [...accent(), dk ? 60 : 75],
    transitions: {getRadius: {duration: 650, enter: () => [0]}}, updateTriggers: {getFillColor: [S.obj, S.theme]}
  })];
}
function render() { if (!overlay) return; overlay.setProps({layers: layers()}); glowOv.setProps({layers: glowLayer()}); }

let pulseT = 0;
function loop(t) {
  if (!reduce && t - pulseT > 50 && !S.before) { pulseT = t; tNow = t; glowOv.setProps({layers: glowLayer()}); }
  requestAnimationFrame(loop);
}

const tipEl = $('#tip');
function tip(info, kind) {
  const canvas = map.getCanvas();
  if (!info.object) { tipEl.hidden = true; canvas.style.cursor = ''; return; }
  const o = info.object;
  canvas.style.cursor = kind === 'hub' ? 'pointer' : '';
  if (kind === 'hub') {
    const s = S.sites[o.cid];
    tipEl.innerHTML = `<b dir="auto">${esc(noEmoji(s.name))}</b><span>${TYPES[s.type] || s.type}, tier ${o.tier}<br>${nf(o.served)} kWh/day served</span>`;
  } else tipEl.innerHTML = `<b dir="auto">${esc(noEmoji(o.name) || 'Existing charger')}</b><span>Existing, ${nf(o.kw)} kW (${o.src === 'tomtom' ? 'TomTom' : 'OSM'})</span>`;
  tipEl.hidden = false;
  tipEl.style.left = Math.min(info.x, innerWidth - 270) + 'px';
  tipEl.style.top = Math.min(info.y, innerHeight - 100) + 'px';
}
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
function posTip() {}

/* ---------- plan pane ---------- */
function buildKpis() {
  const defs = [
    ['hero', 'kWh/day served in 2030', 'served', v => nf(v), null],
    ['', 'Capital cost', 'capex', v => '$' + nf(v / 1e6, 2), 'M'],
    ['', 'Portfolio NPV', 'npv', v => fmtM(v), null],
    ['', 'Solar canopy', 'kwp', v => nf(v / 1000, 2), 'MWp'],
    ['', 'CO₂ avoided', 'co2', v => nf(v), 't/yr'],
    ['', 'Median payback', 'pay', v => nf(v, 1), 'years'],
    ['', 'Mean project IRR', 'irr', v => nf(v, 1), '%'],
    ['wide', 'Population within 3 km of a charger', 'pop', null, null]
  ];
  $('#kpis').innerHTML = defs.map(([c, l, k]) => {
    if (c === 'hero') return `<div class="kpi hero"><div><span>${l}</span><b id="k-${k}">0</b></div><div class="side"><span>Hubs</span><b id="k-n">0</b></div></div>`;
    if (k === 'pop') return `<div class="kpi wide"><span>${l}</span><b><i id="k-popb" style="font-style:normal;color:var(--mute)"></i><i class="arrow">to</i><i id="k-popa" style="font-style:normal"></i></b><em id="k-popd"></em></div>`;
    return `<div class="kpi ${c}"><span>${l}</span><b id="k-${k}">0</b></div>`;
  }).join('');
  const units = {capex: 'M', kwp: 'MWp', co2: 't/yr', pay: 'years', irr: '%'};
  $$('#kpis b').forEach(b => { const k = b.id.slice(2); if (units[k]) b.dataset.u = units[k]; });
}
function setKpi(id, v, fmt) {
  const el = $('#k-' + id), u = el.dataset.u;
  if (!u) return animateNum(el, v, fmt);
  if (!el.firstChild || !el._w) { el.innerHTML = '<i class="n" style="font-style:normal"></i><small>' + u + '</small>'; el._w = 1; }
  animateNum($('.n', el), v, fmt);
}
function updateKpis() {
  const s = cur().summary;
  animateNum($('#k-served'), s.served_kwh_day, nf);
  animateNum($('#k-n'), s.n, nf, 500);
  setKpi('capex', s.capex, v => '$' + nf(v / 1e6, 2));
  const npv = $('#k-npv'); animateNum(npv, s.npv, fmtM); npv.className = s.npv < 0 ? 'neg' : 'pos';
  setKpi('kwp', s.kwp, v => nf(v / 1000, 2));
  setKpi('co2', s.co2_t_2030, nf);
  setKpi('pay', s.median_payback, v => nf(v, 1));
  setKpi('irr', s.mean_irr * 100, v => nf(v, 1));
  $('#k-popb').textContent = pct(s.pop_cov_before);
  animateNum($('#k-popa'), s.pop_cov_after, pct);
  const d = (s.pop_cov_after - s.pop_cov_before) * 100;
  $('#k-popd').textContent = (d >= 0 ? '+' : MINUS) + nf(Math.abs(d), 1) + ' pp';
}

function buildTicks() {
  $('#ticks').innerHTML = BUDGETS.map((b, i) => `<button tabindex="-1" data-i="${i}">${b}</button>`).join('');
  $('#ticks').style.pointerEvents = 'auto';
  $$('#ticks button').forEach(b => b.addEventListener('click', () => setBudget(+b.dataset.i)));
  $('#ticks').removeAttribute('aria-hidden');
}
function syncBudgetUi() {
  const r = $('#budget'); r.value = S.bi;
  r.style.setProperty('--p', (S.bi / 8 * 100) + '%');
  const b = BUDGETS[S.bi];
  $('#budgetOut').textContent = bLabel(b);
  r.setAttribute('aria-valuetext', `${b} million US dollars`);
  $$('#ticks button').forEach((t, i) => t.classList.toggle('on', i === S.bi));
}

/* pareto */
function buildPareto() {
  const W = 360, H = 176, m = {l: 36, r: 10, t: 10, b: 24};
  const xs = b => m.l + (Math.log(b) - Math.log(.5)) / (Math.log(30) - Math.log(.5)) * (W - m.l - m.r);
  const ymax = 140000, ys = v => H - m.b - v / ymax * (H - m.t - m.b);
  const line = o => BUDGETS.map((b, i) => (i ? 'L' : 'M') + xs(b).toFixed(1) + ' ' + ys(S.data.solutions[o + '_' + b].summary.served_kwh_day).toFixed(1)).join('');
  const grid = [0, 50000, 100000].map(v => `<line class="grid" x1="${m.l}" x2="${W - m.r}" y1="${ys(v)}" y2="${ys(v)}"/><text x="${m.l - 6}" y="${ys(v) + 3.5}" text-anchor="end">${v / 1000}k</text>`).join('');
  const xt = [1, 2, 5, 12, 30].map(b => `<text x="${xs(b)}" y="${H - 6}" text-anchor="middle">$${b}M</text>`).join('');
  const pts = o => BUDGETS.map((b, i) => `<circle class="pt" data-o="${o}" data-i="${i}" tabindex="0" role="button" aria-label="${o === 'coverage' ? 'Max coverage' : 'Max NPV'} at ${b} million dollars" cx="${xs(b).toFixed(1)}" cy="${ys(S.data.solutions[o + '_' + b].summary.served_kwh_day).toFixed(1)}" r="3.4" fill="var(--${o === 'coverage' ? 'teal' : 'amber'})"/>`).join('');
  $('#pareto').innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Demand served against budget for both objectives">${grid}${xt}
    <path d="${line('coverage')}" fill="none" stroke="var(--teal)" stroke-width="2.2" stroke-linejoin="round"/>
    <path d="${line('profit')}" fill="none" stroke="var(--amber)" stroke-width="2.2" stroke-linejoin="round" stroke-dasharray="5 4"/>
    <line id="pMark" y1="${m.t}" y2="${H - m.b}" stroke="var(--text)" stroke-opacity=".5" stroke-dasharray="2 3"/>
    ${pts('coverage')}${pts('profit')}<circle id="pCur" r="7" fill="none" stroke="var(--text)" stroke-width="2"/></svg>
    <div class="pareto-key"><span><i style="background:var(--teal)"></i>Max coverage</span><span><i style="background:var(--amber)"></i>Max NPV</span></div>`;
  S.pxy = (o, i) => [xs(BUDGETS[i]), ys(S.data.solutions[o + '_' + BUDGETS[i]].summary.served_kwh_day)];
  $$('#pareto .pt').forEach(c => {
    const go = () => { setObjective(c.dataset.o, true); setBudget(+c.dataset.i); };
    c.addEventListener('click', go);
    c.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
  });
}
function updatePareto() {
  const [x, y] = S.pxy(S.obj, S.bi);
  const c = $('#pCur'), mk = $('#pMark');
  c.setAttribute('cx', x); c.setAttribute('cy', y); mk.setAttribute('x1', x); mk.setAttribute('x2', x);
}

/* legend */
function legendHtml() {
  const ac = S.obj === 'coverage' ? 'var(--teal)' : 'var(--amber)';
  const dot = (px, c, extra = '') => `<span class="sw"><i style="width:${px}px;height:${px}px;background:${c};${extra}"></i></span>`;
  return `
  <div>${dot(6, ac, 'box-shadow:0 0 8px ' + ac)}Proposed hub, tier S</div>
  <div>${dot(9, ac, 'box-shadow:0 0 10px ' + ac)}Tier M</div>
  <div>${dot(13, ac, 'box-shadow:0 0 12px ' + ac)}Tier L</div>
  <div>${dot(5, 'var(--mute)')}Existing charger (${nf(S.data.existing.length)})</div>
  <div><span class="sw"><i style="width:16px;height:16px;border:1.5px solid ${ac};background:transparent"></i></span>3 km reach</div>
  <div><span class="grad" style="background:linear-gradient(90deg,transparent,${S.heat === 'unserved' ? '#d73c8f' : '#ff8a1e'},#ffd9a0)"></span>${S.heat === 'unserved' ? 'Unserved demand' : 'EV charging demand'}</div>`;
}
function updateLegend() { $('#legendFloat').innerHTML = $('#legendInline').innerHTML = legendHtml(); }

/* ---------- sites pane ---------- */
function tierName(t) { const x = S.data.meta.tiers[t]; return `${x.ac}× AC 22 kW + ${x.dc}× DC ${x.dckw} kW`; }
function renderSites() {
  const p = $('#p-sites');
  if (S.sel && S.sites[S.sel] && cur().sites.some(x => x.cid === S.sel)) return renderCard(p);
  S.sel = null;
  const h = hubs().sort((a, b) => b.served - a.served);
  p.innerHTML = `<h3>${h.length} hubs in this plan</h3><p>Select a hub to fly there and see its economics. Ranked by demand served.</p>
  <ul class="list">${h.map(s => `<li><button data-cid="${s.cid}"><span class="tier ${s.tier}">${s.tier}</span><span><span class="nm" dir="auto">${esc(noEmoji(s.name))}</span><span class="sub">${TYPES[s.type] || s.type}, ${nf(s.kwp)} kWp</span></span><span class="v">${nf(s.served)}<br><span class="sub">kWh/day</span></span></button></li>`).join('')}</ul>`;
  $$('button[data-cid]', p).forEach(b => b.addEventListener('click', () => selectSite(b.dataset.cid, true)));
}
function renderCard(p) {
  const s = {...cur().sites.find(x => x.cid === S.sel), ...S.sites[S.sel]};
  const m = (l, v, u = '') => `<div><span>${l}</span><b>${v}${u ? `<small>${u}</small>` : ''}</b></div>`;
  const frcN = +(s.tt_frc || '').replace('FRC', '');
  p.innerHTML = `<button class="back" id="backList">Back to all hubs</button>
  <div><h3 class="site-title" dir="auto">${esc(noEmoji(s.name))}</h3>
  <div class="badges"><span class="badge">${TYPES[s.type] || s.type}</span><span class="badge acc">Tier ${s.tier}: ${tierName(s.tier)}</span><span class="badge ${s.lot_src === 'assumed' ? 'warn' : ''}">${s.lot_src === 'mapped' ? 'Lot mapped in OSM' : s.lot_src === 'satellite' ? 'Lot measured on satellite image' : 'Lot size assumed'}</span></div></div>
  <div class="grid2">
    ${m('Served in 2030', nf(s.served), 'kWh/day')}${m('Canopy', nf(s.kwp), 'kWp')}
    ${m('PV generation', nf(s.pv_mwh), 'MWh/yr')}${m('PV share of energy', pct(s.pv_share, 0))}
    ${m('Capital cost', fmtK(s.capex))}${m('NPV', `<i class="${s.npv < 0 ? 'neg' : 'pos'}" style="font-style:normal">${fmtK(s.npv)}</i>`)}
    ${m('IRR', pct(s.irr))}${has(s.payback) ? m('Payback', nf(s.payback, 1), 'years') : m('Payback', 'over 12', 'years')}
    ${m('CO₂ avoided', nf(s.co2_2030), 't/yr')}${m('Revenue 2030', fmtK(s.rev_2030), '/yr')}
  </div>
  <dl class="ctx">
    <dt>Existing chargers within 1 km</dt><dd>${s.chg_1km}</dd>
    <dt>Existing chargers within 3 km</dt><dd>${s.chg_3km} (${nf(s.chg_kw_3km)} kW)</dd>
    <dt>Distance to HV grid</dt><dd>${nf(s.d_grid_m)} m</dd>
    <dt>Distance to a main road</dt><dd>${nf(s.d_main_road_m)} m</dd>
    <dt>TomTom road class</dt><dd>${s.tt_frc ? s.tt_frc + ', ' + (FRC[frcN] || 'unclassified') : NA + ' (no TomTom traffic data for this site)'}</dd>
    <dt>Free-flow speed</dt><dd>${has(s.tt_free_kmh) && s.tt_free_kmh > 0 ? nf(s.tt_free_kmh) + ' km/h' + (has(s.tt_ratio) ? ' (current / free-flow ' + nf(s.tt_ratio, 2) + ')' : '') : NA}</dd>
    <dt>Lot area</dt><dd>${nf(s.lot_m2)} m²${s.lot_src === 'assumed' ? ' (assumed by host type, not measured)' : s.lot_src === 'satellite' ? ' (satellite image)' : ' (OSM polygon)'}</dd>
    <dt>Population within 3 km</dt><dd>${nf(s.pop_3km)}</dd>
    <dt>PV yield</dt><dd>${nf(s.pv_kwh_kwp)} kWh/kWp</dd>
  </dl>`;
  $('#backList').addEventListener('click', () => { S.sel = null; renderSites(); render(); fitHubs(); });
}
function selectSite(cid, fly) {
  S.sel = cid; renderSites(); render();
  setTab('sites'); if (isMobile() && $('#dock').dataset.state === 'peek') setSheet('half');
  if (fly) flyTo(S.sites[cid]);
  $('#p-sites').scrollTop = 0; $('.panes').scrollTop = 0;
}

/* ---------- compare ---------- */
function renderCompare() {
  const s = cur().summary, D = S.data, M = D.meta;
  const propKw = cur().sites.reduce((a, x) => a + M.tiers[x.tier].kw, 0);
  const row = (l, b, a) => `<div class="bar-row"><div class="lab"><span>${l}</span><span>${pct(b)} <span style="color:var(--mute)">to</span> <b style="color:var(--accent)">${pct(a)}</b></span></div><div class="track"><i class="a" style="width:${a * 100}%"></i><i class="b" style="width:${b * 100}%"></i></div></div>`;
  const exW = M.existing_mw, share = s.served_kwh_day / M.residual;
  const up = D.or.baseline.map(r => `<tr><td>${bLabel(r.budget_musd)}</td><td>${nf(r.naive_served)}</td><td>${nf(r.milp_served)}</td><td>+${nf(r.uplift_pct, 0)}%</td></tr>`).join('');
  $('#p-compare').innerHTML = `
  <div><h3>Before and after, ${bLabel(BUDGETS[S.bi])}</h3><p>${s.n} hubs, ${S.obj === 'coverage' ? 'maximising demand served' : 'maximising NPV'}. Grey is today, colour is with the plan.</p></div>
  <div class="bars">${row('Population within 3 km of a charger', s.pop_cov_before, s.pop_cov_after)}${row('EV demand within 3 km of a charger', s.dem_cov_before, s.dem_cov_after)}</div>
  <button class="btnline" id="toggleBefore">${S.before ? 'Show proposed hubs on the map' : 'Show existing chargers only on the map'}</button>
  <h2 class="h2">Existing network against proposed hubs</h2>
  <div class="stat3">
    <div><span>Existing chargers</span><b>${nf(M.n_existing)}</b><small>${nf(exW, 1)} MW; TomTom, Open Charge Map, OSM</small></div>
    <div><span>Proposed hubs</span><b style="color:var(--accent)">${nf(s.n)}</b><small>${nf(propKw / 1000, 1)} MW, ${nf(propKw / 1000 / exW * 100, 0)}% of today's capacity</small></div>
  </div>
  <div class="bar-row"><div class="lab"><span>Share of unserved 2030 demand captured</span><span>${pct(share, 0)}</span></div><div class="track"><i class="a" style="width:${Math.min(100, share * 100)}%"></i></div>
  <p style="margin-top:8px;font-size:12.5px">${nf(s.served_kwh_day)} of ${nf(M.residual)} kWh/day left after existing chargers. Demand is a modelled proxy.</p></div>
  <h2 class="h2">Optimiser against a naive baseline</h2>
  <table class="uplift"><thead><tr><th>Budget</th><th>Naive, kWh/day</th><th>MILP, kWh/day</th><th>Gain</th></tr></thead><tbody>${up}</tbody></table>
  <p style="font-size:12.5px">Naive means picking the highest-demand hosts first until the money runs out. Siting for coverage avoids stacking hubs on top of each other.</p>`;
  $('#toggleBefore').addEventListener('click', () => setBefore(!S.before));
}

/* ---------- sensitivity ---------- */
function renderSens() {
  const D = S.data.sens, rows = D.rows.filter(r => r.case !== 'Base').sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta));
  const max = Math.max(...rows.map(r => Math.abs(r.delta)));
  $('#p-sens').innerHTML = `<div><h3>What moves the NPV</h3><p>Base portfolio: Max NPV at $8 M, ${S.data.solutions['profit_8'].summary.n} hubs, ${fmtM(D.base_capex)} capex, NPV <b class="${D.base_npv < 0 ? 'neg' : 'pos'}">${fmtM(D.base_npv, 2, true)}</b>. Each bar changes one assumption.</p></div>
  <div class="torn">${rows.map((r, i) => `<div class="row"><div class="lab"><span>${esc(r.case)}${(D.base_npv < 0 && r.npv > 0) ? '<span class="flip">flips positive</span>' : (D.base_npv >= 0 && r.npv < 0) ? '<span class="flip">turns negative</span>' : ''}</span><span>${fmtM(r.delta, 2, true)}</span></div>
    <div class="t"><i class="${r.delta >= 0 ? 'up' : 'dn'}" style="width:${Math.abs(r.delta) / max * 50}%;animation-delay:${i * 40}ms"></i></div></div>`).join('')}</div>
  <div class="axis"><span>NPV falls</span><span>Change from base</span><span>NPV rises</span></div>
  <button class="btnline" id="loadBase">Load the base portfolio on the map</button>`;
  $('#loadBase').addEventListener('click', () => { setObjective('profit', true); setBudget(5); setTab('plan'); });
}

/* ---------- verdict ---------- */
function renderVerdict() {
  const D = S.data, sn = D.sens, base = D.solutions['profit_8'].summary, cov8 = D.solutions['coverage_8'].summary;
  const flips = sn.rows.filter(r => r.npv > 0).sort((a, b) => b.npv - a.npv);
  const worst = sn.rows.filter(r => r.case !== 'Base').sort((a, b) => a.delta - b.delta).slice(0, 3);
  const ph = D.phasing12 ? D.or.phasing : D.or.phasing;
  const tot = ph.reduce((a, x) => a + x.capex, 0);
  const posBase = sn.base_npv >= 0;
  const neg = sn.rows.filter(r => r.case !== 'Base' && r.npv < 0).sort((a, b) => a.npv - b.npv);
  const best = sn.rows.filter(r => r.case !== 'Base').sort((a, b) => b.delta - a.delta).slice(0, 3);
  $('#p-verdict').innerHTML = `
  <div class="verdict-hero">${posBase ? `At base inputs the max-NPV plan clears its 12% hurdle by only <span style="color:var(--good)">${fmtM(sn.base_npv)}</span> over 12 years.` : `At base inputs the portfolio loses <span>${fmtM(-sn.base_npv)}</span> over 12 years.`}</div>
  <p>On ${fmtM(sn.base_capex, 1)} of capital the NPV is ${fmtM(sn.base_npv, 2, true)}, about ${nf(Math.abs(sn.base_npv) / sn.base_capex * 100, 1)}% of capex, with a median payback of <b>${nf(base.median_payback, 1)} years</b> against a 12-year horizon and a 12% discount rate. Mean IRR is ${pct(base.mean_irr)}. ${posBase ? `${base.npv_positive} of ${base.n} hubs are positive, each by a small amount. The coverage plan at the same budget is still negative (${fmtM(cov8.npv)}). Tariffs and the exchange rate are published values; charger and canopy costs, demand, host share and the discount rate are assumed, so the sign is not secure.` : 'Hubs earn their money back but not the cost of capital.'}</p>
  ${posBase ? `<div><h3>What turns it negative</h3><p style="margin-bottom:8px">Resulting portfolio NPV when one assumption changes.</p>
  <ul class="flips bad">${neg.map(r => `<li><span>${esc(r.case)}</span><span>${fmtM(r.npv)}</span></li>`).join('')}</ul></div>
  <div><h3>What helps most</h3>
  <ul class="flips">${best.map(r => `<li><span>${esc(r.case)}</span><span>${fmtM(r.npv, 2, true)}</span></li>`).join('')}</ul></div>` : `<div><h3>What flips it positive</h3><p style="margin-bottom:8px">Resulting portfolio NPV when one assumption changes.</p>
  <ul class="flips">${flips.map(r => `<li><span>${esc(r.case)}</span><span>${fmtM(r.npv, 2, true)}</span></li>`).join('')}</ul></div>
  <div><h3>What makes it worse</h3>
  <ul class="flips bad">${worst.map(r => `<li><span>${esc(r.case)}</span><span>${fmtM(r.npv)}</span></li>`).join('')}</ul></div>`}
  <p>The economics are decided by tariffs, capex, demand and the discount rate more than by siting. A model variant that limits each hub to what its chargers can serve without long queues (in the docs, not in this app) gives lower numbers.</p>
  <div><h3>The price of coverage</h3>
  <p>At $8 M, siting for coverage serves ${nf(cov8.served_kwh_day)} kWh/day and reaches ${pct(cov8.pop_cov_after)} of the population, with NPV ${fmtM(cov8.npv)}. Siting for profit serves ${nf(base.served_kwh_day)} kWh/day, reaches ${pct(base.pop_cov_after)}, with NPV ${fmtM(base.npv)}. The gap, ${fmtM(base.npv - cov8.npv)}, is what wider geographic reach costs.</p></div>
  <div><h3>Batteries stay out</h3><p>Every plan has 0 kWh of storage. Under a flat tariff a battery saves nothing, and under an illustrative time-of-use tariff its simple payback is about ${nf(D.or.battery_lp[1].simple_payback_yr, 0)} years.</p></div>
  <div><h3>Build in three phases</h3>
  <div class="phase" role="img" aria-label="Phasing of the 12 million plan">${ph.map(x => `<div style="flex:${x.capex / tot}">${x.sites}</div>`).join('')}</div>
  <p style="margin-top:8px">The $12 M plan (${ph.reduce((a, x) => a + x.sites, 0)} hubs) in three stages: ${ph.map(x => fmtM(x.capex, 1) + ' for ' + x.sites + ' hubs').join(', then ')}. Phase 1 alone serves ${nf(ph[0].served)} kWh/day.</p></div>
  <div class="note">Demand is a modelled proxy built from population and fleet assumptions, not observed charging sessions. Charger and canopy costs, host share and the discount rate are assumptions; tariffs and the exchange rate are published values. Treat the numbers as a ranking tool, not a forecast.</div>`;
}

/* ---------- about ---------- */
function renderAbout() {
  const a = S.data.meta.assumptions, t = S.data.meta.tiers;
  $('#aboutBody').innerHTML = `
  <h2 id="aboutTitle">How this was built</h2>
  <p>${S.data ? Object.keys(S.sites).length : 250} candidate host sites across Greater Cairo (malls, hospitals, universities, compounds, fuel stations, car parks) are scored, then a mixed-integer program chooses which to build under a capital budget. Each chosen hub gets a solar canopy over its parking lot and a charger tier.</p>
  <h3>Two objectives</h3>
  <ul><li><b>Max coverage:</b> a capacitated max-coverage facility-location model that maximises EV demand served.</li><li><b>Max NPV:</b> the same model with portfolio net present value as the objective.</li></ul>
  <p>All nine budgets for both objectives were solved ahead of time. The slider switches between stored solutions.</p>
  <h3>Data sources</h3>
  <ul><li><b>OpenStreetMap via Geofabrik:</b> host sites, parking lots, roads, power lines, substations and existing chargers.</li>
  <li><b>TomTom EV Search and Traffic Flow:</b> existing chargers, road class and free-flow speed${S.data.meta.flow_snapshot ? ' (one snapshot, ' + esc(S.data.meta.flow_snapshot) + ')' : ''}. Sites without TomTom traffic data show n/a.</li>
  <li><b>Open Charge Map public export:</b> cross-check of the charger list.</li>
  <li><b>WorldPop:</b> population on a 1 km grid.</li><li><b>PVGIS:</b> solar yield per kWp for each site.</li></ul>
  <h3>Demand is a proxy</h3>
  <p>EV charging demand is modelled from population, an assumed fleet path (${nf(a.fleet_now)} EVs in Greater Cairo at the end of 2025, itself 60% of the national count by assumption) and ${a.kwh_ev_day} kWh per EV per day of public charging. It is a modelled proxy, not measured sessions. Existing chargers are subtracted to get unserved demand.</p>
  <h3>Charger tiers</h3>
  <table><tbody>${Object.entries(t).map(([k, x]) => `<tr><td>Tier ${k}</td><td>${tierName(k)}, up to ${x.maxkwp} kWp</td></tr>`).join('')}</tbody></table>
  <h3>Inputs: published or assumed</h3>
  <table><tbody>
  <tr><td>Exchange rate</td><td>EGP ${a.fx} per USD</td><td>published, 30 Nov 2026</td></tr>
  <tr><td>Retail price, AC / DC</td><td>EGP ${a.price_ac} / ${a.price_dc} per kWh</td><td>published (Infinity, Aug 2026)</td></tr>
  <tr><td>Supply price to the station</td><td>EGP ${a.grid_cost} per kWh</td><td>published (EgyptERA, April 2026, low voltage)</td></tr>
  <tr><td>Host tariff for surplus solar</td><td>EGP ${a.host_tariff} per kWh, sold at ${a.host_pv_price * 100}%</td><td>tariff published; the ${a.host_pv_price * 100}% is assumed</td></tr>
  <tr><td>Grid emission factor</td><td>${a.ef_grid} kg CO₂e per kWh</td><td>published (Ember, Egypt 2025, lifecycle)</td></tr>
  <tr><td>Solar canopy</td><td>$${a.capex_kwp} per kWp</td><td>assumed</td></tr>
  <tr><td>DC charger 60 / 90 kW</td><td>$${nf(a.capex_dc60)} / $${nf(a.capex_dc90)}</td><td>assumed</td></tr>
  <tr><td>AC charger 22 kW</td><td>$${nf(a.capex_ac)}</td><td>assumed</td></tr>
  <tr><td>Host revenue share</td><td>${a.host_share * 100}%</td><td>assumed</td></tr>
  <tr><td>Discount rate, horizon</td><td>${a.disc * 100}%, ${a.years} years</td><td>assumed</td></tr>
  <tr><td>Share of energy on DC</td><td>${a.dc_share * 100}%</td><td>assumed</td></tr>
  <tr><td>Public charging per EV</td><td>${a.kwh_ev_day} kWh/day</td><td>assumed</td></tr>
  <tr><td>Fleet growth to 2030</td><td>×7.5 on the end-2025 stock</td><td>assumed</td></tr>
  <tr><td>Use of existing chargers</td><td>${S.data.meta.exist_util * 100}% of nameplate</td><td>assumed</td></tr>
  <tr><td>Petrol car emissions</td><td>${a.ice_kg_km} kg CO₂ per km</td><td>assumed (8 l/100 km)</td></tr></tbody></table>
  <h3>Limits</h3><p>Lots marked assumed have no mapped footprint, so their canopy size rests on an assumed lot area per host type. Host building loads and hourly charging shapes are assumed. Existing-charger counts are a snapshot of three public sources and may miss private or new sites. The full register is in docs/ASSUMPTIONS.md.</p>`;
}
function openAbout(o) {
  const d = $('#about'); d.hidden = !o;
  if (o) { d._prev = document.activeElement; $('.drawer-x').focus(); } else d._prev && d._prev.focus();
}

/* ---------- controls ---------- */
let fitT;
function afterScenario(fit = true) {
  syncBudgetUi(); updateKpis(); updatePareto(); updateLegend();
  if (S.sel && !cur().sites.some(x => x.cid === S.sel)) S.sel = null;
  renderSites(); renderCompare(); render();
  if (fit && !S.sel) { clearTimeout(fitT); fitT = setTimeout(fitHubs, 380); }
}
function setBudget(i) { S.bi = Math.max(0, Math.min(8, i)); afterScenario(); }
function setObjective(o, quiet) {
  S.obj = o; document.body.dataset.obj = o;
  $$('#segObj button').forEach(b => b.setAttribute('aria-checked', b.dataset.v === o));
  afterScenario(!quiet);
}
function setBefore(v) {
  S.before = v; $('#chBefore').setAttribute('aria-pressed', v); render();
  if ($('#p-compare').offsetParent) renderCompare();
}
function setTab(t) {
  S.tab = t;
  $$('.tabs [role=tab]').forEach(b => { const on = b.dataset.tab === t; b.setAttribute('aria-selected', on); b.tabIndex = on ? 0 : -1; });
  $$('.pane').forEach(p => p.hidden = p.id !== 'p-' + t);
  $('.panes').scrollTop = 0;
}
function setSheet(s) {
  $('#dock').dataset.state = s;
  setTimeout(() => map && map.resize(), 380);
}
function setTheme(th, persist) {
  S.theme = th; document.documentElement.dataset.theme = th;
  if (persist) try { localStorage.setItem('theme', th); } catch (e) {}
  const b = $('#btnTheme'); b.setAttribute('aria-label', th === 'dark' ? 'Switch to light theme' : 'Switch to dark theme');
  $('#icoTheme').innerHTML = th === 'dark'
    ? '<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6L7 7M17 17l1.4 1.4M5.6 18.4L7 17M17 7l1.4-1.4"/>'
    : '<path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z"/>';
  if (map) { map.setStyle(STYLES[th]); render(); }
  updateLegend();
}

function wire() {
  $('#budget').addEventListener('input', e => setBudget(+e.target.value));
  $$('#segObj button').forEach(b => b.addEventListener('click', () => setObjective(b.dataset.v)));
  $$('#segHeat button').forEach(b => b.addEventListener('click', () => {
    S.heat = b.dataset.v; $$('#segHeat button').forEach(x => x.setAttribute('aria-checked', x === b)); updateLegend(); render();
  }));
  const tg = (id, k) => $(id).addEventListener('click', e => { S[k] = !S[k]; e.currentTarget.setAttribute('aria-pressed', S[k]); render(); });
  tg('#chRings', 'rings'); tg('#chGrid', 'grid');
  $('#chBefore').addEventListener('click', () => setBefore(!S.before));
  $$('.tabs [role=tab]').forEach(b => b.addEventListener('click', () => { setTab(b.dataset.tab); if (isMobile() && $('#dock').dataset.state === 'peek' && b.dataset.tab !== 'plan') setSheet('half'); }));
  $('.tabs').addEventListener('keydown', e => {
    const ts = $$('.tabs [role=tab]'), i = ts.findIndex(t => t === document.activeElement);
    if (i < 0 || !['ArrowRight', 'ArrowLeft', 'Home', 'End'].includes(e.key)) return;
    e.preventDefault();
    const n = e.key === 'Home' ? 0 : e.key === 'End' ? ts.length - 1 : (i + (e.key === 'ArrowRight' ? 1 : -1) + ts.length) % ts.length;
    ts[n].focus(); ts[n].click();
  });
  $('#btnTheme').addEventListener('click', () => setTheme(S.theme === 'dark' ? 'light' : 'dark', true));
  $('#btnAbout').addEventListener('click', () => openAbout(true));
  $$('[data-close]').forEach(b => b.addEventListener('click', () => openAbout(false)));
  addEventListener('keydown', e => {
    if (e.key === 'Escape') { if (!$('#about').hidden) openAbout(false); else if (S.sel) { S.sel = null; renderSites(); render(); } }
  });
  // bottom sheet
  const g = $('#grab'), order = ['peek', 'half', 'full'];
  g.addEventListener('click', () => { const d = $('#dock').dataset.state; setSheet(d === 'peek' ? 'half' : 'peek'); });
  let y0 = null;
  g.addEventListener('touchstart', e => { y0 = e.touches[0].clientY; }, {passive: true});
  g.addEventListener('touchend', e => {
    if (y0 == null) return; const dy = e.changedTouches[0].clientY - y0; y0 = null;
    if (Math.abs(dy) < 24) return;
    const i = order.indexOf($('#dock').dataset.state); setSheet(order[Math.max(0, Math.min(2, i + (dy < 0 ? 1 : -1)))]);
  });
  // play sweep
  $('#btnPlay').addEventListener('click', () => {
    const b = $('#btnPlay');
    if (S.play) { clearInterval(S.play); S.play = null; b.classList.remove('on'); return; }
    b.classList.add('on'); setBudget(0);
    S.play = setInterval(() => { if (S.bi >= 8) { clearInterval(S.play); S.play = null; b.classList.remove('on'); return; } setBudget(S.bi + 1); }, 1700);
  });
  $('#budget').addEventListener('pointerdown', () => { if (S.play) $('#btnPlay').click(); });
  matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change', e => { try { if (localStorage.getItem('theme')) return; } catch (x) {} setTheme(e.matches ? 'dark' : 'light'); });
}

/* ---------- boot ---------- */
async function boot() {
  let th = matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
  try { th = localStorage.getItem('theme') || th; } catch (e) {}
  const q = new URLSearchParams(location.search);
  if (q.get('theme')) th = q.get('theme');
  S.theme = th; document.documentElement.dataset.theme = th;
  const get = f => fetch('data/' + f).then(r => { if (!r.ok) throw new Error(f); return r.json(); });
  try {
    const [solutions, sites, cells, existing, subs, lines, meta, sens, or] = await Promise.all(
      ['solutions', 'sites', 'cells', 'existing', 'substations'].map(n => get(n + '.json'))
        .concat([get('lines.geojson'), get('meta.json'), get('sensitivity.json'), get('or_extras.json')]));
    S.data = {solutions, cells, existing, subs, lines, meta, sens, or};
    sites.forEach(s => S.sites[s.cid] = s);
    await initMap();
  } catch (e) {
    $('#loader p').textContent = 'Could not load data or map libraries. Serve this folder over http and check your connection.';
    console.error(e); return;
  }
  setTheme(th); buildKpis(); buildTicks(); buildPareto(); renderSens(); renderVerdict(); renderAbout(); wire();
  const st = q.get('sheet'); if (st) $('#dock').dataset.state = st;
  const o = q.get('obj'); if (o) { S.obj = o; document.body.dataset.obj = o; $$('#segObj button').forEach(b => b.setAttribute('aria-checked', b.dataset.v === o)); }
  if (q.get('b')) S.bi = BUDGETS.indexOf(+q.get('b'));
  if (q.get('tab')) setTab(q.get('tab'));
  if (q.get('rings')) { S.rings = true; $('#chRings').setAttribute('aria-pressed', true); }
  if (q.get('grid')) { S.grid = true; $('#chGrid').setAttribute('aria-pressed', true); }
  if (q.get('heat')) { S.heat = q.get('heat'); $$('#segHeat button').forEach(x => x.setAttribute('aria-checked', x.dataset.v === S.heat)); }
  syncBudgetUi(); updateKpis(); updatePareto(); updateLegend(); renderSites(); renderCompare(); render();
  if (q.get('site')) { selectSite(q.get('site'), true); }
  else setTimeout(fitHubs, 250);
  requestAnimationFrame(loop);
  setTimeout(() => $('#loader').classList.add('done'), 500);
}
boot();
})();
