/**
 * 도시 화면 계산 (views/city_page.js) — 최근 12개월 추세 · 공연장 사다리(작은 곳→큰 곳) · 이 도시 기반 신인 후보.
 * 다른 앱 모듈은 team_base.js 만 부른다 (node 검사: tests/js/city_trend.test.mjs).
 */
import { isLocalBase } from './team_base.js';
import { venueSizeLong } from './easy_terms.js';

const SEOUL = '서울';
const TIER_ORDER = ['S', 'M', 'L', 'XL', ''];
// 크기 글자는 easy_terms.VENUE_SIZE 한 곳에서 — 사다리 칸 이름은 범위까지 (2026-11-29 용어 통일)
const TIER_LABEL = { ...Object.fromEntries(['S', 'M', 'L', 'XL'].map(k => [k, venueSizeLong(k)])), '': '크기 모름' };

function monthsBack(asOf, n, skip = 0) {
  const [y, m] = String(asOf).split('-').map(Number);
  return Array.from({ length: n }, (_, i) => new Date(Date.UTC(y, m - 1 - skip - i, 1)).toISOString().slice(0, 7));
}

const sumMonths = (monthly, months) => months.reduce((s, ym) => s + (Number(monthly?.[ym]) || 0), 0);

/**
 * @param {{ monthly?: Record<string, number>, teams_1y?: number, teams_prev_1y?: number }} c city_profiles 한 도시
 * @param {string} asOf 'YYYY-MM-DD'
 */
export function cityTrend(c, asOf) {
  const nights12 = sumMonths(c?.monthly, monthsBack(asOf, 12));
  const nightsPrev = sumMonths(c?.monthly, monthsBack(asOf, 12, 12));
  const teams = Number(c?.teams_1y) || 0;
  const teamsPrev = c?.teams_prev_1y === undefined ? null : Number(c.teams_prev_1y) || 0;
  const vs = nightsPrev
    ? `지난 12개월 ${nightsPrev.toLocaleString('ko-KR')}일보다 ${nights12 >= nightsPrev ? '+' : ''}${Math.round(((nights12 - nightsPrev) / nightsPrev) * 100)}%`
    : '지난 12개월 기록 없음';
  const teamTxt = `출연 팀 ${teams.toLocaleString('ko-KR')}팀${teamsPrev !== null ? ` (지난해 ${teamsPrev.toLocaleString('ko-KR')}팀)` : ''}`;
  return { nights12, nightsPrev, teams, teamsPrev, text: `공연 날짜 ${nights12.toLocaleString('ko-KR')}일 · ${vs} · ${teamTxt}` };
}

/**
 * 이 도시 공연장을 크기 칸별로 (작은 곳 → 큰 곳), 칸 안은 최근 12개월 공연 많은 순. 최근 12개월 0인 곳·'@계정'은 뺀다.
 * @param {Record<string, object>} venues venue_profiles.venues
 * @param {string} city
 */
export function venueLadder(venues, city) {
  const rows = Object.entries(venues || {})
    .filter(([name, v]) => v?.city === city && !String(name).startsWith('@'))
    .map(([name, v]) => ({ name, tier: TIER_LABEL[v.tier] ? v.tier : '', capacity: v.capacity ?? null,
      nights12: Number(v.discovery?.nights_12m) || 0, scene: v.scene || '' }))
    .filter(v => v.nights12 > 0);
  return TIER_ORDER
    .map(tier => ({ tier, label: TIER_LABEL[tier],
      venues: rows.filter(v => v.tier === tier).sort((a, b) => b.nights12 - a.nights12 || a.name.localeCompare(b.name, 'ko')) }))
    .filter(s => s.venues.length);
}

/**
 * 후보 목록(점수 순) 중 이 도시가 기반인 팀 — 지방 도시는 지방 기반(local), 서울은 서울 기반(seoul). rank = 후보 순위.
 * @param {Array<{team_key: string}>} candRows
 * @param {Map<string, object>} teamCities appState.teamCitiesByTeam
 * @param {string} city
 */
export function baseCandidates(candRows, teamCities, city) {
  return (candRows || [])
    .map((r, i) => ({ ...r, rank: i + 1, cityInfo: teamCities?.get(r.team_key) || null }))
    .filter(r => r.cityInfo && r.cityInfo.home_city === city
      && (city === SEOUL ? r.cityInfo.base === 'seoul' || r.cityInfo.base === undefined : isLocalBase(r.cityInfo)));
}
