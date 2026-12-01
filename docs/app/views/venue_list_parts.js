/**
 * 공연장 목록(views/venues_list.js) 조각 — 지역 칩 · 폐업·휴업 기본 숨김 · 앞으로 14일 우리 후보가 서는 무대.
 * 브라우저 전용 모듈(DuckDB)을 불러오지 않아 node 테스트로 검사한다 (tests/js/venue_list_parts.test.mjs).
 */
import { escapeHtml, fmtInt } from '../ui.js';
import { venueSizeLabel } from '../easy_terms.js';
import { sidoOfCity } from '../components/region_map.js';
import { PREVIEW_ROWS, seeAllHtml } from '../see_all.js';
import { gigsHref } from '../gigs_filters.js';

export const REGION_UNKNOWN = '지역 모름';
const DAY_MS = 86400000;

/** 공연장 → 시·도 짧은 이름(서울·경기·부산…) — 도시 이름으로, 모르면 '지역 모름' */
export function regionOfVenue(v) {
  return sidoOfCity(v?.city) || REGION_UNKNOWN;
}

/** [[시·도, 공연장 수]] 많은 순, '지역 모름'은 맨 뒤 */
export function regionCounts(list) {
  const m = new Map();
  for (const v of Array.isArray(list) ? list : []) {
    const r = regionOfVenue(v);
    m.set(r, (m.get(r) || 0) + 1);
  }
  return [...m.entries()].sort((a, b) => (a[0] === REGION_UNKNOWN) - (b[0] === REGION_UNKNOWN) || b[1] - a[1] || a[0].localeCompare(b[0]));
}

/** 지역 칩 줄 — 전체 + 시·도마다 공연장 수. current = 고른 시·도('' = 전체) */
export function regionChipsHtml(counts, current = '') {
  const total = counts.reduce((s, [, n]) => s + n, 0);
  const chip = (value, label, n) => `<button type="button" class="vl-region-chip${current === value ? ' is-active' : ''}" data-vl-region="${escapeHtml(value)}" aria-pressed="${current === value}">${escapeHtml(label)} <span class="vl-region-cnt">${fmtInt(n)}</span></button>`;
  return `<div class="vl-region-chips" role="group" aria-label="지역으로 거르기">${chip('', '전체', total)}${counts.map(([r, n]) => chip(r, r, n)).join('')}</div>`;
}

/** 폐업·휴업 표시가 있는 공연장 (목록에서 기본으로 숨김) */
export function isClosedVenue(v) {
  return v?.status === 'closed' || v?.status === 'paused';
}

function addDays(iso, n) {
  return new Date(Date.parse(`${iso}T00:00:00Z`) + n * DAY_MS).toISOString().slice(0, 10);
}

/**
 * 앞으로 days 일(기준일 다음 날부터) 예정 공연 중 지금 후보(상위 300)가 서는 무대 — 가장 높은 후보 순위 순, 같으면 날짜 순.
 * @param {object[]} events db.js groupUpcomingEvents 결과 (signal_date·venue·candidateTeams·bestRank·totalTeams)
 */
export function soonCandidateStages(events, asOf, days = 14) {
  const end = addDays(asOf, days);
  return (Array.isArray(events) ? events : [])
    .filter(e => e && e.hasCandidate && e.signal_date > asOf && e.signal_date <= end)
    .sort((a, b) => a.bestRank - b.bestRank || a.signal_date.localeCompare(b.signal_date) || a.venue.localeCompare(b.venue));
}

/**
 * 무대 표 — 날짜 · 공연장(도시·크기) · 서는 후보(순위) · 함께 서는 팀 수.
 * @param {ReturnType<typeof soonCandidateStages>} items
 * 2단계(2026-12-01): 진짜 목록은 공연 일정(#/gigs) — 여기는 5줄 맛보기 + '공연 일정에서 모두 보기 →'(우리 후보 출연만 걸림).
 * @param {{ profiles?: Object<string, {city?: string, tier?: string}>, limit?: number }} [opts]
 */
export function soonStagesHtml(items, { profiles = {}, limit = PREVIEW_ROWS } = {}) {
  if (!Array.isArray(items) || !items.length) return '';
  const md = d => String(d).slice(5).replace('-', '/');
  const rows = items.slice(0, limit).map((e) => {
    const p = profiles[e.venue] || {};
    const region = sidoOfCity(p.city);
    const regional = region && region !== '서울';                       // 지방 공연은 지역 꼬리표를 강조
    const regionTag = regional ? ` <span class="vl-region-tag is-regional" title="서울 밖 무대">${escapeHtml(region)}</span>` : '';
    const sub = [regional ? '' : p.city, p.tier ? venueSizeLabel(p.tier) : ''].filter(Boolean).join(' · ');
    const cands = e.candidateTeams.slice(0, 4).map(c => `<a href="#/team/${encodeURIComponent(c.team_key)}">${escapeHtml(c.display_name || c.team_key)}</a> <span class="small muted">#${fmtInt(c.rank)}</span>`).join(' · ');
    const more = e.candidateTeams.length > 4 ? ` <span class="small muted">외 ${fmtInt(e.candidateTeams.length - 4)}</span>` : '';
    return `
      <tr>
        <td class="mono col-fit" data-label="날짜">${escapeHtml(md(e.signal_date))}</td>
        <td class="col-name" data-label="공연장"><a href="#/venue/${encodeURIComponent(e.venue)}"><strong>${escapeHtml(e.venue)}</strong></a>${regionTag}${sub ? ` <span class="small muted">${escapeHtml(sub)}</span>` : ''}</td>
        <td data-label="서는 후보 (순위)">${cands}${more}</td>
        <td class="num" data-label="함께 서는 팀">${fmtInt(e.totalTeams)}팀</td>
      </tr>`;
  }).join('');
  return `
    <div class="table-wrap">
      <table class="data-table stack-table vl-soon-table">
        <thead><tr><th class="col-fit">날짜</th><th>공연장</th><th>서는 후보 (후보 순위)</th><th class="num">함께 서는 팀</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </div>${seeAllHtml(gigsHref({ cand: true }), '공연 일정에서 모두 보기', { total: items.length > limit ? items.length : 0 })}`;
}

/** 공연장 목록 보기 전환 [표 | 지도] — 같은 화면(#/venues) 안에서 바뀜. 씬은 메뉴 '씬 지도'(#/scene) (메뉴 A안 2026-12-01) */
export function renderVenueViewSwitch(active) {
  const cur = key => (active === key ? ' is-active' : '');
  const aria = key => (active === key ? ' aria-current="page"' : '');
  return `<nav class="vl-view-switch" aria-label="공연장 보기 전환">
    <a class="vl-view-btn${cur('table')}" href="#/venues" data-venue-view="table"${aria('table')}>표</a>
    <a class="vl-view-btn${cur('map')}" href="#/venues" data-venue-view="map"${aria('map')}>지도</a>
  </nav>`;
}
