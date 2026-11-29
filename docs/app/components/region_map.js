/**
 * 시·도 지도 (#/cities 첫 화면 · #/city/<이름>) — 단순한 면 지도(위성 아님) + 색 농도 + 숫자 라벨 + 말풍선.
 * 시·도를 누르면 그 지역으로 확대되며 공연장 좌표를 열점(번진 원)과 점으로 보여 주고, 점을 누르면 #/venue/<이름>.
 * 경계: docs/app/data/kr_sido.json (Natural Earth, 퍼블릭 도메인 — scripts/build_kr_map.py 로 만듦).
 * 라이브러리 없이 SVG 로 그린다(위도 36도 기준 등장방형 투영 — 한국 정도 넓이에서는 충분히 반듯하다).
 * 다른 앱 모듈을 부르지 않는다(node 로 순수 함수 검사: tests/js/region_map.test.mjs).
 */

import { escapeHtml as esc } from '../util.js';
import {
  METRICS, biggestRing, colorLevel, fitViewBox, fmt, hasNum, levelFloor, pointInRings, project, r1, ringsPath, zoomBbox,
} from './map_geo.js';
import {
  SIGUNGU_SOURCE, aggregateByDistrict, assignDistricts, assignSubs, districtLabelsHtml, districtPathsSvg, districtTipHtml, districtZoomBbox,
} from './district_layer.js';

export { METRICS, colorLevel, fitViewBox, pointInRings, project, ringsPath, zoomBbox };

/** 공연장 목록의 도시 → 시·도 짧은 이름. 없는 도시는 좌표로 찾는다(sidoOfVenue). */
export const CITY_TO_SIDO = Object.freeze({
  서울: '서울', 부산: '부산', 대구: '대구', 인천: '인천', 광주: '광주', 대전: '대전', 울산: '울산', 세종: '세종',
  수원: '경기', 안양: '경기', 성남: '경기', 고양: '경기', 부천: '경기', 용인: '경기', 파주: '경기', 의정부: '경기',
  안산: '경기', 화성: '경기', 남양주: '경기', 평택: '경기', 김포: '경기', 광명: '경기', 시흥: '경기', 하남: '경기',
  춘천: '강원', 원주: '강원', 강릉: '강원', 속초: '강원',
  청주: '충북', 충주: '충북', 천안: '충남', 아산: '충남', 공주: '충남',
  전주: '전북', 군산: '전북', 익산: '전북', 목포: '전남', 여수: '전남', 순천: '전남', 광양: '전남', 구례: '전남', 나주: '전남',
  포항: '경북', 경주: '경북', 안동: '경북', 구미: '경북',
  창원: '경남', 진주: '경남', 거제: '경남', 김해: '경남', 통영: '경남', 양산: '경남',
  제주: '제주', 서귀포: '제주',
});

const ZOOM_MS = 450;
const DOT_PX = [4, 9]; // 점 반지름(화면 px) 최소·최대 — 최근 12개월 공연 밤으로 키운다
const HEAT_PX = 28;
const BLUR_PX = 11;
const TOP_VENUES = 8;
const MAX_STAGE_VH = 72; // 지도 높이 상한(화면 높이 %) — 폭으로 막아야 SVG 비율과 겹친 라벨 위치가 어긋나지 않는다
/** 좁은 광역시 라벨은 바다·빈 곳으로 빼고 이음선을 긋는다 [경도, 위도] */
const LABEL_AT = Object.freeze({
  서울: [127.05, 38.05], 인천: [125.95, 37.62], 세종: [126.85, 36.82], 대전: [127.62, 36.18],
  광주: [126.55, 35.38], 대구: [128.93, 35.95], 울산: [129.72, 35.62], 부산: [129.3, 34.98],
});
/** 이음선 없이 자리만 옮기는 라벨(가운데가 다른 라벨과 겹치는 도) [경도, 위도] */
const LABEL_POS = Object.freeze({ 경기: [127.48, 37.62], 충남: [126.72, 36.4], 경북: [128.75, 36.5] });

const pathCache = new WeakMap();
/** 시·도 경계 경로 [{ name, full, d }] — 같은 자료(geo)면 한 번만 계산 */
export function boundaryPaths(geo) {
  if (!geo?.regions) return [];
  if (!pathCache.has(geo)) pathCache.set(geo, geo.regions.map(r => ({ name: r.name, full: r.full, d: ringsPath(r.rings) })));
  return pathCache.get(geo);
}

/**
 * 다른 지도(같은 위도 36도 등장방형, 축척·자리만 다름)의 좌표 함수 toXY(경도, 위도) → [x, y] 에
 * 이 모듈 좌표(project)를 맞추는 SVG matrix(a, 0, 0, d, e, f). 경계 경로를 다시 계산하지 않고 transform 으로 깐다.
 */
export function alignMatrix(toXY) {
  const [p1x, p1y] = project(126, 37);
  const [p2x, p2y] = project(129, 35);
  const [q1x, q1y] = toXY(126, 37);
  const [q2x, q2y] = toXY(129, 35);
  const a = (q2x - q1x) / (p2x - p1x);
  const d = (q2y - q1y) / (p2y - p1y);
  return [a, 0, 0, d, q1x - a * p1x, q1y - d * p1y];
}

/** 도시 이름 → 시·도 짧은 이름 (끝의 '시'·'군'은 떼고도 찾는다). 모르면 null */
export function sidoOfCity(city) {
  const name = String(city || '').trim();
  if (!name) return null;
  return CITY_TO_SIDO[name] || CITY_TO_SIDO[name.replace(/(시|군)$/, '')] || null;
}

/** 공연장 → 시·도: 도시 이름이 먼저, 모르면 좌표로 */
export function sidoOfVenue(v, geo) {
  const byCity = sidoOfCity(v?.city);
  if (byCity) return byCity;
  if (!hasNum(v?.lat) || !hasNum(v?.lon)) return null;
  const hit = (geo?.regions || []).find(r => pointInRings(Number(v.lon), Number(v.lat), r.rings));
  return hit ? hit.name : null;
}

/** 기준 날짜가 든 달부터 뒤로 n달 합 */
export function sumRecentMonths(monthly, asOf, n = 12) {
  const [y, m] = String(asOf).split('-').map(Number);
  let s = 0;
  for (let i = 0; i < n; i += 1) {
    const ym = new Date(Date.UTC(y, m - 1 - i, 1)).toISOString().slice(0, 7);
    s += Number(monthly?.[ym]) || 0;
  }
  return s;
}

/** city_profiles.cities → 시·도별 { venues, nights(최근 12개월), teams(최근 1년), cities } + 시·도를 모르는 도시 */
export function aggregateBySido(cities, asOf) {
  const bySido = {};
  const unknown = [];
  for (const [name, c] of Object.entries(cities || {})) {
    const sido = sidoOfCity(name);
    if (!sido) {
      unknown.push(name);
      continue;
    }
    const cur = bySido[sido] || { venues: 0, nights: 0, teams: 0, base_cands: 0, cities: [] };
    bySido[sido] = {
      venues: cur.venues + (Number(c.venues_with_gigs) || 0),
      nights: cur.nights + sumRecentMonths(c.monthly, asOf, 12),
      teams: cur.teams + (Number(c.teams_1y) || 0),
      base_cands: cur.base_cands + (Number(c.base_candidates) || 0),   // 이 지역 기반 후보 (표에만, 색에는 안 씀)
      cities: [...cur.cities, name],
    };
  }
  return { bySido, unknown };
}

/**
 * 공연장 프로필(venue_profiles.venues) → 시·도 합계 { bySido, unknown } — 지도 '인디/전체' 단추용.
 * scene 을 주면 그 공연장만(indie = 인디 공연이 있었던 곳). 공연장 수 = 공연 기록 있는 곳, 공연 날짜 = 최근 12개월.
 * 팀 수는 공연장별로 더하면 겹치므로 teamsBySido(도시 프로필 합계)의 값을 그대로 쓴다.
 * @param {Record<string, {city?: string, scene?: string, monthly?: Record<string, number>}>} venues
 * @param {string} asOf
 * @param {{scene?: string, teamsBySido?: Record<string, {teams?: number}>}} [opts]
 */
export function aggregateVenuesBySido(venues, asOf, { scene = '', teamsBySido = {} } = {}) {
  const bySido = {};
  const unknown = [];
  for (const [name, v] of Object.entries(venues || {})) {
    if (scene && v.scene !== scene) continue;
    const sido = sidoOfCity(v.city || '');
    if (!sido) {
      unknown.push(name);
      continue;
    }
    const cur = bySido[sido] || { venues: 0, nights: 0, teams: Number(teamsBySido?.[sido]?.teams) || 0,
      base_cands: Number(teamsBySido?.[sido]?.base_cands) || 0, cities: [] };
    bySido[sido] = {
      ...cur,
      venues: cur.venues + 1,
      nights: cur.nights + sumRecentMonths(v.monthly, asOf, 12),
      cities: cur.cities.includes(v.city) ? cur.cities : [...cur.cities, v.city],
    };
  }
  return { bySido, unknown };
}

/** 시·도 안에 있고 좌표가 있는 공연장('@계정'은 공연장이 아니라 뺀다) */
export function venuesInSido(venues, sido, geo) {
  return (venues || []).filter(v => !String(v.name || '').startsWith('@')
    && hasNum(v.lat) && hasNum(v.lon) && sidoOfVenue(v, geo) === sido);
}

function unionBbox(regions) {
  return regions.reduce((b, r) => [Math.min(b[0], r.bbox[0]), Math.min(b[1], r.bbox[1]),
    Math.max(b[2], r.bbox[2]), Math.max(b[3], r.bbox[3])], [180, 90, -180, -90]);
}

function nationViewBox(geo) {
  const b = unionBbox(geo.regions);
  const [x0, y0] = project(b[0], b[3]);
  const [x1, y1] = project(b[2], b[1]);
  const pad = 8;
  return [x0 - pad, y0 - pad, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad];
}

/** 가장 큰 고리의 무게중심 [경도, 위도] */
function ringCentroid(ring) {
  let a = 0;
  let cx = 0;
  let cy = 0;
  for (let i = 0; i < ring.length - 1; i += 1) {
    const [x1, y1] = ring[i];
    const [x2, y2] = ring[i + 1];
    const f = x1 * y2 - x2 * y1;
    a += f;
    cx += (x1 + x2) * f;
    cy += (y1 + y2) * f;
  }
  return a ? [cx / (3 * a), cy / (3 * a)] : ring[0];
}

function anchorOf(region) {
  return ringCentroid(biggestRing(region));
}

const metricValue = (bySido, sido, metric) => Number(bySido?.[sido]?.[metric]) || 0;
const maxOf = (bySido, metric) => Math.max(0, ...Object.values(bySido || {}).map(s => Number(s[metric]) || 0));

/** 지표 이름·단위 — compact(팀 공연 탭 작은 지도)면 그 이름·단위 */
const metricLabel = (metric, compact) => (compact ? compact.label : METRICS[metric].label);
const metricUnit = (metric, compact) => (compact ? compact.unit : METRICS[metric].unit);

function regionAria(region, bySido, metric, compact = null) {
  const v = metricValue(bySido, region.name, metric);
  return `${region.full} ${metricLabel(metric, compact)} ${fmt(v)}${metricUnit(metric, compact)} — 눌러서 확대`;
}

function labelsHtml(geo, bySido, metric, vb, hideZero = false) {
  const max = maxOf(bySido, metric);
  const pct = ([x, y]) => [((x - vb[0]) / vb[2]) * 100, ((y - vb[1]) / vb[3]) * 100];
  return geo.regions.filter(r => !hideZero || metricValue(bySido, r.name, metric) > 0).map(r => {
    const at = LABEL_AT[r.name] || LABEL_POS[r.name] || anchorOf(r);
    const [lx, ly] = pct(project(...at));
    const v = metricValue(bySido, r.name, metric);
    const out = Boolean(LABEL_AT[r.name]);
    const dark = !out && colorLevel(v, max) >= 4;
    return `<button type="button" class="rm-label${out ? ' is-out' : ''}${dark ? ' on-dark' : ''}${v ? '' : ' is-zero'}" data-sido="${esc(r.name)}"
      style="left:${r1(lx)}%;top:${r1(ly)}%" tabindex="-1" aria-hidden="true"><span class="rm-label-name">${esc(r.name)}</span><span class="rm-label-num" data-num>${v ? fmt(v) : '—'}</span></button>`;
  }).join('');
}

const MARK_R = 2.6; // 독도 같은 아주 작은 섬 표시 점 반지름(단위)
const MARK_LABEL_DY = 2.4; // 점 아래 라벨 자리(%)

/** 너무 작아 면으로는 안 보이는 섬(독도) — 그 시·도 색 점 */
function marksSvg(geo, bySido, metric) {
  const max = maxOf(bySido, metric);
  return (geo.marks || []).map(m => {
    const [x, y] = project(m.lon, m.lat);
    return `<circle class="rm-mark lv-${colorLevel(metricValue(bySido, m.sido, metric), max)}" data-sido="${esc(m.sido)}" data-mark="${esc(m.name)}" cx="${r1(x)}" cy="${r1(y)}" r="${MARK_R}"/>`;
  }).join('');
}

function markLabelsHtml(geo, vb) {
  return (geo.marks || []).map(m => {
    const [x, y] = project(m.lon, m.lat);
    const left = ((x - vb[0]) / vb[2]) * 100;
    const top = ((y - vb[1]) / vb[3]) * 100 + MARK_LABEL_DY;
    return `<span class="rm-mark-label" style="left:${r1(left)}%;top:${r1(top)}%" aria-hidden="true">${esc(m.name)}</span>`;
  }).join('');
}

/** 좁은 광역시 라벨 이음선 — keep(시·도 이름)을 주면 그 시·도만 (작은 지도: 숫자 있는 곳만) */
function leadersSvg(geo, keep = null) {
  return geo.regions.filter(r => LABEL_AT[r.name] && (!keep || keep(r.name))).map(r => {
    const [x1, y1] = project(...anchorOf(r));
    const [x2, y2] = project(...LABEL_AT[r.name]);
    return `<line class="rm-leader" x1="${r1(x1)}" y1="${r1(y1)}" x2="${r1(x2)}" y2="${r1(y2)}"/><circle class="rm-anchor" cx="${r1(x1)}" cy="${r1(y1)}" r="1.6"/>`;
  }).join('');
}

function legendHtml(bySido, metric, compact = null) {
  const max = maxOf(bySido, metric);
  const item = (l, txt) => `<span class="rm-legend-item"><span class="rm-swatch lv-${l}"></span><span class="rm-legend-num">${txt}</span></span>`;
  // 값이 작으면(최댓값 9 등) 두 단계의 시작 숫자가 같아진다 — 같은 시작 숫자는 한 번만(뒤 단계 = 더 진한 색을 남김)
  const floors = [1, 2, 3, 4, 5].map(l => levelFloor(l, max));
  const steps = [1, 2, 3, 4, 5].filter((l, i) => l === 5 || floors[i] !== floors[i + 1])
    .map(l => item(l, `${fmt(floors[l - 1])}${l === 5 ? '' : '~'}`));
  return `<span class="rm-legend-lbl">${esc(metricLabel(metric, compact))}</span>${item(0, '0')}${steps.join('')}`;
}

const COMPACT_DOT_LEGEND = '<span class="rm-legend-item"><span class="rm-legend-dot"></span>점 = 이 팀이 선 공연장(클수록 공연 많음)</span>';

const ZOOM_DOT_LEGEND = '<span class="rm-legend-item"><span class="rm-legend-dot"></span>점 = 인디 공연장</span>'
  + '<span class="rm-legend-item"><span class="rm-legend-dot is-main"></span>회색 = 대형·공공</span>';

const ZOOM_LEGEND = '<span class="rm-legend-item"><span class="rm-legend-dot"></span>점 = 인디 공연장(클수록 최근 12개월 공연 많음)</span>'
  + '<span class="rm-legend-item"><span class="rm-legend-dot is-main"></span>회색 = 대형·공공 공연장(인디 공연 흔적 없음)</span>'
  + '<span class="rm-legend-item"><span class="rm-legend-heat"></span>번진 색 = 공연장이 몰린 곳</span>';

/**
 * 확대 지도 점 class — 크기는 최근 12개월 공연 밤(drawVenues), 색은 venue_profiles.scene:
 * indie(인디 공연이 있었던 곳) = 주인공 색, mainstream(그런 흔적 없는 대형·공공) = 회색. scene 칸이 없으면 예전처럼.
 * highlightCity(도시 페이지)는 그 도시 점 진하게(is-here), 나머지 흐리게(is-other).
 */
export function dotClass(v, highlightCity) {
  const here = highlightCity ? (v.city === highlightCity ? ' is-here' : ' is-other') : '';
  return `rm-dot${here}${v.scene === 'mainstream' ? ' is-main' : ''}`;
}

function metricButtons(metric) {
  return Object.entries(METRICS).map(([k, m]) => `<button type="button" class="rm-seg" data-map-metric="${k}" aria-pressed="${k === metric}" title="${esc(m.desc)}">${esc(m.label)}</button>`).join('');
}

/**
 * 지도 HTML (처음 그리기 — 전국).
 * compact = { label, unit } 이면 작은 지도(팀 공연 탭): 지표 단추 없음 · 값 있는 시·도만 숫자 · 범례·말풍선은 그 이름.
 */
export function regionMapHtml({ geo, bySido, metric = 'venues', uid = 'rm', compact = null }) {
  const vb = nationViewBox(geo);
  const max = maxOf(bySido, metric);
  const paths = geo.regions.map(r => `<path class="rm-region lv-${colorLevel(metricValue(bySido, r.name, metric), max)}" data-sido="${esc(r.name)}" id="${esc(`${uid}-s-${r.code || r.name}`)}"
    role="button" tabindex="0" aria-label="${esc(regionAria(r, bySido, metric, compact))}" d="${ringsPath(r.rings)}"/>`).join('');
  return `<div class="rm${compact ? ' is-compact' : ''}" data-region-map${compact ? ' data-compact' : ''}>
    <div class="rm-bar">
      ${compact ? '<span></span>' : `<div class="rm-segs" role="group" aria-label="색으로 볼 숫자">${metricButtons(metric)}</div>`}
      <button type="button" class="btn btn-sm rm-back" data-map-back hidden>← 전국으로</button>
    </div>
    <p class="rm-crumb small muted" data-map-crumb aria-live="polite">${compact ? '시·도를 누르면 확대' : '전국 · 시·도를 누르면 확대돼 시·군·구와 공연장이 보입니다'}</p>
    <div class="rm-stage" data-map-stage style="max-width:calc(${MAX_STAGE_VH}vh * ${(vb[2] / vb[3]).toFixed(3)})">
      <svg class="rm-svg" viewBox="${vb.map(r1).join(' ')}" role="group" aria-label="시·도별 ${esc(metricLabel(metric, compact))} 지도">
        <defs><filter id="${uid}-blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur data-map-blur stdDeviation="4"/></filter></defs>
        <g class="rm-regions">${paths}</g>
        <g class="rm-districts" data-map-districts></g>
        <g class="rm-leaders">${leadersSvg(geo, compact ? name => metricValue(bySido, name, metric) > 0 : null)}</g>
        <g class="rm-marks" data-map-marks>${marksSvg(geo, bySido, metric)}</g>
        <g class="rm-hover" data-map-hover aria-hidden="true"></g>
        <g class="rm-heat" data-map-heat filter="url(#${uid}-blur)"></g>
        <g class="rm-dots" data-map-dots></g>
      </svg>
      <div class="rm-labels" data-map-labels>${labelsHtml(geo, bySido, metric, vb, Boolean(compact))}${compact ? '' : markLabelsHtml(geo, vb)}</div>
      ${compact ? '' : '<div class="rm-labels rm-dlabels" data-map-dlabels hidden></div>'}
      <div class="rm-tip" data-map-tip role="tooltip" hidden></div>
    </div>
    <div class="rm-legend small" data-map-legend>${legendHtml(bySido, metric, compact)}${compact ? COMPACT_DOT_LEGEND : ''}</div>
    ${compact ? '' : `<div class="rm-venues" data-map-venues hidden></div>
    <p class="rm-source small muted">시·도 경계: Natural Earth(퍼블릭 도메인) · ${esc(SIGUNGU_SOURCE)} · 공연장 점 = 좌표가 있는 곳만 · 점 크기 = 최근 12개월 공연 밤</p>`}
  </div>`;
}

/** '이 지역 기반 후보' 칸 — 지방은 발굴 '지방 씬'(도시가 하나면 그 도시 칩까지)으로 가는 링크, 서울은 숫자만 */
function baseCandsCell(sido, s) {
  if (!s?.base_cands) return '<span class="muted">—</span>';
  if (sido === '서울') return fmt(s.base_cands);
  const city = s.cities?.length === 1 ? `&hcity=${encodeURIComponent(s.cities[0])}` : '';
  return `<a href="#/discover?region=non_seoul${city}" class="rm-cand-link" title="발굴 '지방 씬'에서 보기">${fmt(s.base_cands)}</a>`;
}

/** 시·도 표 (지도 옆) — 고른 숫자 큰 순, 줄을 누르면 지도가 확대된다 */
export function sidoTableHtml({ geo, bySido, metric = 'venues' }) {
  const rows = geo.regions
    .map(r => ({ r, s: bySido[r.name] }))
    .sort((a, b) => metricValue(bySido, b.r.name, metric) - metricValue(bySido, a.r.name, metric)
      || a.r.name.localeCompare(b.r.name, 'ko'));
  const cell = (s, k) => (s?.[k] ? fmt(s[k]) : '<span class="muted">—</span>');
  return `<table class="rm-table">
    <caption class="small muted">시·도별 · ${esc(METRICS[metric].label)} 큰 순 · 줄을 누르면 지도에서 확대</caption>
    <thead><tr><th scope="col">시·도</th>${Object.entries(METRICS).map(([k, m]) => `<th scope="col" class="num${k === metric ? ' is-on' : ''}">${esc(m.label)}</th>`).join('')}<th scope="col" class="num" title="지금 후보 300팀 중 이 지역에 활동 기반이 있는 팀(지방 = 지방 기반, 서울 = 서울 기반)">이 지역 기반 후보</th></tr></thead>
    <tbody>${rows.map(({ r, s }) => `<tr>
      <th scope="row"><button type="button" class="rm-row-btn" data-sido-row="${esc(r.name)}">${esc(r.name)}</button>${s?.cities?.length && s.cities.join() !== r.name ? `<span class="small muted rm-row-cities">${esc(s.cities.join('·'))}</span>` : ''}</th>
      ${Object.keys(METRICS).map(k => `<td class="num mono${k === metric ? ' is-on' : ''}">${cell(s, k)}</td>`).join('')}<td class="num mono">${baseCandsCell(r.name, s)}</td></tr>`).join('')}</tbody>
  </table>`;
}

const prefersReduced = () => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
let mountSeq = 0;

function venueTipHtml(v) {
  const n = Number(v.nights12) || 0;
  const scene = v.scene === 'mainstream' ? ' · 대형·공공' : (v.scene === 'indie' ? ' · 인디' : '');
  return `<strong>${esc(v.name)}</strong><span>${esc(v.city || '도시 모름')}${v.tier ? ` · 체급 ${esc(v.tier)}` : ''}${scene}</span><span>최근 12개월 공연 ${fmt(n)}일</span><span class="muted">눌러서 공연장 페이지로</span>`;
}

function regionTipHtml(region, bySido, compact = null) {
  const s = bySido[region.name];
  if (compact) {
    return `<strong>${esc(region.full)}</strong><span>${esc(compact.label)} <strong>${fmt(s?.nights || 0)}</strong>${esc(compact.unit)}</span>${s?.cities?.length ? `<span class="muted">도시: ${esc(s.cities.join('·'))}</span>` : ''}`;
  }
  const lines = Object.entries(METRICS).map(([k, m]) => `<span>${esc(m.label)} <strong>${fmt(s?.[k] || 0)}</strong>${m.unit}</span>`);
  return `<strong>${esc(region.full)}</strong>${lines.join('')}${s?.cities?.length ? `<span class="muted">도시: ${esc(s.cities.join('·'))}</span>` : '<span class="muted">우리 공연 기록 없음</span>'}`;
}

const MIN_DISTRICT_W = 5; // 구 확대 최소 폭(단위 ≈ 0.06°) — 서울 작은 구(중구)도 지도를 꽉 채우지 않게

/**
 * 지도를 붙이고 누르기·확대·말풍선을 단다. 2단계 확대: 전국 → 시·도(그 안의 시·군·구 경계·색) → 시·군·구.
 * @param {HTMLElement} host
 * @param {{ geo: object, bySido: object, venues: Array<object>, metric?: string, initial?: string|null,
 *   initialDistrict?: string|null, initialSub?: string|null, highlightCity?: string|null, onMetric?: (m: string) => void,
 *   onZoom?: (sido: string|null) => void, onSelect?: (sel: {sido: string|null, district: string|null, sg: object|null,
 *   byVenue: Map<string,string>|null}) => void, loadDistricts?: (code: string) => Promise<object|null> }} opts
 *   venues: [{ name, city, lat, lon, tier, nights12, teams1y, scene }]
 *   loadDistricts 를 주면 시·도를 누를 때 시·군·구 경계(components/district_layer.js)를 받아 깐다(작은 지도는 안 줌).
 */
export function mountRegionMap(host, opts) {
  const { geo, bySido, venues = [], highlightCity = null, onMetric, onZoom, onSelect, loadDistricts, compact = null } = opts;
  const uid = `rm${(mountSeq += 1)}`;
  const st = {
    metric: METRICS[opts.metric] ? opts.metric : 'venues', sido: null, district: null, raf: 0,
    sg: null, byVenue: null, agg: null, sub: null, bySub: null, subAgg: null, target: null,
    pending: opts.initialDistrict || null, pendingSub: opts.initialSub || null,
  };
  host.innerHTML = regionMapHtml({ geo, bySido, metric: st.metric, uid, compact });
  const q = sel => host.querySelector(sel);
  const svg = q('.rm-svg');
  const stage = q('[data-map-stage]');
  const tip = q('[data-map-tip]');
  const hoverG = q('[data-map-hover]');
  const dlabels = q('[data-map-dlabels]');
  const nationVb = nationViewBox(geo);
  st.vb = nationVb;
  const aspect = nationVb[2] / nationVb[3];
  const byName = new Map(geo.regions.map(r => [r.name, r]));
  const venueByName = new Map(venues.map(v => [v.name, v]));

  const setVb = vb => {
    st.vb = vb;
    svg.setAttribute('viewBox', vb.map(n => n.toFixed(2)).join(' '));
  };
  const animateTo = (target, done) => {
    cancelAnimationFrame(st.raf);
    st.target = target;
    const from = st.vb;
    const dur = prefersReduced() ? 0 : ZOOM_MS;
    const t0 = performance.now();
    const step = now => {
      const k = dur ? Math.min(1, (now - t0) / dur) : 1;
      const e = 1 - (1 - k) ** 3;
      setVb(from.map((v, i) => v + (target[i] - v) * e));
      if (k < 1) st.raf = requestAnimationFrame(step);
      else if (done) done();
    };
    st.raf = requestAnimationFrame(step);
  };

  /** 지금 시·도 안 점: 시·군·구 경계가 있으면 그 다각형 안, 없으면 도시 이름 기준 */
  const sidoVenues = sido => (st.sg ? venues.filter(v => st.byVenue.has(v.name) && !String(v.name || '').startsWith('@'))
    : venuesInSido(venues, sido, geo));
  const districtVenues = full => venues.filter(v => st.byVenue?.get(v.name) === full);
  const subVenues = full => venues.filter(v => st.bySub?.get(v.name) === full);
  const subsOf = full => (full && st.sg?.districts.find(x => x.full === full)?.subs) || null;
  /** 점이 지금 고른 범위(일반구 > 시·군·구) 밖이면 true */
  const outOfScope = v => (st.sub ? st.bySub?.get(v.name) !== st.sub : Boolean(st.district) && st.byVenue?.get(v.name) !== st.district);

  const drawVenues = (sido, targetVb) => {
    const upp = targetVb[2] / Math.max(200, svg.clientWidth || 600); // 화면 1px = 몇 단위
    // 작은 지도(compact)는 전국에서도 이 팀 공연장 점을 그린다
    const list = sido ? sidoVenues(sido)
      : (compact ? venues.filter(v => Number.isFinite(Number(v.lat)) && Number.isFinite(Number(v.lon))) : []);
    const maxN = Math.max(1, ...list.map(v => Number(v.nights12) || 0));
    const sorted = [...list].sort((a, b) => (Number(a.nights12) || 0) - (Number(b.nights12) || 0));
    q('[data-map-blur]').setAttribute('stdDeviation', (BLUR_PX * upp).toFixed(3));
    // 번진 색 = 인디 공연장이 몰린 곳 — 시·군·구 색이 깔리면(st.sg) 그 색이 대신 말해 주니 뺀다
    q('[data-map-heat]').innerHTML = st.sg ? '' : sorted.filter(v => v.scene !== 'mainstream').map(v => {
      const [x, y] = project(Number(v.lon), Number(v.lat));
      const w = Math.sqrt((Number(v.nights12) || 0) / maxN);
      return `<circle cx="${x.toFixed(2)}" cy="${y.toFixed(2)}" r="${(HEAT_PX * upp * (0.6 + 0.6 * w)).toFixed(3)}" fill-opacity="${(0.18 + 0.5 * w).toFixed(2)}"/>`;
    }).join('');
    q('[data-map-dots]').innerHTML = sorted.map(v => {
      const [x, y] = project(Number(v.lon), Number(v.lat));
      const w = Math.sqrt((Number(v.nights12) || 0) / maxN);
      const r = (DOT_PX[0] + (DOT_PX[1] - DOT_PX[0]) * w) * upp;
      const off = outOfScope(v) ? ' is-out' : '';
      return `<a href="#/venue/${encodeURIComponent(v.name)}" class="rm-dot-link${off}" data-venue="${esc(v.name)}" aria-label="${esc(`${v.name} — 최근 12개월 공연 ${fmt(v.nights12)}일${v.scene === 'mainstream' ? ' · 대형·공공' : ''}`)}"><circle class="${dotClass(v, highlightCity)}" cx="${x.toFixed(2)}" cy="${y.toFixed(2)}" r="${r.toFixed(3)}"/></a>`;
    }).join('');
    return list;
  };

  const venueListHtml = (sido, list, total) => {
    const top = [...list].sort((a, b) => (Number(b.nights12) || 0) - (Number(a.nights12) || 0)).slice(0, TOP_VENUES);
    if (!top.length) return `<p class="small muted">${esc(sido)}에는 좌표가 있는 공연장이 아직 없습니다.</p>`;
    return `<p class="small muted rm-venues-head">${esc(sido)} 공연장 · 최근 12개월 공연 많은 순${total > list.length ? ` · 지도엔 좌표 있는 ${fmt(list.length)}곳(전체 ${fmt(total)}곳)` : ''}</p>
      <ol class="rm-venue-list">${top.map(v => `<li><a class="inline-venue-link" href="#/venue/${encodeURIComponent(v.name)}">${esc(v.name)}</a> <span class="small muted">${fmt(v.nights12)}일</span></li>`).join('')}</ol>`;
  };

  const regionTarget = region => fitViewBox(zoomBbox(region, sidoVenues(region.name)), aspect, 0.06);
  /** 확대 범례: 일반구가 깔렸으면 그 구들 눈금, 아니면 시·군·구 눈금 */
  const zoomLegend = () => {
    if (!st.sg) return ZOOM_LEGEND;
    return `${legendHtml(subsOf(st.district) ? st.subAgg : st.agg, st.metric)}${ZOOM_DOT_LEGEND}`;
  };

  const renderDistricts = () => {
    const g = q('[data-map-districts]');
    const subs = subsOf(st.district);
    g.innerHTML = st.sg ? districtPathsSvg(st.sg, st.agg, st.metric, { uid, selected: st.district })
      + (subs ? districtPathsSvg({ districts: subs }, st.subAgg, st.metric, { uid, selected: st.sub, attr: 'sub', idTag: 'u' }) : '') : '';
    svg.classList.toggle('has-districts', Boolean(st.sg));
    svg.classList.toggle('is-district', Boolean(st.district));
    svg.classList.toggle('has-subs', Boolean(subs));
  };
  const renderDLabels = vb => {
    if (!dlabels) return;
    const subs = subsOf(st.district);
    const w = stage.clientWidth || 800;
    dlabels.innerHTML = !st.sg ? '' : (subs
      ? districtLabelsHtml({ districts: subs }, st.subAgg, st.metric, vb, { stageWidth: w, selected: st.sub })
      : districtLabelsHtml(st.sg, st.agg, st.metric, vb, { stageWidth: w, selected: st.district }));
    dlabels.hidden = !st.sg;
  };
  const notify = () => {
    if (onSelect) onSelect({ sido: st.sido, district: st.district, sub: st.sub, sg: st.sg, byVenue: st.byVenue, bySub: st.bySub });
  };
  const setHover = el => {
    if (!hoverG) return;
    const id = el?.id || '';
    if (hoverG.dataset.on === id) return;
    hoverG.dataset.on = id;
    // <use> 는 원래 면의 색(fill)까지 따라와 덮어 버려서, 같은 모양(d)만 베낀 테두리 한 겹을 그린다
    hoverG.innerHTML = id ? `<path class="rm-hover-path" d="${esc(el.getAttribute('d') || '')}"/>` : '';
  };

  const crumbText = (region, list) => {
    const base = `${compact ? '' : '전국 › '}${region.full}`;
    if (st.sub) return `${base} › ${st.district} › ${st.sub} · 점 ${fmt(list.length)}곳 — 점을 누르면 공연장 페이지로`;
    if (st.district) return `${base} › ${st.district} · 점 ${fmt(list.length)}곳 — ${subsOf(st.district) ? '구를 누르면 더 확대, ' : ''}점을 누르면 공연장 페이지로`;
    return `${base} · 점 ${fmt(list.length)}곳 — ${st.sg ? '구역을 누르면 더 확대, ' : ''}점을 누르면 공연장 페이지로`;
  };

  const zoomToDistrict = (full, { instant = false, sub = null } = {}) => {
    const region = byName.get(st.sido);
    const d = full && st.sg ? st.sg.districts.find(x => x.full === full) : null;
    if (!region || (full && !d)) return;
    const s = sub && d?.subs ? d.subs.find(x => x.full === sub) : null;
    st.district = d ? d.full : null;
    st.sub = s ? s.full : null;
    hideTip();
    setHover(null);
    renderDistricts();
    let target = regionTarget(region);
    if (s) target = fitViewBox(districtZoomBbox(s, subVenues(s.full)), aspect, 0.1, MIN_DISTRICT_W);
    else if (d) target = fitViewBox(districtZoomBbox(d, districtVenues(d.full)), aspect, 0.1, MIN_DISTRICT_W);
    const list = drawVenues(st.sido, target);
    q('[data-map-crumb]').textContent = crumbText(region, list.filter(v => !outOfScope(v)));
    q('[data-map-legend]').innerHTML = zoomLegend();
    const back = q('[data-map-back]');
    back.textContent = st.sub ? `← ${st.district} 전체` : (st.district ? `← ${region.name} 전체` : '← 전국으로');
    if (dlabels) dlabels.hidden = true;
    if (instant) {
      cancelAnimationFrame(st.raf);
      st.target = target;
      setVb(target);
      renderDLabels(target);
    } else animateTo(target, () => renderDLabels(target));
    notify();
  };

  const attachDistricts = (region, sg) => {
    if (st.sido !== region.name || !sg) return;
    st.sg = sg;
    st.byVenue = assignDistricts(venues, sg);
    st.agg = aggregateByDistrict(venues, st.byVenue);
    st.bySub = assignSubs(venues, st.byVenue, sg);
    st.subAgg = aggregateByDistrict(venues, st.bySub);
    q('[data-map-legend]').innerHTML = zoomLegend();
    const [pending, pendingSub] = [st.pending, st.pendingSub];
    st.pending = null;
    st.pendingSub = null;
    if (pending && sg.districts.some(x => x.full === pending)) { zoomToDistrict(pending, { instant: true, sub: pendingSub }); return; }
    renderDistricts();
    const target = st.target || regionTarget(region);
    const list = drawVenues(st.sido, target);
    q('[data-map-crumb]').textContent = crumbText(region, list);
    if (st.vb === target || st.vb.every((v, i) => Math.abs(v - target[i]) < 1e-6)) renderDLabels(target);
    notify();
  };

  const zoomTo = sido => {
    const region = sido ? byName.get(sido) : null;
    st.sido = region ? region.name : null;
    st.district = null;
    st.sub = null;
    st.sg = null;
    st.byVenue = null;
    st.agg = null;
    st.bySub = null;
    st.subAgg = null;
    setHover(null);
    renderDistricts();
    renderDLabels(nationVb);
    const target = region ? regionTarget(region) : nationVb;
    svg.classList.toggle('is-zoomed', Boolean(region));
    host.querySelectorAll('.rm-region').forEach(p => p.classList.toggle('is-on', p.dataset.sido === st.sido));
    q('[data-map-labels]').hidden = Boolean(region);
    const back = q('[data-map-back]');
    back.hidden = !region;
    back.textContent = '← 전국으로';
    const list = drawVenues(st.sido, target);
    const crumb = q('[data-map-crumb]');
    const box = q('[data-map-venues]');
    if (region) {
      const total = Number(bySido[region.name]?.venues) || list.length;
      crumb.textContent = crumbText(region, list);
      if (box) {
        box.innerHTML = venueListHtml(region.name, list, total);
        box.hidden = Boolean(onSelect);   // 옆 목록 패널(onSelect)이 있으면 지도 밑 짧은 목록은 숨김
      }
      q('[data-map-legend]').innerHTML = compact ? COMPACT_DOT_LEGEND : ZOOM_LEGEND;
    } else {
      crumb.textContent = compact ? '시·도를 누르면 확대' : '전국 · 시·도를 누르면 확대돼 시·군·구와 공연장이 보입니다';
      if (box) box.hidden = true;
      q('[data-map-legend]').innerHTML = legendHtml(bySido, st.metric, compact) + (compact ? COMPACT_DOT_LEGEND : '');
    }
    animateTo(target, () => { if (st.sg && !st.district) renderDLabels(target); });
    if (onZoom) onZoom(st.sido);
    notify();
    if (region && loadDistricts && region.code) loadDistricts(region.code).then(sg => attachDistricts(region, sg)).catch(() => {});
  };

  const setMetric = metric => {
    if (!METRICS[metric]) return;
    st.metric = metric;
    const max = maxOf(bySido, metric);
    host.querySelectorAll('.rm-region').forEach(p => {
      const r = byName.get(p.dataset.sido);
      p.setAttribute('class', `rm-region lv-${colorLevel(metricValue(bySido, r.name, metric), max)}${p.dataset.sido === st.sido ? ' is-on' : ''}`);
      p.setAttribute('aria-label', regionAria(r, bySido, metric));
    });
    q('[data-map-labels]').innerHTML = labelsHtml(geo, bySido, metric, nationVb) + markLabelsHtml(geo, nationVb);
    q('[data-map-marks]').innerHTML = marksSvg(geo, bySido, metric);
    q('[data-map-legend]').innerHTML = st.sido ? zoomLegend() : legendHtml(bySido, metric);
    if (st.sg) { renderDistricts(); renderDLabels(st.target || st.vb); }
    host.querySelectorAll('[data-map-metric]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.mapMetric === metric)));
    if (onMetric) onMetric(metric);
  };

  const hideTip = () => { tip.hidden = true; };
  const showTip = (html, ev) => {
    tip.innerHTML = html;
    tip.hidden = false;
    const box = stage.getBoundingClientRect();
    const x = ev.clientX - box.left;
    const y = ev.clientY - box.top;
    const tw = tip.offsetWidth;
    tip.style.left = `${Math.max(4, Math.min(box.width - tw - 4, x + 12))}px`;
    tip.style.top = `${Math.max(4, y - tip.offsetHeight - 12)}px`;
  };
  const back = () => {
    if (st.sub) zoomToDistrict(st.district);
    else if (st.district) zoomToDistrict(null);
    else if (st.sido) zoomTo(null);
  };

  host.addEventListener('click', e => {
    const m = e.target.closest('[data-map-metric]');
    if (m) { setMetric(m.dataset.mapMetric); return; }
    if (e.target.closest('[data-map-back]')) { back(); return; }
    if (e.target.closest('[data-venue]')) return; // 링크가 알아서 공연장 페이지로
    const u = e.target.closest('[data-sub]');
    if (u) { if (u.dataset.sub !== st.sub) zoomToDistrict(st.district, { sub: u.dataset.sub }); return; }
    const d = e.target.closest('[data-district]');
    if (d) { if (d.dataset.district !== st.district || st.sub) zoomToDistrict(d.dataset.district); return; }
    const r = e.target.closest('[data-sido]');
    if (r && r.dataset.sido !== st.sido) { hideTip(); zoomTo(r.dataset.sido); }
  });
  host.addEventListener('keydown', e => {
    const u = e.target.closest('path[data-sub]');
    if (u && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); zoomToDistrict(st.district, { sub: u.dataset.sub }); return; }
    const d = e.target.closest('path[data-district]');
    if (d && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); zoomToDistrict(d.dataset.district); return; }
    const r = e.target.closest('path[data-sido]');
    if (r && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); zoomTo(r.dataset.sido); }
    if (e.key === 'Escape' && st.sido) back();
  });
  stage.addEventListener('pointermove', e => {
    if (e.pointerType === 'touch') return;
    const dot = e.target.closest('[data-venue]');
    if (dot) { setHover(null); showTip(venueTipHtml(venueByName.get(dot.dataset.venue) || { name: dot.dataset.venue }), e); return; }
    const mark = e.target.closest('[data-mark]');
    if (mark && byName.get(mark.dataset.sido)) {
      setHover(null);
      showTip(`<strong>${esc(mark.dataset.mark)}</strong><span>${esc(byName.get(mark.dataset.sido).full)} 울릉군</span><span class="muted">눌러서 ${esc(mark.dataset.sido)} 확대</span>`, e);
      return;
    }
    const sp = e.target.closest('[data-sub]');
    const ss = sp && subsOf(st.district)?.find(x => x.full === sp.dataset.sub);
    if (ss) {
      setHover(sp.dataset.sub === st.sub ? null : sp);
      showTip(districtTipHtml(ss, st.subAgg?.[ss.full], st.district), e);
      return;
    }
    const dist = e.target.closest('[data-district]');
    const dd = dist && st.sg?.districts.find(x => x.full === dist.dataset.district);
    if (dd) {
      setHover(dist.dataset.district === st.district ? null : dist);
      showTip(districtTipHtml(dd, st.agg?.[dd.full], st.sido), e);
      return;
    }
    const r = e.target.closest('[data-sido]');
    if (r && byName.get(r.dataset.sido)) {
      setHover(r.dataset.sido === st.sido || r.tagName !== 'path' ? null : r);
      showTip(regionTipHtml(byName.get(r.dataset.sido), bySido, compact), e);
      return;
    }
    setHover(null);
    hideTip();
  });
  stage.addEventListener('pointerleave', () => { hideTip(); setHover(null); });

  if (compact && !opts.initial) drawVenues(null, nationVb);   // 작은 지도: 처음부터 이 팀 공연장 점
  if (opts.initial && byName.has(opts.initial)) {
    const target = regionTarget(byName.get(opts.initial));
    zoomTo(opts.initial);
    cancelAnimationFrame(st.raf);
    st.target = target;
    setVb(target); // 처음 열 때는 움직이지 않고 바로 확대된 모습
  }
  /** 목록 줄에 올리면 지도 점 강조 (null = 끔) */
  const highlightVenue = name => {
    host.querySelectorAll('.rm-dot-link.is-hot').forEach(a => a.classList.remove('is-hot'));
    if (!name) return;
    const a = [...host.querySelectorAll('.rm-dot-link')].find(x => x.dataset.venue === name);
    if (a) { a.classList.add('is-hot'); a.parentNode.appendChild(a); }   // 맨 위로(다른 점에 가리지 않게)
  };
  return {
    zoomTo, setMetric, highlightVenue,
    selectDistrict: (full, sub = null) => {
      if (st.sg) zoomToDistrict(full || null, { sub });
      else { st.pending = full || null; st.pendingSub = sub; }
    },
    get sido() { return st.sido; }, get district() { return st.district; }, get sub() { return st.sub; },
    get metric() { return st.metric; },
    get sg() { return st.sg; }, get byVenue() { return st.byVenue; },
  };
}
