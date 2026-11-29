/**
 * 시·군·구 층 (도시 지도에서 시·도를 누르면 그 안의 구역 경계 — 서울 25구, 경기 31시·군 …).
 * 경계: docs/app/data/kr_sigungu_<시·도 코드>.json (scripts/build_kr_sigungu.py — 통계청 SGIS 행정구역 경계,
 * 공공누리 제1유형 · admdongkor 가공 CC BY 4.0). 시·도마다 나눠 두고 누를 때만 받는다.
 * 공연장 → 구는 좌표로 다각형 안을 본다(경계를 줄여 해안선이 조금 들어왔으니 다각형 밖 2km 안이면 가장 가까운 구).
 * 순수 함수(node 검사: tests/js/district_layer.test.mjs). 받기(loadSigungu)만 fetch 를 넘겨받는다.
 */
import { escapeHtml as esc } from '../util.js';
import { METRICS, colorLevel, fmt, hasNum, pointInRings, project, r1, ringsPath, zoomBbox } from './map_geo.js';

export const SIGUNGU_SOURCE = '시·군·구 경계: 통계청 SGIS(공공누리 제1유형) · admdongkor 가공(CC BY 4.0)';
const SNAP_KM = 2;
const KM_PER_DEG = 111.32;
const LABEL_MIN_PX = 40; // 화면에서 이보다 좁은 구는 이름표를 빼고 말풍선으로만

/** 시·도 코드(KR-11) → 경계 파일 주소. 모르는 모양이면 null */
export function sigunguUrl(code) {
  return /^KR-\d{2}$/.test(String(code || '')) ? `app/data/kr_sigungu_${code}.json` : null;
}

const cache = new Map();
/**
 * 시·도 하나의 시·군·구 경계 — 한 번 받은 것은 다시 받지 않는다. 없거나 틀리면 null.
 * @param {string} code @param {(url: string) => Promise<any>} fetchJson
 */
export function loadSigungu(code, fetchJson) {
  const url = sigunguUrl(code);
  if (!url) return Promise.resolve(null);
  if (!cache.has(url)) {
    cache.set(url, Promise.resolve(fetchJson(url))
      .then(d => (Array.isArray(d?.districts) && d.districts.length ? d : null))
      .catch(() => null));
  }
  return cache.get(url);
}

function segKm(lon, lat, a, b) {
  const k = Math.cos((lat * Math.PI) / 180);
  const [px, py, ax, ay, bx, by] = [lon * k, lat, a[0] * k, a[1], b[0] * k, b[1]];
  const dx = bx - ax;
  const dy = by - ay;
  const t = dx === 0 && dy === 0 ? 0 : Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)));
  return Math.hypot(px - ax - t * dx, py - ay - t * dy) * KM_PER_DEG;
}

function edgeKm(lon, lat, rings) {
  let best = Infinity;
  for (const ring of rings) for (let i = 1; i < ring.length; i += 1) best = Math.min(best, segKm(lon, lat, ring[i - 1], ring[i]));
  return best;
}

const inBox = (lon, lat, b, pad = 0) => lon >= b[0] - pad && lon <= b[2] + pad && lat >= b[1] - pad && lat <= b[3] + pad;

/** 좌표 → 구역(districts 의 한 칸). 다각형 안 → 그 구, 밖이면 2km 안 가장 가까운 구, 아니면 null */
export function districtOfPoint(lon, lat, sg) {
  if (!Number.isFinite(lon) || !Number.isFinite(lat) || !sg?.districts) return null;
  const hit = sg.districts.find(d => inBox(lon, lat, d.bbox) && pointInRings(lon, lat, d.rings));
  if (hit) return hit;
  const pad = (SNAP_KM / KM_PER_DEG) * 1.5;
  let best = null;
  let bestKm = SNAP_KM;
  for (const d of sg.districts) {
    if (!inBox(lon, lat, d.bbox, pad)) continue;
    const km = edgeKm(lon, lat, d.rings);
    if (km <= bestKm) { best = d; bestKm = km; }
  }
  return best;
}

/** 공연장 목록 → Map(공연장 이름 → 구역 full 이름). 좌표 없는 곳·이 시·도 밖은 빠진다 */
export function assignDistricts(venues, sg) {
  const out = new Map();
  for (const v of venues || []) {
    if (!hasNum(v?.lat) || !hasNum(v?.lon) || String(v.name || '').startsWith('@')) continue;   // '@계정'은 공연장이 아님
    const d = districtOfPoint(Number(v.lon), Number(v.lat), sg);
    if (d) out.set(v.name, d.full);
  }
  return out;
}

/** 일반구가 있는 시(창원시 …) 안의 공연장 → Map(공연장 이름 → 일반구 full 이름) */
export function assignSubs(venues, byVenue, sg) {
  const out = new Map();
  const cities = new Map((sg?.districts || []).filter(d => d.subs?.length).map(d => [d.full, { districts: d.subs }]));
  if (!cities.size) return out;
  for (const v of venues || []) {
    const city = cities.get(byVenue.get(v.name));
    if (!city) continue;
    const s = districtOfPoint(Number(v.lon), Number(v.lat), city);
    if (s) out.set(v.name, s.full);
  }
  return out;
}

/** 구역별 합계 { full: { venues, nights(최근 12개월), teams(공연장별 최근 1년 출연 팀 합 — 겹칠 수 있음) } } */
export function aggregateByDistrict(venues, byVenue) {
  const out = {};
  for (const v of venues || []) {
    const full = byVenue.get(v.name);
    if (!full) continue;
    const cur = out[full] || { venues: 0, nights: 0, teams: 0 };
    out[full] = {
      venues: cur.venues + 1,
      nights: cur.nights + (Number(v.nights12) || 0),
      teams: cur.teams + (Number(v.teams1y) || 0),
    };
  }
  return out;
}

const valueOf = (agg, full, metric) => Number(agg?.[full]?.[metric]) || 0;
const maxOfAgg = (agg, metric) => Math.max(0, ...Object.values(agg || {}).map(s => Number(s[metric]) || 0));

/** 구역 면 SVG — 색 단계(그 시·도 안 최댓값 기준) · 고른 구(is-sel)와 나머지(is-dim). 일반구 층은 attr='sub', idTag='u' */
export function districtPathsSvg(sg, agg, metric, { uid = 'rm', selected = null, attr = 'district', idTag = 'd' } = {}) {
  const max = maxOfAgg(agg, metric);
  const m = METRICS[metric] || METRICS.venues;
  return (sg?.districts || []).map(d => {
    const v = valueOf(agg, d.full, metric);
    const state = selected ? (d.full === selected ? ' is-sel' : ' is-dim') : '';
    return `<path class="rm-district${attr === 'sub' ? ' is-sub' : ''} lv-${colorLevel(v, max)}${state}" data-${attr}="${esc(d.full)}" id="${esc(`${uid}-${idTag}-${d.code}`)}"
      role="button" tabindex="0" aria-label="${esc(`${d.full} ${m.label} ${fmt(v)}${m.unit} — 눌러서 확대`)}" d="${ringsPath(d.rings)}"/>`;
  }).join('');
}

/**
 * 구역 이름표(SVG 위 HTML, % 자리) — 화면 폭에서 LABEL_MIN_PX 보다 좁은 구는 뺀다.
 * @param {number[]} vb 지금 viewBox · opts.project 투영(검사용으로 바꿀 수 있음) · opts.stageWidth 지도 화면 폭(px)
 */
export function districtLabelsHtml(sg, agg, metric, vb, { project: proj = project, stageWidth = 800, selected = null } = {}) {
  const pxPerUnit = stageWidth / vb[2];
  const max = maxOfAgg(agg, metric);
  return (sg?.districts || []).filter(d => {
    const [x0] = proj(d.bbox[0], d.bbox[3]);
    const [x1] = proj(d.bbox[2], d.bbox[1]);
    return (x1 - x0) * pxPerUnit >= LABEL_MIN_PX;
  }).map(d => {
    const [x, y] = proj(...(d.at || [(d.bbox[0] + d.bbox[2]) / 2, (d.bbox[1] + d.bbox[3]) / 2]));
    const left = ((x - vb[0]) / vb[2]) * 100;
    const top = ((y - vb[1]) / vb[3]) * 100;
    if (left < 0 || left > 100 || top < 0 || top > 100) return '';
    const v = valueOf(agg, d.full, metric);
    const dark = colorLevel(v, max) >= 4 && (!selected || selected === d.full);
    const dim = selected && selected !== d.full ? ' is-dim' : '';
    return `<span class="rm-dlabel${dark ? ' on-dark' : ''}${v ? '' : ' is-zero'}${dim}" style="left:${r1(left)}%;top:${r1(top)}%" aria-hidden="true"><span class="rm-dlabel-name">${esc(d.name)}</span><span class="rm-dlabel-num">${v ? fmt(v) : '—'}</span></span>`;
  }).join('');
}

/** 구역 확대 범위 — 가장 큰 땅 + 그 구 공연장 점 */
export function districtZoomBbox(district, pts = []) {
  return zoomBbox(district, pts);
}

/** 구역 범례 최댓값(같은 눈금으로 범례를 그리려고) */
export function districtMax(agg, metric) {
  return maxOfAgg(agg, metric);
}

/** 구역 말풍선 */
export function districtTipHtml(d, s, sidoName = '') {
  const lines = Object.entries(METRICS).map(([k, m]) => `<span>${esc(m.label)} <strong>${fmt(s?.[k] || 0)}</strong>${m.unit}</span>`);
  return `<strong>${esc(`${sidoName ? `${sidoName} ` : ''}${d.full}`)}</strong>${lines.join('')}<span class="muted">눌러서 ${esc(d.name)} 확대</span>`;
}

/** 행정 코드 앞 두 자리 → 앱 시·도 코드 (원본 2026 코드 기준 — 강원 51·전북 52·전남광주 12·세종 36·제주 50) */
const SIDO_BY_PREFIX = Object.freeze({
  11: 'KR-11', 26: 'KR-26', 27: 'KR-27', 28: 'KR-28', 29: 'KR-29', 30: 'KR-30', 31: 'KR-31', 36: 'KR-50',
  41: 'KR-41', 42: 'KR-42', 51: 'KR-42', 43: 'KR-43', 44: 'KR-44', 45: 'KR-45', 52: 'KR-45', 46: 'KR-46',
  47: 'KR-47', 48: 'KR-48', 49: 'KR-49', 50: 'KR-49',
});
const GWANGJU_GU = new Set(['12210', '12240', '12270', '12300', '12330']);   // 통합특별시 안 옛 광주광역시 5구

/** 시·군·구 코드(near 목록의 코드) → 그 구역이 든 시·도 경계 파일 코드. 모르면 null */
export function sidoCodeOfDistrict(code) {
  const c = String(code || '');
  if (c.startsWith('12')) return GWANGJU_GU.has(c) ? 'KR-29' : 'KR-46';
  return SIDO_BY_PREFIX[c.slice(0, 2)] || null;
}
