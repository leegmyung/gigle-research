/**
 * 팀 비교 그래프 계산 (views/compare.js · components/compare_chart.js) — Chartmetric 'Artist Comparison' 을 우리 기록으로.
 * 스트리밍 숫자가 없으니 신호(signals, 날짜 있음)를 주 단위로 쌓아 '누적 공연 수' 같은 지표를 만든다.
 * 다른 앱 모듈을 부르지 않는 순수 함수만 (node 검사: tests/js/compare_series.test.mjs).
 */

const DAY_MS = 86400000;
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const MAX_POINTS = 260;          // '전체' 기간이 길어도 점은 이 정도까지 (주 간격을 늘림)
const WEEK = 7;
const PALETTE_SLOTS = 7;         // 팀 색 7가지 (주황 = 앱 강조색이라 뺌), 8번째 팀부터 같은 색 + 점선

/** 시간에 따라 쌓는 지표. branches = 신호 갈래, venues = 처음 간 공연장만 셈 */
export const METRICS = Object.freeze([
  { id: 'gigs', label: '누적 공연 수', short: '공연', unit: '건', branches: ['공연'] },
  { id: 'venues', label: '공연한 공연장 수', short: '공연장', unit: '곳', branches: ['공연'], venues: true },
  { id: 'media', label: '매거진·큐레이션 소개 수', short: '소개', unit: '건', branches: ['큐레이션'] },
  { id: 'releases', label: '발매 수', short: '발매', unit: '건', branches: ['발매'] },
  { id: 'selections', label: '선정·지원 수', short: '선정', unit: '건', branches: ['선정·지원'] },
  { id: 'signals', label: '신호 전체 수', short: '신호', unit: '건', branches: null },
]);

export const PERIODS = Object.freeze([
  { id: '3m', label: '3개월', days: 91 },
  { id: '6m', label: '6개월', days: 182 },
  { id: '1y', label: '1년', days: 365 },
  { id: '2y', label: '2년', days: 730 },
  { id: '3y', label: '3년', days: 1095 },
  { id: 'all', label: '전체', days: null },
]);

/** 값 방식: 그대로 · 기간 첫날보다 늘어난 만큼 · 늘어난 비율 */
export const VALUE_MODES = Object.freeze([
  { id: 'raw', label: '123', title: '그대로 (쌓인 수)' },
  { id: 'delta', label: '+/-', title: '기간 첫날보다 늘어난 수' },
  { id: 'pct', label: '%', title: '기간 첫날보다 늘어난 비율' },
]);

/** x축 사건 표식 종류. release 는 사건 별점이 아니라 팀 첫 발매일에서 */
export const EVENT_TYPES = Object.freeze([
  { id: 'release', label: '첫 발매', kinds: [] },
  { id: 'selection', label: '선정·수상', kinds: ['selection', 'outcome'] },
  { id: 'stage', label: '큰 무대 첫 출연', kinds: ['big_venue_first', 'festival_first'] },
  { id: 'media', label: '매체 첫 소개', kinds: ['magazine'] },
  { id: 'seoul', label: '첫 서울 공연', kinds: ['first_seoul_gig'] },
  { id: 'mention', label: '첫 언급', kinds: ['first_mention'] },
]);
const DEFAULT_EVENTS = ['release', 'selection', 'stage', 'media', 'seoul'];

/** 산점도 지표 (기준일 한 시점). hi/lo = 네 구역 이름에 쓰는 말 */
export const SCATTER_METRICS = Object.freeze([
  { id: 'gigs1y', label: '최근 1년 공연 수', short: '공연', hi: ['많고', '많아요'], lo: ['적고', '적어요'] },
  { id: 'venues2y', label: '최근 2년 공연장 수', short: '공연장', hi: ['많고', '많아요'], lo: ['적고', '적어요'] },
  { id: 'media', label: '매거진·큐레이션 소개 수', short: '소개', hi: ['많고', '많아요'], lo: ['적고', '적어요'] },
  { id: 'signals90', label: '최근 3개월 신호 수', short: '요즘 신호', hi: ['많고', '많아요'], lo: ['적고', '적어요'] },
  { id: 'releases', label: '발매 수', short: '발매', hi: ['많고', '많아요'], lo: ['적고', '적어요'] },
  { id: 'score', label: '발굴 점수', short: '점수', hi: ['높고', '높아요'], lo: ['낮고', '낮아요'] },
  { id: 'fans', label: '멜론 팬 수', short: '팬', hi: ['많고', '많아요'], lo: ['적고', '적어요'] },
]);

export const DEFAULT_OPTS = Object.freeze({
  tab: 'compare', metric: 'gigs', period: '1y', mode: 'raw', events: DEFAULT_EVENTS, after: false,
  sy: 'gigs1y', sx: 'media', one: '', im: ['gigs', 'venues', 'media'],
});

const ids = list => list.map(x => x.id);
const pick = (v, list, dflt) => (ids(list).includes(v) ? v : dflt);

function isoDay(t) {
  return new Date(t).toISOString().slice(0, 10);
}

function dayMs(d) {
  const s = String(d || '').slice(0, 10);
  return DATE_RE.test(s) ? Date.parse(`${s}T00:00:00Z`) : NaN;
}

/** 같은 일이 여러 출처에 잡힌 것을 한 번만: 공연 = 날짜+공연장, 발매 = 날짜, 소개 = 날짜+매체, 선정 = 날짜+프로그램 */
function signalKey(s, date) {
  const b = s.branch || '';
  if (b === '공연') return `${b}|${date}|${s.venue || ''}`;
  if (b === '발매') return `${b}|${date}`;
  if (b === '큐레이션') return `${b}|${date}|${s.source || ''}`;
  return `${b}|${date}|${s.program || s.source || ''}`;
}

/**
 * 팀 타임라인 → 겹친 것 뺀 신호 [{ date, branch, venue }] (기준일까지, 날짜 오름차순). 원래 배열은 그대로.
 * @param {Array<{signal_date: string, branch: string, source?: string, program?: string, venue?: string}>} timeline
 * @param {string} asOf
 */
export function dedupeSignals(timeline, asOf) {
  const seen = new Set();
  const out = [];
  for (const s of timeline || []) {
    const date = String(s?.signal_date || '').slice(0, 10);
    if (!DATE_RE.test(date) || date > asOf) continue;
    const k = signalKey(s, date);
    if (seen.has(k)) continue;
    seen.add(k);
    out.push({ date, branch: s.branch || '', venue: s.venue || '' });
  }
  return out.sort((a, b) => a.date.localeCompare(b.date));
}

/** 지표 하나가 1씩 늘어난 날짜들 (오름차순) */
export function metricDates(signals, metricId) {
  const m = METRICS.find(x => x.id === metricId) || METRICS[0];
  const inBranch = s => !m.branches || m.branches.includes(s.branch);
  if (!m.venues) return signals.filter(inBranch).map(s => s.date);
  const first = new Map();
  for (const s of signals) {
    if (inBranch(s) && s.venue && !first.has(s.venue)) first.set(s.venue, s.date);
  }
  return [...first.values()].sort();
}

/**
 * 주 끝 날짜들 (오름차순, 마지막 = 기준일). '전체'는 earliest 부터, 점이 너무 많으면 간격을 2주·3주…로.
 * @param {string} asOf @param {string} periodId @param {string} [earliest]
 * @returns {string[]}
 */
export function weekGrid(asOf, periodId, earliest = '') {
  const end = dayMs(asOf);
  if (!Number.isFinite(end)) return [];
  const p = PERIODS.find(x => x.id === periodId) || PERIODS[2];
  let start = end - (p.days ?? 365) * DAY_MS;
  if (p.days === null) {
    const e = dayMs(earliest);
    if (Number.isFinite(e) && e < end) start = e;
  }
  const spanDays = Math.round((end - start) / DAY_MS);
  const step = Math.max(WEEK, Math.ceil(spanDays / MAX_POINTS / WEEK) * WEEK);
  const out = [];
  for (let t = end; t >= start - (step - 1) * DAY_MS && out.length <= MAX_POINTS; t -= step * DAY_MS) out.push(isoDay(t));
  if (out.length < 2) out.push(isoDay(end - step * DAY_MS));
  return out.reverse();
}

/** 주 끝마다 그날까지 쌓인 수 */
export function cumulativeAt(dates, weeks) {
  const sorted = [...(dates || [])].sort();
  const out = [];
  let i = 0;
  for (const w of weeks) {
    while (i < sorted.length && sorted[i] <= w) i += 1;
    out.push(i);
  }
  return out;
}

const round1 = v => Math.round(v * 10) / 10;

/**
 * 값 방식 적용 (새 배열). pct 는 첫날 값이 0이면 null(비율을 못 냄).
 * @param {number[]} values @param {'raw'|'delta'|'pct'} mode
 */
export function applyValueMode(values, mode) {
  const vs = values || [];
  const base = vs[0] ?? 0;
  if (mode === 'delta') return vs.map(v => v - base);
  if (mode === 'pct') return vs.map(v => (base > 0 ? round1(((v - base) / base) * 100) : null));
  return [...vs];
}

/** n번째 팀(0부터)의 색 칸·점선 — 색은 팀 순서를 따라감(순위 아님), 8번째부터 같은 색 + 점선 */
export function teamStyle(i) {
  return { slot: (i % PALETTE_SLOTS) + 1, dashed: i >= PALETTE_SLOTS };
}

/** 여러 팀의 가장 이른 신호 날짜 ('전체' 기간 시작) */
export function earliestDate(signalLists) {
  let min = '';
  for (const list of signalLists || []) {
    const d = list?.[0]?.date;
    if (d && (!min || d < min)) min = d;
  }
  return min;
}

/**
 * 팀마다 꺾은선 값.
 * @param {Array<{key: string, name: string, signals: object[]}>} teams
 * @param {{ metric: string, mode: string, weeks: string[] }} o
 * @returns {Array<{key: string, name: string, values: (number|null)[], raw: number[], slot: number, dashed: boolean}>}
 */
export function buildTeamSeries(teams, { metric, mode, weeks }) {
  return (teams || []).map((t, i) => {
    const raw = cumulativeAt(metricDates(t.signals || [], metric), weeks);
    return { key: t.key, name: t.name, raw, values: applyValueMode(raw, mode), ...teamStyle(i) };
  });
}

/** 한 팀의 여러 지표 (아티스트 인사이트) — 계열 = 지표 */
export function buildMetricSeries(team, { metrics, mode, weeks }) {
  return (metrics || []).map((id, i) => {
    const m = METRICS.find(x => x.id === id);
    if (!m) return null;
    const raw = cumulativeAt(metricDates(team?.signals || [], id), weeks);
    return { key: id, name: m.label, raw, values: applyValueMode(raw, mode), ...teamStyle(i) };
  }).filter(Boolean);
}

/**
 * x축 사건 표식. 같은 주에 걸린 사건은 한 표식으로 묶고, 표식마다 1부터 번호.
 * @param {Array<{key: string, name: string, events?: object[], firstRelease?: string}>} teams
 * @param {string[]} types EVENT_TYPES id
 * @param {string[]} weeks
 * @returns {Array<{n: number, index: number, items: Array<{teamKey: string, teamName: string, date: string, type: string, label: string, ev: object|null}>}>}
 */
export function eventMarkers(teams, types, weeks) {
  if (!weeks?.length) return [];
  const on = EVENT_TYPES.filter(t => (types || []).includes(t.id));
  if (!on.length) return [];
  const kindType = new Map();
  for (const t of on) for (const k of t.kinds) kindType.set(k, t);
  const first = weeks[0];
  const last = weeks[weeks.length - 1];
  const items = [];
  for (const team of teams || []) {
    const add = (date, type, label, ev) => {
      if (date >= first && date <= last) items.push({ teamKey: team.key, teamName: team.name, date, type, label, ev });
    };
    if (on.some(t => t.id === 'release')) {
      const fr = String(team.firstRelease || '').slice(0, 10);
      if (DATE_RE.test(fr)) add(fr, 'release', '첫 발매', null);
    }
    for (const ev of team.events || []) {
      const t = kindType.get(ev.kind);
      if (t) add(String(ev.date).slice(0, 10), t.id, ev.kind_label || t.label, ev);
    }
  }
  items.sort((a, b) => a.date.localeCompare(b.date) || a.teamName.localeCompare(b.teamName, 'ko'));
  const byIndex = new Map();
  for (const it of items) {
    const idx = weeks.findIndex(w => w >= it.date);
    if (idx < 0) continue;
    if (!byIndex.has(idx)) byIndex.set(idx, []);
    byIndex.get(idx).push(it);
  }
  return [...byIndex.entries()].sort((a, b) => a[0] - b[0]).map(([index, its], i) => ({ n: i + 1, index, items: its }));
}

/**
 * 산점도 한 축 값 (기준일 시점).
 * @param {{ signals: object[], score?: number|null, fans?: number|null }} team
 * @param {string} id SCATTER_METRICS id @param {string} asOf
 * @returns {number|null}
 */
export function scatterValue(team, id, asOf) {
  const end = dayMs(asOf);
  const since = days => isoDay(end - days * DAY_MS);
  const sig = team?.signals || [];
  const inside = (list, days) => list.filter(d => d > since(days) && d <= asOf).length;
  const num = v => (v === null || v === undefined || v === '' || !Number.isFinite(Number(v)) ? null : Number(v));
  switch (id) {
    case 'gigs1y': return inside(metricDates(sig, 'gigs'), 365);
    case 'venues2y': {
      const set = new Set(sig.filter(s => s.branch === '공연' && s.venue && s.date > since(730)).map(s => s.venue));
      return set.size;
    }
    case 'media': return metricDates(sig, 'media').length;
    case 'signals90': return inside(sig.map(s => s.date), 91);
    case 'releases': return metricDates(sig, 'releases').length;
    case 'score': return num(team?.score);
    case 'fans': return num(team?.fans);
    default: return null;
  }
}

function median(nums) {
  const s = [...nums].sort((a, b) => a - b);
  if (!s.length) return null;
  const h = Math.floor(s.length / 2);
  return s.length % 2 ? s[h] : (s[h - 1] + s[h]) / 2;
}

/**
 * 네 구역: 고른 팀들의 가운데값(중앙값)으로 나눔. 값이 없는 팀은 빠짐(missing).
 * @param {Array<{key: string, name: string, x: number|null, y: number|null}>} points
 * @param {string} xId @param {string} yId
 */
export function quadrants(points, xId, yId) {
  const ok = (points || []).filter(p => p.x !== null && p.y !== null);
  const xMid = median(ok.map(p => p.x));
  const yMid = median(ok.map(p => p.y));
  const names = quadrantNames(xId, yId);
  const placed = ok.map(p => {
    const q = `${p.y > yMid ? 'h' : 'l'}${p.x > xMid ? 'h' : 'l'}`;
    return { ...p, q, qName: names[q] };
  });
  return { xMid, yMid, names, points: placed, missing: (points || []).filter(p => p.x === null || p.y === null) };
}

/** 구역 이름 (세로 지표 먼저, 해요체): hh '공연 많고 소개도 많아요' · hl '공연 많고 소개는 적어요' … */
export function quadrantNames(xId, yId) {
  const x = SCATTER_METRICS.find(m => m.id === xId) || SCATTER_METRICS[2];
  const y = SCATTER_METRICS.find(m => m.id === yId) || SCATTER_METRICS[0];
  const line = (yHi, xHi) => `${y.short} ${(yHi ? y.hi : y.lo)[0]} ${x.short}${yHi === xHi ? '도' : '는'} ${(xHi ? x.hi : x.lo)[1]}`;
  return { hh: line(true, true), hl: line(true, false), lh: line(false, true), ll: line(false, false) };
}

/** 주소 ?m=&p=&v=&ev=&aft=&sx=&sy=&tab=&one=&im= → 고른 값 (모르는 값은 기본값) */
export function parseCompareOpts(qs) {
  const p = new URLSearchParams(String(qs || '').replace(/^\?/, ''));
  const list = (raw, allowed) => String(raw).split(',').filter(v => allowed.includes(v)).filter((v, i, a) => a.indexOf(v) === i);
  const evRaw = p.get('ev');
  const imRaw = p.get('im');
  const im = imRaw ? list(imRaw, ids(METRICS)) : [];
  return {
    tab: p.get('tab') === 'insight' ? 'insight' : 'compare',
    metric: pick(p.get('m'), METRICS, DEFAULT_OPTS.metric),
    period: pick(p.get('p'), PERIODS, DEFAULT_OPTS.period),
    mode: pick(p.get('v'), VALUE_MODES, DEFAULT_OPTS.mode),
    events: evRaw === null ? [...DEFAULT_EVENTS] : (evRaw === 'none' ? [] : list(evRaw, ids(EVENT_TYPES))),
    after: p.get('aft') === '1',
    sy: pick(p.get('sy'), SCATTER_METRICS, DEFAULT_OPTS.sy),
    sx: pick(p.get('sx'), SCATTER_METRICS, DEFAULT_OPTS.sx),
    one: String(p.get('one') || '').slice(0, 80),
    im: im.length ? im : [...DEFAULT_OPTS.im],
  };
}

/** 고른 값 → 주소 조각 (기본값은 안 적음, teams 는 compare_list.compareHash 가 따로) */
export function compareOptsQs(o) {
  const p = new URLSearchParams();
  const same = (a, b) => a.length === b.length && a.every((v, i) => v === b[i]);
  if (o.tab === 'insight') p.set('tab', 'insight');
  if (o.metric !== DEFAULT_OPTS.metric) p.set('m', o.metric);
  if (o.period !== DEFAULT_OPTS.period) p.set('p', o.period);
  if (o.mode !== DEFAULT_OPTS.mode) p.set('v', o.mode);
  const ev = EVENT_TYPES.map(t => t.id).filter(id => (o.events || []).includes(id));
  if (!same(ev, DEFAULT_EVENTS)) p.set('ev', ev.length ? ev.join(',') : 'none');
  if (o.after) p.set('aft', '1');
  if (o.sy !== DEFAULT_OPTS.sy) p.set('sy', o.sy);
  if (o.sx !== DEFAULT_OPTS.sx) p.set('sx', o.sx);
  if (o.tab === 'insight' && o.one) p.set('one', o.one);
  if (o.tab === 'insight' && !same(o.im || [], DEFAULT_OPTS.im)) p.set('im', (o.im || []).join(','));
  return p.toString().replace(/%2C/g, ',');
}

/** CSV 칸 — 따옴표 지키고, =+-@ 로 시작하면 엑셀이 식으로 읽지 않게 ' 를 붙임 */
export function csvCell(v) {
  let s = v === null || v === undefined ? '' : String(v);
  if (/^[=+\-@\t\r]/.test(s) && !/^-?\d+(\.\d+)?$/.test(s)) s = `'${s}`;
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

const csvRow = cells => cells.map(csvCell).join(',');

/** 꺾은선 그래프 값 그대로 CSV (첫 칸 날짜, 팀마다 한 칸) */
export function lineCsv(weeks, series) {
  const lines = [csvRow(['날짜', ...series.map(s => s.name)])];
  weeks.forEach((w, i) => lines.push(csvRow([w, ...series.map(s => s.values[i])])));
  return `${lines.join('\n')}\n`;
}

/** 산점도 값 CSV */
export function scatterCsv(q, xLabel, yLabel) {
  const lines = [csvRow(['팀', yLabel, xLabel, '구역'])];
  for (const p of q.points) lines.push(csvRow([p.name, p.y, p.x, p.qName]));
  for (const p of q.missing) lines.push(csvRow([p.name, p.y, p.x, '값 없음']));
  return `${lines.join('\n')}\n`;
}

/**
 * 축 눈금 (0 포함, 4~6칸 안팎의 깔끔한 값).
 * @returns {{ min: number, max: number, ticks: number[] }}
 */
export function niceTicks(lo, hi, target = 5) {
  let a = Math.min(0, Number.isFinite(lo) ? lo : 0);
  let b = Math.max(0, Number.isFinite(hi) ? hi : 0);
  if (a === b) b = a + 1;
  const raw = (b - a) / target;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map(f => f * mag).find(s => s >= raw) || 10 * mag;
  a = Math.floor(a / step) * step;
  b = Math.ceil(b / step) * step;
  const ticks = [];
  for (let v = a; v <= b + step / 2; v += step) ticks.push(Number(v.toFixed(6)));
  return { min: a, max: b, ticks };
}
