/**
 * 공연 일정 #/gigs 필터·줄 (2026-12-01 정보 구조 A안 — 8곳에 흩어진 다가오는 공연을 한 목록으로, ia_audit.md 2-1 D1).
 * 주소: #/gigs?period=week&sido=서울&gu=마포구&size=S&scene=indie&gg=록&kind=fest&cand=1&q=… — 기본값은 주소에 적지 않는다.
 * 2단계(2026-12-01): 다른 화면의 '모두 보기 →'가 거는 venue(공연장 이름)·fest(페스티벌 키)·city(공연장 목록의 도시) ·
 *   acct=1(인스타 계정 '@…'으로만 적힌 공연도 보기 — 기본 숨김, 공연장 목록과 같은 규칙) · 기간 d90.
 * 장르는 gg — 'genre' 는 앱 전체 후보 필터·씬 탭 주소 이름이라 겹치지 않게.
 * 순수 함수 (tests/js/gigs_filters.test.mjs). 그리는 곳: views/gigs.js
 */
import { gigStatus } from './city_filters.js';
import { groupGigs } from './components/place_panel.js';
import { isInstaAccountName } from './components/venue_info.js';

export const GIGS_QS_KEYS = Object.freeze(['period', 'sido', 'gu', 'size', 'scene', 'gg', 'kind', 'cand', 'q', 'venue', 'fest', 'city', 'acct']);
/** 기간 — 지난 공연(past60)만 뒤로, 나머지는 기준일(오늘)부터 앞으로 */
export const GIGS_PERIODS = Object.freeze({
  today: { label: '오늘', tip: '오늘 공연만' },
  week: { label: '이번 주', tip: '오늘부터 7일' },
  month: { label: '이번 달', tip: '오늘부터 이달 말까지' },
  d30: { label: '30일', tip: '오늘부터 30일' },
  d90: { label: '90일', tip: '오늘부터 90일' },
  past60: { label: '지난 공연', tip: '어제부터 지난 60일' },
});
export const GIG_KINDS = Object.freeze({ gig: '공연', fest: '페스티벌' });
export const GIG_SCENES = Object.freeze({ indie: '인디 공연장', mainstream: '대형·공공' });
const SIZES = Object.freeze(['S', 'M', 'L', 'XL']);
export const GIGS_DEFAULTS = Object.freeze({
  period: 'd30', sido: '', gu: '', size: '', scene: '', genre: '', kind: '', cand: false, q: '',
  venue: '', fest: '', city: '', acct: false,
});
export const GIGS_PAST_DAYS = 60;
export const GIGS_AHEAD_DAYS = 90;   // 자료를 받는 범위(가장 긴 기간 d90) — 기본 기간은 30일
const D30_DAYS = 30;
const VENUE_MAX = 80;
const NAME_MAX = 30;
const Q_MAX = 80;
const DAY_MS = 86400000;

const clip = (v, n = NAME_MAX) => String(v || '').trim().slice(0, n);
const addDays = (iso, n) => new Date(Date.parse(`${iso}T00:00:00Z`) + n * DAY_MS).toISOString().slice(0, 10);

/** 주소 쿼리('?' 있어도 됨) → 필터 (모르는 값은 기본값) */
export function parseGigsQs(qs) {
  const p = new URLSearchParams(String(qs || '').replace(/^\?/, ''));
  const size = String(p.get('size') || '').toUpperCase();
  const sido = clip(p.get('sido'));
  return {
    period: GIGS_PERIODS[p.get('period')] ? p.get('period') : GIGS_DEFAULTS.period,
    sido,
    gu: sido ? clip(p.get('gu')) : '',
    size: SIZES.includes(size) ? size : '',
    scene: GIG_SCENES[p.get('scene')] ? p.get('scene') : '',
    genre: clip(p.get('gg')),
    kind: GIG_KINDS[p.get('kind')] ? p.get('kind') : '',
    cand: p.get('cand') === '1',
    q: clip(p.get('q'), Q_MAX),
    venue: clip(p.get('venue'), VENUE_MAX),
    fest: clip(p.get('fest'), NAME_MAX * 2),
    city: clip(p.get('city')),
    acct: p.get('acct') === '1',
  };
}

/** 필터 → 주소 쿼리 (기본값은 뺌) */
export function gigsQsString(f) {
  const p = new URLSearchParams();
  const put = (k, v) => { if (v) p.set(k, v); };
  if (f.period && f.period !== GIGS_DEFAULTS.period) put('period', f.period);
  put('sido', f.sido);
  if (f.sido) put('gu', f.gu);
  put('size', f.size);
  put('scene', f.scene);
  put('gg', f.genre);
  put('kind', f.kind);
  if (f.cand) put('cand', '1');
  put('q', clip(f.q, Q_MAX));
  put('venue', f.venue);
  put('fest', f.fest);
  put('city', f.city);
  if (f.acct) put('acct', '1');
  return p.toString();
}

/** 다른 화면의 '공연 일정에서 모두 보기 →' 주소 — 바꿀 칸만 넘기면 나머지는 기본값 */
export function gigsHref(patch = {}) {
  const qs = gigsQsString({ ...GIGS_DEFAULTS, ...patch });
  return qs ? `#/gigs?${qs}` : '#/gigs';
}

/** 기간 → [시작, 끝] (YYYY-MM-DD, 양 끝 포함) */
export function gigsPeriodRange(period, asOf) {
  const p = GIGS_PERIODS[period] ? period : GIGS_DEFAULTS.period;
  if (p === 'today') return [asOf, asOf];
  if (p === 'week') return [asOf, addDays(asOf, 6)];
  if (p === 'past60') return [addDays(asOf, -GIGS_PAST_DAYS), addDays(asOf, -1)];
  if (p === 'd90') return [asOf, addDays(asOf, GIGS_AHEAD_DAYS)];
  if (p === 'month') {
    const [y, m] = asOf.split('-').map(Number);
    return [asOf, new Date(Date.UTC(y, m, 0)).toISOString().slice(0, 10)];
  }
  return [asOf, addDays(asOf, D30_DAYS)];
}

/**
 * 공연 기록(db_venue.queryGigsAround 줄) + 페스티벌 회차(festival_rows.festivalItemsInRange) → 한 목록.
 * 줄 = { kind: 'gig'|'fest', date, end, venue, name, festival, url, teams: [{ key, name, genre }] }
 * 페스티벌 팀 장르는 공연 기록에 나온 같은 팀의 장르로 채운다(라인업 표에는 장르가 없음).
 */
export function buildGigRows(gigRows, festItems) {
  const gigs = groupGigs(gigRows).map(g => ({ kind: 'gig', date: g.date, end: g.date, venue: g.venue, name: g.venue, festival: null, url: '', teams: g.teams }));
  const genreOf = new Map(gigs.flatMap(g => g.teams.filter(t => t.genre).map(t => [t.key, t.genre])));
  const fests = (festItems || []).map((it) => {
    const ds = (it.dates || []).map(d => String(d).slice(0, 10)).sort();
    const teams = (it.teams || []).filter(t => t?.team_key)
      .map(t => ({ key: t.team_key, name: t.name || t.team_key, genre: genreOf.get(t.team_key) || '' }));
    return { kind: 'fest', date: ds[0] || it.start || '', end: ds[ds.length - 1] || it.start || '', venue: String(it.venue || '').trim(),
      name: it.name, festival: it.festival || null, url: it.url || '', teams };
  }).filter(r => r.date);
  return [...gigs, ...fests];
}

const lower = s => String(s || '').toLowerCase();

function matchesQuery(r, q) {
  const n = lower(q).trim();
  if (!n) return true;
  return lower(r.venue).includes(n) || lower(r.name).includes(n) || r.teams.some(t => lower(t.name).includes(n));
}

/**
 * 거르기.
 * @param {ReturnType<typeof buildGigRows>} rows
 * @param {typeof GIGS_DEFAULTS} f
 * @param {{asOf: string, venueInfo: Map<string, {tier?: string, scene?: string}>,
 *   placeOf: (venue: string) => {sido: string, gu: string}, candRank: Map<string, {rank: number}>,
 *   cityOf?: (venue: string) => string}} ctx  cityOf = 공연장 목록(venue_profiles)의 도시 — city 걸러보기에만 씀
 */
export function filterGigRows(rows, f, { asOf, venueInfo, placeOf, candRank, cityOf = () => '' }) {
  const [from, to] = gigsPeriodRange(f.period, asOf);
  return (rows || []).filter((r) => {
    if (r.date > to || r.end < from) return false;
    if (f.kind && r.kind !== f.kind) return false;
    if (!f.acct && isInstaAccountName(r.venue)) return false;
    if (f.venue && r.venue !== f.venue) return false;
    if (f.fest && r.festival !== f.fest) return false;
    if (f.city && cityOf(r.venue) !== f.city) return false;
    if (f.sido) {
      const p = placeOf(r.venue);
      if (p.sido !== f.sido || (f.gu && p.gu !== f.gu)) return false;
    }
    const info = venueInfo?.get(r.venue);
    if (f.size && String(info?.tier || '').toUpperCase() !== f.size) return false;
    if (f.scene && (info?.scene || '') !== f.scene) return false;
    if (f.genre && !r.teams.some(t => t.genre === f.genre)) return false;
    if (f.cand && !r.teams.some(t => candRank?.has(t.key))) return false;
    return matchesQuery(r, f.q);
  });
}

/** 다가오는 기간은 가까운 날 먼저, 지난 공연은 최근 먼저 (같은 날은 이름순) */
export function sortGigRows(rows, period) {
  const desc = period === 'past60';
  return [...(rows || [])].sort((a, b) => (desc ? b.date.localeCompare(a.date) : a.date.localeCompare(b.date))
    || a.name.localeCompare(b.name, 'ko'));
}

function countOptions(values) {
  const n = new Map();
  for (const v of values) if (v) n.set(v, (n.get(v) || 0) + 1);
  return [...n.entries()].map(([value, c]) => ({ value, n: c }))
    .sort((a, b) => b.n - a.n || a.value.localeCompare(b.value, 'ko'));
}

/** 지역 고르기 목록 — 공연 수 많은 시·도, 고른 시·도 안의 시·군·구 (모르는 지역은 뺌) */
export function placeOptions(rows, placeOf, sido) {
  const places = (rows || []).map(r => placeOf(r.venue));
  return {
    sidos: countOptions(places.map(p => p.sido)),
    gus: sido ? countOptions(places.filter(p => p.sido === sido).map(p => p.gu)) : [],
  };
}

/** 지역 글자 '서울 마포구' (모르면 '') */
export function placeText(venue, placeOf) {
  const p = placeOf(venue);
  return p.sido ? `${p.sido}${p.gu ? ` ${p.gu}` : ''}` : '';
}

/** 공연 상태 — 여러 날 페스티벌은 진행 중이면 '오늘' */
export function rowStatus(r, asOf) {
  if (r.date <= asOf && r.end >= asOf) return gigStatus(asOf, asOf);
  return gigStatus(r.date, asOf);
}

/** CSV 내려받기 줄 (지금 걸러진 전체) */
export function gigsCsv(rows, { asOf, placeOf, candRank }) {
  const headers = ['날짜', '상태', '종류', '공연장·페스티벌', '지역', '출연 팀'];
  const body = (rows || []).map(r => [
    r.end && r.end !== r.date ? `${r.date}~${r.end}` : r.date,
    rowStatus(r, asOf).label,
    GIG_KINDS[r.kind],
    r.name,
    placeText(r.venue, placeOf),
    r.teams.map((t) => {
      const rank = candRank?.get(t.key)?.rank;
      return rank ? `${t.name}(#${rank})` : t.name;
    }).join(' · '),
  ]);
  return { headers, body };
}

/** 고른 필터가 기본값과 다른가 (조건 지우기 단추 보이기) */
export function hasActiveGigFilters(f) {
  return f.period !== GIGS_DEFAULTS.period || Boolean(f.sido || f.size || f.scene || f.genre || f.kind || f.cand || String(f.q || '').trim()
    || f.venue || f.fest || f.city || f.acct);
}

const EMPTY_PERIOD = Object.freeze({
  today: '오늘', week: '이번 주에', month: '이번 달 남은 날에', d30: `앞으로 ${D30_DAYS}일 안에`, d90: `앞으로 ${GIGS_AHEAD_DAYS}일 안에`, past60: `지난 ${GIGS_PAST_DAYS}일 동안`,
});

/** 빈 목록 안내 — 고른 기간에 맞춘 말 */
export function gigsEmptyText(f) {
  const when = EMPTY_PERIOD[f.period] || EMPTY_PERIOD.d30;
  const more = hasActiveGigFilters({ ...f, period: GIGS_DEFAULTS.period }) ? ' 왼쪽 조건을 줄여 보세요.' : '';
  return `${when} 조건에 맞는 공연 기록이 없어요.${more}`;
}
