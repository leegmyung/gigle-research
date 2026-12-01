/**
 * 도시 지도 목록 필터·주소 상태 (#/cities — views/city.js · components/place_panel.js, 2026-11-29 3단계).
 * 주소: #/cities?sido=서울&gu=마포구&sub=&tab=upcoming&period=d30&cgenre=&size=&scene=&cand=1&scope=all — 새로고침·공유해도 같은 화면.
 * 기본값은 주소에 적지 않는다. 순수 함수 (tests/js/city_filters.test.mjs). state.js 가 CITY_QS_KEYS 로 주소를 읽고 쓴다.
 */

// 장르는 cgenre — 'genre' 는 앱 전체 후보 필터(state.js cfg.genre) 주소 이름이라 겹치지 않게
export const CITY_QS_KEYS = Object.freeze(['sido', 'gu', 'sub', 'tab', 'period', 'cgenre', 'size', 'scene', 'cand', 'scope']);
// '공연장' 탭은 2단계(2026-12-01)에 없앰 → 패널의 '이 지역 공연장 보기'가 공연장 목록(지도 보기)을 연다. 옛 주소 tab=venues 는 다가오는 공연으로.
export const CITY_TABS = Object.freeze(['upcoming', 'recent']);
/** 기간 — 다가오는 공연은 오늘부터 앞으로, 최근 공연은 어제부터 뒤로 */
export const PERIODS = Object.freeze({
  week: { label: '이번 주', tip: '오늘부터 7일 (최근 공연은 지난 7일)' },
  month: { label: '이번 달', tip: '이달 말까지 (최근 공연은 이달 1일부터)' },
  d30: { label: '30일', tip: '오늘부터 30일 (최근 공연은 지난 30일)' },
});
export const SCENES = Object.freeze({ indie: '인디 공연장', mainstream: '대형·공공' });
const SIZES = Object.freeze(['S', 'M', 'L', 'XL']);
export const DEFAULT_FILTERS = Object.freeze({ period: 'd30', genre: '', size: '', scene: '', cand: false });
const NAME_MAX = 30;
const DAY_MS = 86400000;
const KST_MS = 9 * 3600000;
const STALE_HOURS = 24;

const clip = v => String(v || '').trim().slice(0, NAME_MAX);
const addDays = (iso, n) => new Date(Date.parse(`${iso}T00:00:00Z`) + n * DAY_MS).toISOString().slice(0, 10);

/** 주소 쿼리 → 상태 (모르는 값은 기본값) */
export function parseCityQs(qs) {
  const p = new URLSearchParams(String(qs || ''));
  const size = String(p.get('size') || '').toUpperCase();
  return {
    sido: clip(p.get('sido')),
    gu: clip(p.get('gu')),
    sub: clip(p.get('sub')),
    tab: CITY_TABS.includes(p.get('tab')) ? p.get('tab') : 'upcoming',
    period: PERIODS[p.get('period')] ? p.get('period') : DEFAULT_FILTERS.period,
    genre: clip(p.get('cgenre')),
    size: SIZES.includes(size) ? size : '',
    scene: SCENES[p.get('scene')] ? p.get('scene') : '',
    cand: p.get('cand') === '1',
    scope: p.get('scope') === 'all' ? 'all' : '',
  };
}

/** 상태 → 주소 쿼리 (기본값은 뺌) */
export function cityQsString(st) {
  const p = new URLSearchParams();
  const put = (k, v) => { if (v) p.set(k, v); };
  put('sido', st.sido);
  if (st.sido) put('gu', st.gu);
  if (st.sido && st.gu) put('sub', st.sub);
  if (st.tab && st.tab !== 'upcoming') put('tab', st.tab);
  if (st.period && st.period !== DEFAULT_FILTERS.period) put('period', st.period);
  put('cgenre', st.genre);
  put('size', st.size);
  put('scene', st.scene);
  if (st.cand) put('cand', '1');
  if (st.scope === 'all') put('scope', 'all');
  return p.toString();
}

/** 기간 → [시작, 끝] (YYYY-MM-DD, 양 끝 포함). dir = 'upcoming' | 'recent' */
export function periodRange(period, asOf, dir = 'upcoming') {
  const p = PERIODS[period] ? period : DEFAULT_FILTERS.period;
  if (dir === 'recent') {
    const end = addDays(asOf, -1);
    if (p === 'week') return [addDays(asOf, -7), end];
    if (p === 'month') return [`${asOf.slice(0, 8)}01`, end];
    return [addDays(asOf, -30), end];
  }
  if (p === 'week') return [asOf, addDays(asOf, 6)];
  if (p === 'month') {
    const [y, m] = asOf.split('-').map(Number);
    return [asOf, new Date(Date.UTC(y, m, 0)).toISOString().slice(0, 10)];
  }
  return [asOf, addDays(asOf, 30)];
}

/** 공연 상태 꼬리표 — 데이터에 취소·변경 칸은 아직 없다(signals 에 상태 칸 없음) */
export function gigStatus(date, asOf) {
  if (date === asOf) return { key: 'today', label: '오늘' };
  return date > asOf ? { key: 'soon', label: '예정' } : { key: 'past', label: '지남' };
}

const venueOk = (info, f) => {
  if (f.size && String(info?.tier || '').toUpperCase() !== f.size) return false;
  if (f.scene && (info?.scene || '') !== f.scene) return false;
  return true;
};

/**
 * 공연 거르기.
 * @param {Array<{date: string, venue: string, teams: Array<{key: string, genre?: string}>}>} gigs
 * @param {{period: string, genre: string, size: string, scene: string, cand: boolean}} f
 * @param {{asOf: string, dir: string, venueInfo: Map<string, object>, candRank: Map<string, object>}} ctx
 */
export function filterGigs(gigs, f, { asOf, dir = 'upcoming', venueInfo, candRank }) {
  const [from, to] = periodRange(f.period, asOf, dir);
  return (gigs || []).filter(g => g.date >= from && g.date <= to
    && venueOk(venueInfo?.get(g.venue), f)
    && (!f.genre || g.teams.some(t => t.genre === f.genre))
    && (!f.cand || g.teams.some(t => candRank?.has(t.key))));
}

/** 공연장 거르기 — 크기·인디/대형만 (기간·장르·후보는 공연에만 걸림) */
export function filterVenues(list, f) {
  return (list || []).filter(v => venueOk(v, f));
}

/** 장르 고르기 목록 — 공연에 나온 장르, 공연 많은 순 */
export function genreOptions(gigs) {
  const n = new Map();
  for (const g of gigs || []) {
    for (const genre of new Set(g.teams.map(t => t.genre).filter(Boolean))) n.set(genre, (n.get(genre) || 0) + 1);
  }
  return [...n.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'ko')).map(([g]) => g);
}

/** 고른 필터가 기본값과 다른가 (초기화 단추 보이기) */
export function hasActiveFilters(f) {
  return f.period !== DEFAULT_FILTERS.period || Boolean(f.genre || f.size || f.scene || f.cand);
}

/**
 * 최근 업데이트 줄 — meta.json generated_at(랩 데이터 만든 시각, 한국 시각으로 표시) + 몇 시간 전. 24시간 넘으면 stale.
 * @returns {{text: string, stale: boolean}|null}
 */
export function freshness(generatedAt, nowMs = Date.now()) {
  const t = Date.parse(String(generatedAt || ''));
  if (!Number.isFinite(t)) return null;
  const kst = new Date(t + KST_MS).toISOString();
  const stamp = `${kst.slice(5, 7)}.${kst.slice(8, 10)} ${kst.slice(11, 16)}`;
  const hours = Math.max(0, (nowMs - t) / 3600000);
  let ago = '방금 전';
  if (hours >= 48) ago = `${Math.floor(hours / 24)}일 전`;
  else if (hours >= 24) ago = '1일 전';
  else if (hours >= 1) ago = `${Math.floor(hours)}시간 전`;
  return { text: `최근 업데이트 ${stamp} · ${ago}`, stale: hours > STALE_HOURS };
}
