/**
 * 팀 공연 탭 '어디서 공연했나' (views/team_gigs.js) — 최근 2년 공연 도시 분포 · 한 줄 요약 · 시·도 합계(지도 색) · 지도 점.
 * 공연 1회 = 같은 날 같은 공연장(같은 줄이 여럿이어도 1). 도시는 venue_index(공연장 → 도시), 좌표는 venue_index ll.
 * 다른 앱 모듈은 team_base.js·components/region_map.js(순수 함수)만 부른다 (node 검사: tests/js/team_map.test.mjs).
 */
import { baseLabel } from './team_base.js';
import { sidoOfCity } from './components/region_map.js';

const SEOUL = '서울';
const WINDOW_DAYS = 730;   // 최근 2년

function isoMinusDays(iso, days) {
  const d = new Date(`${iso}T00:00:00Z`);
  if (Number.isNaN(d.getTime())) return '';
  return new Date(d.getTime() - days * 86400000).toISOString().slice(0, 10);
}

/** 기준일 전 2년 안 공연 [{date, venue}] (같은 날 같은 공연장은 1번) */
function recentNights(gigActs, asOf) {
  const from = isoMinusDays(asOf, WINDOW_DAYS);
  const seen = new Set();
  const out = [];
  for (const g of gigActs || []) {
    const d = String(g?.date || '');
    if (!from || !g?.venue || d <= from || d > asOf) continue;
    const k = `${d}|${g.venue}`;
    if (seen.has(k)) continue;
    seen.add(k);
    out.push({ date: d, venue: g.venue });
  }
  return out;
}

const cityOrder = (a, b) => b.n - a.n || (a.city === SEOUL ? -1 : b.city === SEOUL ? 1 : a.city.localeCompare(b.city, 'ko'));

/**
 * @param {Array<{date: string, venue: string}>} gigActs 팀 공연 줄 (db queryTeamGigActs)
 * @param {string} asOf
 * @param {Map<string, string>|null} cities 공연장 → 도시
 * @returns {{ byCity: {city: string, n: number}[], total: number, unknown: number, seoulOnly: boolean }}
 */
export function teamCitySpread(gigActs, asOf, cities) {
  const counts = new Map();
  let unknown = 0;
  for (const g of recentNights(gigActs, asOf)) {
    const c = cities?.get(g.venue);
    if (!c) { unknown += 1; continue; }
    counts.set(c, (counts.get(c) || 0) + 1);
  }
  const byCity = [...counts].map(([city, n]) => ({ city, n })).sort(cityOrder);
  const total = byCity.reduce((s, x) => s + x.n, 0);
  return { byCity, total, unknown, seoulOnly: total > 0 && byCity.every(x => x.city === SEOUL) };
}

/** 한 줄 요약 — '서울 12 · 부산 3 · 대구 1 — 서울 기반' / 서울뿐이면 '최근 2년 공연 12회 모두 서울 — 서울 기반' */
export function spreadLine(spread, teamCity) {
  if (!spread?.total) return '최근 2년 도시를 아는 공연이 없습니다';
  const label = baseLabel(teamCity);
  const tail = label ? ` — ${label}` : '';
  if (spread.seoulOnly) return `최근 2년 공연 ${spread.total}회 모두 서울${tail}`;
  return `${spread.byCity.map(x => `${x.city} ${x.n}`).join(' · ')}${tail}`;
}

/** 지도 색용 시·도 합계 — region_map 의 bySido 모양(공연 수는 nights 칸) */
export function teamSidoCounts(spread) {
  const by = {};
  for (const { city, n } of spread?.byCity || []) {
    const sido = sidoOfCity(city);
    if (!sido) continue;
    const cur = by[sido] || { venues: 0, nights: 0, teams: 0, base_cands: 0, cities: [] };
    by[sido] = { ...cur, nights: cur.nights + n, cities: cur.cities.includes(city) ? cur.cities : [...cur.cities, city] };
  }
  return by;
}

/** 지도 점 — 최근 2년 이 팀이 선 공연장 중 좌표 있는 곳, 크기 = 그 공연장 공연 수(nights12 칸) */
export function teamMapVenues(gigActs, asOf, cities, coords) {
  const n = new Map();
  for (const g of recentNights(gigActs, asOf)) n.set(g.venue, (n.get(g.venue) || 0) + 1);
  return [...n]
    .filter(([v]) => coords?.has(v))
    .map(([v, k]) => ({ name: v, city: cities?.get(v) || '', lat: coords.get(v)[0], lon: coords.get(v)[1], nights12: k, scene: '' }))
    .sort((a, b) => b.nights12 - a.nights12 || a.name.localeCompare(b.name, 'ko'));
}
