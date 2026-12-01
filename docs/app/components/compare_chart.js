/**
 * 팀 비교 그래프 (views/compare.js) — 직접 그린 SVG.
 *  - 꺾은선 '시간에 따른 팀 흐름': 팀마다 색(--cmp-c1~7, 8번째 팀부터 점선), 올리면 세로선 + 그 날짜 팀별 값 한 줄씩,
 *    x축 바로 위 사건 표식(번호, 같은 주는 묶음), 4팀 이하면 선 끝에 이름.
 *  - 산점도 '지표로 팀 자리 보기': 세로·가로 지표, 고른 팀들 가운데값으로 네 구역, 점 옆 팀 이름.
 * 색은 css/compare.css 의 .cmp-viz 토큰(밝은·어두운 테마 따로, dataviz 검사기 통과). 계산은 compare_series.js.
 * 말풍선의 팀 이름은 textContent 로 넣는다(데이터에서 온 글).
 */
import { escapeHtml } from '../util.js';
import { niceTicks } from '../compare_series.js';

const SVG_NS = 'http://www.w3.org/2000/svg';
const LINE_H = 320;
const SCATTER_H = 360;
const MIN_W = 300;
const DIRECT_LABEL_MAX = 4;
const LABEL_GAP = 14;
const X_TICKS = 6;
const MARK_GAP = 24;
const MARK_ROWS = 3;
const MARK_ROW_H = 22;

const fmtVal = (v, mode) => {
  if (v === null || v === undefined || !Number.isFinite(v)) return '—';
  const s = Number.isInteger(v) ? v.toLocaleString('ko-KR') : v.toLocaleString('ko-KR', { maximumFractionDigits: 1 });
  if (mode === 'pct') return `${v > 0 ? '+' : ''}${s}%`;
  if (mode === 'delta') return `${v > 0 ? '+' : ''}${s}`;
  return s;
};

function shortDate(iso, spanDays) {
  const [y, m, d] = iso.split('-');
  // 앱 다른 곳과 같은 꼴: 짧으면 '9/15'(홈 공연 날짜처럼), 길면 '2025-11' (2026-12-01 날짜 형식 맞춤)
  return spanDays <= 200 ? `${Number(m)}/${Number(d)}` : `${y}-${m}`;
}

function widthOf(host) {
  return Math.max(MIN_W, Math.round(host.clientWidth || host.getBoundingClientRect().width || 760));
}

function el(tag, attrs = {}, text = '') {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (text) n.textContent = text;
  return n;
}

/** 말풍선 줄의 짧은 선 열쇠 (칸 상자 대신 선 — 꺾은선 그림과 같게) */
function lineKey(slot, dashed) {
  const svg = document.createElementNS(SVG_NS, 'svg');
  svg.setAttribute('width', '16');
  svg.setAttribute('height', '8');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('class', `cmp-key cmp-s${slot}`);
  const ln = document.createElementNS(SVG_NS, 'line');
  ln.setAttribute('x1', '1'); ln.setAttribute('x2', '15'); ln.setAttribute('y1', '4'); ln.setAttribute('y2', '4');
  if (dashed) ln.setAttribute('stroke-dasharray', '4 2');
  svg.appendChild(ln);
  return svg;
}

function tipBox(host) {
  let tip = host.querySelector(':scope > .cmp-tip');
  if (!tip) {
    tip = el('div', { class: 'cmp-tip', role: 'status', 'aria-live': 'polite' });
    host.appendChild(tip);
  }
  return tip;
}

function placeTip(host, tip, x, y) {
  tip.hidden = false;
  const hw = host.clientWidth;
  const tw = tip.offsetWidth;
  const left = x + 14 + tw > hw ? Math.max(4, x - 14 - tw) : x + 14;
  tip.style.left = `${left}px`;
  tip.style.top = `${Math.max(4, y)}px`;
}

/** 사건 표식 줄: 앞 표식과 MARK_GAP 보다 가까우면 다음 줄로 (최대 MARK_ROWS 줄, 다 차면 가장 먼 줄) */
export function markerRows(xs, gap = MARK_GAP, rows = MARK_ROWS) {
  const lastX = new Array(rows).fill(-Infinity);
  return xs.map((x) => {
    let r = lastX.findIndex(v => x - v >= gap);
    if (r < 0) r = lastX.indexOf(Math.min(...lastX));
    lastX[r] = x;
    return r;
  });
}

/** 선 끝 이름 자리: 값 순서대로 겹치지 않게 LABEL_GAP 씩 밀기 */
export function spreadLabels(ys, top, bottom, gap = LABEL_GAP) {
  const order = ys.map((y, i) => ({ y, i })).sort((a, b) => a.y - b.y);
  for (let k = 1; k < order.length; k += 1) {
    if (order[k].y - order[k - 1].y < gap) order[k].y = order[k - 1].y + gap;
  }
  const over = order.length ? order[order.length - 1].y - bottom : 0;
  if (over > 0) for (const o of order) o.y = Math.max(top, o.y - over);
  const out = new Array(ys.length);
  for (const o of order) out[o.i] = o.y;
  return out;
}

function markerSvg(mk, x, y) {
  const one = mk.items.length === 1;
  const slotCls = one && mk.slot ? ` cmp-s${mk.slot}` : '';
  const shape = one
    ? `<circle class="cmp-mk-shape${slotCls}" cx="${x}" cy="${y}" r="9"></circle>`
    : `<rect class="cmp-mk-shape cmp-mk-group" x="${x - 11}" y="${y - 9}" width="22" height="18" rx="5"></rect>
       <text class="cmp-mk-count" x="${x + 13}" y="${y - 6}">×${mk.items.length}</text>`;
  const label = `사건 ${mk.n}: ${mk.items.map(it => `${it.teamName} ${it.label} ${it.date}`).join(', ')}`;
  return `<g class="cmp-mk" tabindex="0" role="button" data-mk="${mk.n}" aria-label="${escapeHtml(label)}">
    <circle class="cmp-hit" cx="${x}" cy="${y}" r="14"></circle>${shape}
    <text class="cmp-mk-n" x="${x}" y="${y + 4}">${mk.n}</text></g>`;
}

/**
 * 꺾은선 그리기.
 * @param {HTMLElement} host
 * @param {{ weeks: string[], series: Array<{key: string, name: string, values: (number|null)[], slot: number, dashed: boolean}>,
 *           markers?: Array<object>, mode: string, title: string, height?: number }} model
 */
export function mountLineChart(host, model) {
  const { weeks, series, markers = [], mode } = model;
  const W = widthOf(host);
  const H = model.height || LINE_H;
  const direct = series.length <= DIRECT_LABEL_MAX && W >= 520;
  const m = { t: 24, r: direct ? 118 : 16, b: 34, l: 52 };
  const pw = W - m.l - m.r;
  const n = weeks.length;
  const x = i => m.l + (n <= 1 ? pw / 2 : (i / (n - 1)) * pw);
  const mkRow = markerRows(markers.map(mk => x(mk.index)));
  if (markers.length) m.b += 6 + (Math.max(...mkRow) + 1) * MARK_ROW_H;
  const ph = H - m.t - m.b;
  const all = series.flatMap(s => s.values).filter(v => v !== null && Number.isFinite(v));
  const sc = niceTicks(Math.min(...all, 0), Math.max(...all, 0));
  const y = v => m.t + ph - ((v - sc.min) / (sc.max - sc.min)) * ph;
  const spanDays = n > 1 ? (Date.parse(weeks[n - 1]) - Date.parse(weeks[0])) / 86400000 : 0;
  const bottom = m.t + ph;

  const grid = sc.ticks.map(t => `<line class="${t === 0 && sc.min < 0 ? 'cmp-zero' : 'cmp-grid'}" x1="${m.l}" x2="${m.l + pw}" y1="${y(t)}" y2="${y(t)}"></line>
    <text class="cmp-ytick" x="${m.l - 8}" y="${y(t) + 4}">${escapeHtml(fmtVal(t, mode))}</text>`).join('');
  const tickN = Math.min(X_TICKS, n);
  const tickIdx = [...new Set(Array.from({ length: tickN }, (_, k) => Math.round((k / Math.max(1, tickN - 1)) * (n - 1))))];
  const xt = tickIdx.map(i => `<text class="cmp-xtick" x="${x(i)}" y="${H - 10}">${escapeHtml(shortDate(weeks[i], spanDays))}</text>`).join('');
  const guides = markers.map(mk => `<line class="cmp-guide" x1="${x(mk.index)}" x2="${x(mk.index)}" y1="${m.t}" y2="${bottom}"></line>`).join('');
  const paths = series.map(s => {
    let d = '';
    let pen = false;
    s.values.forEach((v, i) => {
      if (v === null || !Number.isFinite(v)) { pen = false; return; }
      d += `${pen ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`;
      pen = true;
    });
    return `<path class="cmp-line cmp-s${s.slot}${s.dashed ? ' is-dashed' : ''}" d="${d}"></path>`;
  }).join('');
  let ends = '';
  if (direct) {
    const lastY = series.map(s => {
      const v = [...s.values].reverse().find(z => z !== null && Number.isFinite(z));
      return v === undefined ? bottom : y(v);
    });
    const ly = spreadLabels(lastY, m.t + 4, bottom);
    ends = series.map((s, i) => `<line class="cmp-endkey cmp-s${s.slot}${s.dashed ? ' is-dashed' : ''}" x1="${m.l + pw + 6}" x2="${m.l + pw + 18}" y1="${ly[i]}" y2="${ly[i]}"></line>
      <text class="cmp-endlabel" x="${m.l + pw + 22}" y="${ly[i] + 4}">${escapeHtml(s.name.length > 9 ? `${s.name.slice(0, 8)}…` : s.name)}</text>`).join('');
  }
  const mkY = r => bottom + 18 + r * MARK_ROW_H;
  const mks = markers.map((mk, k) => markerSvg(mk, x(mk.index), mkY(mkRow[k]))).join('');

  host.innerHTML = `<svg class="cmp-svg" data-png viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" tabindex="0"
      aria-label="${escapeHtml(model.title)} — 왼쪽·오른쪽 화살표로 날짜를 옮겨 값을 봐요">
    ${grid}${guides}${paths}${ends}
    <line class="cmp-cross" x1="0" x2="0" y1="${m.t}" y2="${bottom}" visibility="hidden"></line>
    <g class="cmp-dots"></g>
    <rect class="cmp-overlay" x="${m.l}" y="${m.t}" width="${pw}" height="${ph}"></rect>
    ${mks}${xt}
  </svg>`;

  const svg = host.querySelector('svg');
  const cross = svg.querySelector('.cmp-cross');
  const dots = svg.querySelector('.cmp-dots');
  const tip = tipBox(host);
  tip.hidden = true;
  let cur = -1;

  const show = (i) => {
    if (i < 0 || i >= n) return;
    cur = i;
    const cx = x(i);
    cross.setAttribute('x1', cx); cross.setAttribute('x2', cx); cross.setAttribute('visibility', 'visible');
    dots.innerHTML = series.map(s => (s.values[i] === null ? ''
      : `<circle class="cmp-dot cmp-s${s.slot}" cx="${cx}" cy="${y(s.values[i])}" r="4"></circle>`)).join('');
    tip.replaceChildren(el('div', { class: 'cmp-tip-head' }, weeks[i]));
    const rows = series.map(s => ({ s, v: s.values[i] }))
      .sort((a, b) => (b.v ?? -Infinity) - (a.v ?? -Infinity));
    for (const { s, v } of rows) {
      const row = el('div', { class: 'cmp-tip-row' });
      row.append(lineKey(s.slot, s.dashed), el('strong', {}, fmtVal(v, mode)), el('span', {}, s.name));
      tip.appendChild(row);
    }
    const scale = svg.getBoundingClientRect().width / W || 1;
    placeTip(host, tip, cx * scale, m.t * scale);
  };
  const hide = () => {
    cur = -1;
    cross.setAttribute('visibility', 'hidden');
    dots.innerHTML = '';
    tip.hidden = true;
  };
  const idxAt = (clientX) => {
    const r = svg.getBoundingClientRect();
    const px = ((clientX - r.left) / r.width) * W;
    return Math.max(0, Math.min(n - 1, Math.round(((px - m.l) / pw) * (n - 1))));
  };
  const overlay = svg.querySelector('.cmp-overlay');
  overlay.addEventListener('pointermove', e => show(idxAt(e.clientX)));
  overlay.addEventListener('pointerleave', hide);
  svg.addEventListener('keydown', (e) => {
    if (e.target !== svg) return;
    if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
      e.preventDefault();
      show(cur < 0 ? n - 1 : Math.max(0, Math.min(n - 1, cur + (e.key === 'ArrowRight' ? 1 : -1))));
    } else if (e.key === 'Escape') hide();
  });
  svg.addEventListener('blur', hide);

  const byN = new Map(markers.map(mk => [String(mk.n), mk]));
  const showMk = (g) => {
    const mk = byN.get(g.dataset.mk);
    if (!mk) return;
    tip.replaceChildren(el('div', { class: 'cmp-tip-head' }, `사건 ${mk.n}${mk.items.length > 1 ? ` · ${mk.items.length}건` : ''}`));
    for (const it of mk.items) {
      const row = el('div', { class: 'cmp-tip-row cmp-tip-ev' });
      const s = series.find(z => z.key === it.teamKey);
      if (s) row.appendChild(lineKey(s.slot, s.dashed));
      row.append(el('strong', {}, it.label), el('span', {}, `${it.teamName} · ${it.date}`));
      tip.appendChild(row);
    }
    const scale = svg.getBoundingClientRect().width / W || 1;
    placeTip(host, tip, x(mk.index) * scale, Math.max(0, (bottom - 30 - mk.items.length * 22) * scale));
  };
  svg.querySelectorAll('.cmp-mk').forEach((g) => {
    g.addEventListener('pointerenter', () => showMk(g));
    g.addEventListener('pointerleave', hide);
    g.addEventListener('focus', () => showMk(g));
    g.addEventListener('blur', hide);
  });
}

/** 산점도 점 이름이 겹치면 아래로 비킨다 */
function labelSpots(pts) {
  const placed = [];
  return pts.map((p) => {
    let ly = p.cy + 4;
    for (let k = 0; k < 6 && placed.some(q => Math.abs(q.y - ly) < 13 && Math.abs(q.x - p.cx) < 70); k += 1) ly += 13;
    placed.push({ x: p.cx, y: ly });
    return ly;
  });
}

/**
 * 산점도 그리기.
 * @param {HTMLElement} host
 * @param {{ q: object, styles: Map<string, {slot: number, dashed: boolean}>, xLabel: string, yLabel: string, title: string, height?: number }} model
 *   q = compare_series.quadrants() 결과
 */
export function mountScatter(host, model) {
  const { q, styles, xLabel, yLabel } = model;
  const W = widthOf(host);
  const H = model.height || SCATTER_H;
  const m = { t: 30, r: 28, b: 44, l: 56 };
  const pw = W - m.l - m.r;
  const ph = H - m.t - m.b;
  const xs = niceTicks(0, Math.max(0, ...q.points.map(p => p.x)), 5);
  const ys = niceTicks(0, Math.max(0, ...q.points.map(p => p.y)), 5);
  const x = v => m.l + ((v - xs.min) / (xs.max - xs.min)) * pw;
  const y = v => m.t + ph - ((v - ys.min) / (ys.max - ys.min)) * ph;
  const grid = ys.ticks.map(t => `<line class="cmp-grid" x1="${m.l}" x2="${m.l + pw}" y1="${y(t)}" y2="${y(t)}"></line>
    <text class="cmp-ytick" x="${m.l - 8}" y="${y(t) + 4}">${escapeHtml(fmtVal(t, 'raw'))}</text>`).join('')
    + xs.ticks.map(t => `<text class="cmp-xtick" x="${x(t)}" y="${m.t + ph + 18}">${escapeHtml(fmtVal(t, 'raw'))}</text>`).join('');
  let mids = '';
  if (q.xMid !== null && q.yMid !== null) {
    mids = `<line class="cmp-mid" x1="${x(q.xMid)}" x2="${x(q.xMid)}" y1="${m.t}" y2="${m.t + ph}"></line>
      <line class="cmp-mid" x1="${m.l}" x2="${m.l + pw}" y1="${y(q.yMid)}" y2="${y(q.yMid)}"></line>
      <text class="cmp-quad" x="${m.l + pw - 6}" y="${m.t + 14}" text-anchor="end">${escapeHtml(q.names.hh)}</text>
      <text class="cmp-quad" x="${m.l + 6}" y="${m.t + 14}" text-anchor="start">${escapeHtml(q.names.hl)}</text>
      <text class="cmp-quad" x="${m.l + pw - 6}" y="${m.t + ph - 8}" text-anchor="end">${escapeHtml(q.names.lh)}</text>
      <text class="cmp-quad" x="${m.l + 6}" y="${m.t + ph - 8}" text-anchor="start">${escapeHtml(q.names.ll)}</text>`;
  }
  const pts = q.points.map(p => ({ ...p, cx: x(p.x), cy: y(p.y), st: styles.get(p.key) || { slot: 1, dashed: false } }));
  const ly = labelSpots(pts);
  const dots = pts.map((p, i) => {
    const right = p.cx < m.l + pw - 90;
    return `<g class="cmp-pt" tabindex="0" data-pt="${i}" aria-label="${escapeHtml(`${p.name}: ${yLabel} ${fmtVal(p.y, 'raw')}, ${xLabel} ${fmtVal(p.x, 'raw')} — ${p.qName}`)}">
      <circle class="cmp-hit" cx="${p.cx}" cy="${p.cy}" r="14"></circle>
      <circle class="cmp-pt-dot cmp-s${p.st.slot}${p.st.dashed ? ' is-hollow' : ''}" cx="${p.cx}" cy="${p.cy}" r="7"></circle>
      <text class="cmp-pt-label" x="${right ? p.cx + 11 : p.cx - 11}" y="${ly[i]}" text-anchor="${right ? 'start' : 'end'}">${escapeHtml(p.name.length > 10 ? `${p.name.slice(0, 9)}…` : p.name)}</text></g>`;
  }).join('');
  host.innerHTML = `<svg class="cmp-svg" data-png viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${escapeHtml(model.title)}">
    ${grid}${mids}
    <text class="cmp-axis-title" x="${m.l}" y="${m.t - 12}" text-anchor="start">↑ ${escapeHtml(yLabel)}</text>
    <text class="cmp-axis-title" x="${m.l + pw}" y="${H - 6}" text-anchor="end">${escapeHtml(xLabel)} →</text>
    ${dots}
  </svg>`;
  const svg = host.querySelector('svg');
  const tip = tipBox(host);
  tip.hidden = true;
  const show = (g) => {
    const p = pts[Number(g.dataset.pt)];
    if (!p) return;
    tip.replaceChildren(el('div', { class: 'cmp-tip-head' }, p.name));
    for (const [lbl, v] of [[yLabel, p.y], [xLabel, p.x]]) {
      const row = el('div', { class: 'cmp-tip-row' });
      row.append(el('strong', {}, fmtVal(v, 'raw')), el('span', {}, lbl));
      tip.appendChild(row);
    }
    tip.appendChild(el('div', { class: 'cmp-tip-foot' }, p.qName));
    const scale = svg.getBoundingClientRect().width / W || 1;
    placeTip(host, tip, p.cx * scale, Math.max(0, (p.cy - 30) * scale));
  };
  svg.querySelectorAll('.cmp-pt').forEach((g) => {
    g.addEventListener('pointerenter', () => show(g));
    g.addEventListener('pointerleave', () => { tip.hidden = true; });
    g.addEventListener('focus', () => show(g));
    g.addEventListener('blur', () => { tip.hidden = true; });
  });
}
