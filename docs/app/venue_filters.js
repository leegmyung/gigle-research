/**
 * 공연장 목록 필터 (2026-11-29 공연장 탭 정리) — 주소(#/venues?…)에 남는 필터 상태 · 시·도→시·군·구 · '최근 업데이트 … · N시간 전'.
 * 순수 함수. 그리는 곳: views/venues_list.js · 주소 읽기/쓰기: state.js(VL_KEYS) · 시험: tests/js/venue_filters.test.mjs
 * 시·군·구 자료: docs/lab/data/venue_districts.csv (venue, sido, district …)
 */

const SIZES = ['S', 'M', 'L', 'XL', '?'];
const SORT_KEYS = ['discovery', 'nights12', 'share', 'winners', 'name'];
/** 주소 쿼리 이름 — 'genre'·'tab'은 공연장 씬 탭 주소와 겹쳐 쓰지 않는다(state.js) */
export const VL_KEYS = Object.freeze(['q', 'sido', 'gu', 'size', 'scope', 'vg', 'type', 'up', 'sort', 'view', 'closed', 'acct']);

export const VL_DEFAULTS = Object.freeze({
  q: '', sido: '', gu: '', sizes: new Set(), scope: 'indie', genre: '', type: '', upcoming: false,
  sort: 'discovery', view: 'table', showClosed: false, showAccounts: false,
});

/** @param {string} qs 주소 '?' 뒤 */
export function parseVenueFilters(qs) {
  const p = new URLSearchParams(String(qs || '').replace(/^\?/, ''));
  const sizes = new Set(String(p.get('size') || '').split(',').map(s => s.trim().toUpperCase()).filter(s => SIZES.includes(s)));
  const sort = p.get('sort');
  return {
    q: (p.get('q') || '').slice(0, 80),
    sido: p.get('sido') || '',
    gu: p.get('sido') ? (p.get('gu') || '') : '',
    sizes,
    scope: p.get('scope') === 'all' ? 'all' : 'indie',
    genre: p.get('vg') || '',
    type: p.get('type') || '',
    upcoming: p.get('up') === '1',
    sort: SORT_KEYS.includes(sort) ? sort : VL_DEFAULTS.sort,
    view: p.get('view') === 'map' ? 'map' : 'table',
    showClosed: p.get('closed') === '1',
    showAccounts: p.get('acct') === '1',
  };
}

/** 필터 → 주소 쿼리(기본값은 뺌) */
export function venueFiltersToQs(f) {
  const p = new URLSearchParams();
  if (f.q && f.q.trim()) p.set('q', f.q.trim());
  if (f.sido) {
    p.set('sido', f.sido);
    if (f.gu) p.set('gu', f.gu);
  }
  const sizes = SIZES.filter(s => f.sizes?.has(s));
  if (sizes.length) p.set('size', sizes.join(','));
  if (f.scope === 'all') p.set('scope', 'all');
  if (f.genre) p.set('vg', f.genre);
  if (f.type) p.set('type', f.type);
  if (f.upcoming) p.set('up', '1');
  if (f.sort && f.sort !== VL_DEFAULTS.sort) p.set('sort', f.sort);
  if (f.view === 'map') p.set('view', 'map');
  if (f.showClosed) p.set('closed', '1');
  if (f.showAccounts) p.set('acct', '1');
  return p.toString();
}

/** venue_districts.csv 줄 → 공연장 이름 → {sido, gu} */
export function districtIndex(rows) {
  const m = new Map();
  for (const r of rows || []) {
    const name = String(r.venue || '').trim();
    if (name) m.set(name, { sido: String(r.sido || '').trim(), gu: String(r.district || '').trim() });
  }
  return m;
}

/**
 * 공연장의 시·도·시·군·구 — 구 자료가 없으면 도시로 시·도만
 * @param {{name:string, city?:string}} v
 * @param {Map<string,{sido:string,gu:string}>} idx
 * @param {(city:string)=>string} [cityToSido] 도시 이름 → 시·도 (기본: 그대로)
 */
export function placeOf(v, idx, cityToSido = c => c) {
  const d = idx?.get(v.name);
  if (d && d.sido) return { sido: d.sido, gu: d.gu || '' };
  const city = String(v.city || '').trim();
  return { sido: city ? (cityToSido(city) || '') : '', gu: '' };
}

function countOptions(values) {
  const counts = new Map();
  for (const x of values) counts.set(x, (counts.get(x) || 0) + 1);
  return [...counts.entries()].map(([value, n]) => ({ value, n }))
    .sort((a, b) => (a.value === '') - (b.value === '') || b.n - a.n || a.value.localeCompare(b.value, 'ko'));
}

/** 시·도 고르기 목록 (많은 순, '지역 모름'은 맨 끝) */
export function sidoOptions(venues, idx, cityToSido) {
  return countOptions((venues || []).map(v => placeOf(v, idx, cityToSido).sido));
}

/** 고른 시·도 안의 시·군·구 목록 (많은 순, '구 모름'은 맨 끝) */
export function guOptions(venues, idx, sido, cityToSido) {
  return countOptions((venues || []).map(v => placeOf(v, idx, cityToSido)).filter(p => p.sido === sido).map(p => p.gu));
}

export function matchesPlace(v, idx, sido, gu, cityToSido) {
  if (!sido) return true;
  const p = placeOf(v, idx, cityToSido);
  return p.sido === sido && (!gu || p.gu === gu);
}

/** '방금' · 'N분 전' · 'N시간 전' · 'N일 전' */
export function agoText(iso, now = new Date()) {
  const t = Date.parse(String(iso || ''));
  if (!Number.isFinite(t)) return '';
  const sec = Math.floor((now.getTime() - t) / 1000);
  if (sec < 60) return '방금';
  if (sec < 3600) return `${Math.floor(sec / 60)}분 전`;
  if (sec < 86400) return `${Math.floor(sec / 3600)}시간 전`;
  return `${Math.floor(sec / 86400)}일 전`;
}

/** 맨 위 한 줄 — '최근 업데이트 2026-11-29 14:14 · 3시간 전' (meta.json 의 수집 시각 generated_at) */
export function updatedLine(meta, now = new Date()) {
  const iso = String(meta?.generated_at || '');
  const ago = agoText(iso, now);
  if (!ago) return '';
  return `최근 업데이트 ${iso.slice(0, 10)} ${iso.slice(11, 16)} · ${ago}`;
}
