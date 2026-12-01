/**
 * 도시 지도 옆 목록 패널 (#/cities — 지역에 들어가면 오른쪽이 이 목록으로 바뀜, 2026-11-29 사용자 요청).
 * 맨 위 = 고른 지역(시·도 › 시·군·구 › 일반구), 그 아래 = '가까운 지역'(경계가 맞닿은 곳, 가까운 순 — 경계 파일의 near).
 * 탭: 다가오는 공연(오늘부터 30일) · 최근 공연(지난 60일). 공연장은 탭 대신 '이 지역 공연장 보기 →'(공연장 목록 지도 보기, 2단계 2026-12-01).
 * 목록은 사용자가 직접 요청한 것이라 그대로 두고, 진짜 목록인 공연 일정(#/gigs)으로 가는 '모두 보기 →'만 더한다. 공연은 우리 수집 전부(signals 공연 갈래 — KOPIS·인스타·인디스트리트 …).
 * 이름 = 링크: 공연장·팀 이름 자체가 링크, 옆에 단추·아이콘을 두지 않는다(docs/layout_rules.md 4절). 우리 후보는 이름 뒤 작은 #순위만.
 * 원리: docs/citymap_reference_2026-11-29.md (목록 고정 폭·탭 안 결과 수·고른 곳 맨 위).
 * 순수 함수(node 검사: tests/js/place_panel.test.mjs). 다른 시·도 경계는 loadSg 를 넘겨받아 받는다.
 */
import { escapeHtml as esc } from '../util.js';
import { VENUE_SIZE } from '../easy_terms.js';
import {
  DEFAULT_FILTERS, PERIODS, SCENES, filterGigs, filterVenues, gigStatus, hasActiveFilters,
} from '../city_filters.js';
import { assignDistricts, sidoCodeOfDistrict } from './district_layer.js';
import { seeAllHtml } from '../see_all.js';
import { gigsHref } from '../gigs_filters.js';
import { VL_DEFAULTS, venueFiltersToQs } from '../venue_filters.js';

export const UPCOMING_DAYS = 30;
export const RECENT_DAYS = 60;
const PRIMARY_MAX = 40;      // 고른 지역 목록 줄 수 (넘으면 '외 N건')
const NEIGHBOR_MAX = 5;      // 가까운 지역 한 곳당 줄 수
const NEIGHBORS_SHOWN = 6;   // 가까운 지역 몇 곳까지
const TEAMS_SHOWN = 4;       // 공연 한 줄에 팀 이름 몇 개까지
const DAY_MS = 86400000;
const WEEKDAYS = ['일', '월', '화', '수', '목', '금', '토'];

export const PANEL_TABS = Object.freeze([
  { key: 'upcoming', label: '다가오는 공연', empty: `앞으로 ${UPCOMING_DAYS}일 안에 잡힌 공연 기록이 없어요.` },
  { key: 'recent', label: '최근 공연', empty: `최근 ${RECENT_DAYS}일 공연 기록이 없어요.` },
]);

const fmt = n => Number(n || 0).toLocaleString('ko-KR');
const addDays = (iso, n) => new Date(Date.parse(`${iso}T00:00:00Z`) + n * DAY_MS).toISOString().slice(0, 10);

/** signals 공연 줄 → 같은 날·같은 공연장 한 줄 [{ date, venue, teams: [{ key, name }] }] */
export function groupGigs(rows) {
  const by = new Map();
  for (const r of rows || []) {
    const date = String(r?.signal_date || '').slice(0, 10);
    const venue = String(r?.venue || '').trim();
    if (!date || !venue || venue === '공연장 미정') continue;
    const k = `${date}|${venue}`;
    if (!by.has(k)) by.set(k, { date, venue, teams: [] });
    const g = by.get(k);
    if (r.team_key && !g.teams.some(t => t.key === r.team_key)) {
      g.teams.push({ key: r.team_key, name: r.display_name || r.team_key, genre: r.primary_genre || '' });
    }
  }
  return [...by.values()];
}

/** 기준일로 나누기: 다가오는 = 오늘~30일(날짜순), 최근 = 지난 60일(최근 먼저) */
export function splitGigs(gigs, asOf) {
  const end = addDays(asOf, UPCOMING_DAYS);
  const start = addDays(asOf, -RECENT_DAYS);
  const byVenue = (a, b) => a.venue.localeCompare(b.venue, 'ko');
  return {
    upcoming: gigs.filter(g => g.date >= asOf && g.date <= end).sort((a, b) => a.date.localeCompare(b.date) || byVenue(a, b)),
    recent: gigs.filter(g => g.date < asOf && g.date >= start).sort((a, b) => b.date.localeCompare(a.date) || byVenue(a, b)),
  };
}

/** '2026-12-01' → '12.01 (화)' */
export function gigDateLabel(iso) {
  const d = new Date(`${iso}T00:00:00Z`);
  if (Number.isNaN(d.getTime())) return String(iso || '');
  return `${iso.slice(5, 7)}.${iso.slice(8, 10)} (${WEEKDAYS[d.getUTCDay()]})`;
}

const namesWhere = (map, full) => new Set([...(map || new Map())].filter(([, v]) => v === full).map(([k]) => k));

/**
 * 고른 지역 + 가까운 지역 → { primary: { key, label, venues: Set }, neighbors: [...] }.
 * sel = region_map onSelect 값 { sido, district, sub, sg, byVenue, bySub } (+ fallback: 경계 받기 전 시·도 공연장 이름).
 * @param {(code: string) => Promise<object|null>} loadSg 다른 시·도 경계 받기
 */
export async function resolveAreas(sel, venues, loadSg) {
  const { sg, byVenue, bySub } = sel;
  if (!sel.district || !sg) {
    const names = byVenue ? new Set(byVenue.keys()) : new Set(sel.fallback || []);
    return { primary: { key: sel.sido, label: sel.sido, venues: names }, neighbors: [] };
  }
  const city = sg.districts.find(d => d.full === sel.district);
  const sub = sel.sub && city?.subs ? city.subs.find(s => s.full === sel.sub) : null;
  const primary = sub
    ? { key: sub.code, label: `${city.full} ${sub.full}`, venues: namesWhere(bySub, sub.full) }
    : { key: city.code, label: city.full, venues: namesWhere(byVenue, city.full) };
  const near = ((sub || city)?.near || []).slice(0, NEIGHBORS_SHOWN);
  const neighbors = [];
  for (const [code, name] of near) {
    const sibling = city?.subs?.find(s => s.code === code);
    if (sibling) { neighbors.push({ key: code, label: sibling.full, venues: namesWhere(bySub, sibling.full) }); continue; }
    const same = sg.districts.find(d => d.code === code);
    if (same) { neighbors.push({ key: code, label: same.full, venues: namesWhere(byVenue, same.full) }); continue; }
    const other = await Promise.resolve(loadSg(sidoCodeOfDistrict(code))).catch(() => null);
    const d = other?.districts?.find(x => x.code === code);
    if (!d) continue;
    const outside = (venues || []).filter(v => !byVenue?.has(v.name));
    neighbors.push({ key: code, label: `${other.name} ${d.full || name}`, venues: new Set(assignDistricts(outside, { districts: [d] }).keys()) });
  }
  return { primary, neighbors };
}

const gigsIn = (list, venues) => list.filter(g => venues.has(g.venue));
const venuesIn = (venueInfo, venues) => [...venues].map(n => venueInfo.get(n)).filter(Boolean)
  .sort((a, b) => (Number(b.nights12) || 0) - (Number(a.nights12) || 0) || a.name.localeCompare(b.name, 'ko'));

function itemsFor(tab, area, gigs) {
  return gigsIn(tab === 'recent' ? gigs.recent : gigs.upcoming, area.venues);
}

/** 고른 지역의 탭별 개수 */
export function tabCounts(areas, gigs, venueInfo = null) {
  const v = areas.primary.venues;
  return {
    upcoming: gigsIn(gigs.upcoming || [], v).length,
    recent: gigsIn(gigs.recent || [], v).length,
    venues: venueInfo ? venuesIn(venueInfo, v).length : v.size,
  };
}

/** 이 패널의 다가오는/최근 공연 → 같은 지역·기간·장르·크기·후보가 걸린 공연 일정 주소 */
export function panelGigsHref({ tab, filters }) {
  const f = filters || {};
  return gigsHref({
    period: tab === 'recent' ? 'past60' : (f.period || DEFAULT_FILTERS.period),
    sido: f.sido || '', gu: f.gu || '', size: f.size || '', scene: f.scene || '', genre: f.genre || '', cand: Boolean(f.cand),
  });
}

/** '이 지역 공연장 보기' → 공연장 목록(지도 보기, 지역·크기 걸림). 인디만 고른 게 아니면 대형까지 전체 */
export function panelVenuesHref({ sido = '', gu = '', size = '', scene = '' }) {
  const qs = venueFiltersToQs({
    ...VL_DEFAULTS, sido, gu, sizes: new Set(size ? [size] : []), scope: scene === 'indie' ? 'indie' : 'all', view: 'map',
  });
  return `#/venues?${qs}`;
}

const venueLink = name => `<a class="pp-link pp-venue" href="#/venue/${encodeURIComponent(name)}">${esc(name)}</a>`;

function teamsHtml(teams, candRank) {
  const shown = teams.slice(0, TEAMS_SHOWN).map(t => {
    const rank = candRank.get(t.key)?.rank;
    const tag = rank ? `<span class="pp-rank" title="우리 후보 순위">#${fmt(rank)}</span>` : '';
    return `<a class="pp-link" href="#/team/${encodeURIComponent(t.key)}">${esc(t.name)}</a>${tag}`;
  });
  const more = teams.length - TEAMS_SHOWN;
  return `${shown.join('<span class="pp-sep"> · </span>')}${more > 0 ? `<span class="pp-more"> 외 ${fmt(more)}팀</span>` : ''}`;
}

function gigRowHtml(g, candRank, areaOf, asOf) {
  const area = areaOf?.get(g.venue);
  const st = asOf ? gigStatus(g.date, asOf) : null;
  return `<li class="pp-row" data-pv="${esc(g.venue)}">
    <span class="pp-date">${esc(gigDateLabel(g.date))}${st ? `<span class="pp-status is-${st.key}">${st.label}</span>` : ''}</span>
    <div class="pp-main"><div class="pp-line1">${venueLink(g.venue)}${area ? `<span class="pp-area">${esc(area)}</span>` : ''}</div>
      <div class="pp-teams">${teamsHtml(g.teams, candRank)}</div></div></li>`;
}

function groupHtml(area, items, { candRank, areaOf, max, primary, asOf }) {
  const shown = items.slice(0, max);
  const rows = shown.map(x => gigRowHtml(x, candRank, primary ? areaOf : null, asOf)).join('');
  const more = items.length - shown.length;
  const unit = '건';
  return `<section class="pp-group${primary ? ' is-primary' : ''}">
    <h3 class="pp-group-head"><span class="pp-group-name">${esc(area.label)}</span><span class="pp-group-count">${fmt(items.length)}${unit}</span></h3>
    <ul class="pp-list">${rows}</ul>${more > 0 ? `<p class="pp-more-line">외 ${fmt(more)}${unit}${primary ? ' — 지도에서 구역을 누르면 좁혀져요' : ''}</p>` : ''}
  </section>`;
}

const EMPTY_UPCOMING = Object.freeze({ week: '이번 주에', month: '이번 달 남은 날에', d30: `앞으로 ${UPCOMING_DAYS}일 안에` });
const EMPTY_RECENT = Object.freeze({ week: '지난 7일', month: '이번 달', d30: '지난 30일' });

/** 빈 목록 안내 — 고른 기간에 맞춘 말 */
function emptyText(tab, period) {
  if (tab === 'upcoming') return `${EMPTY_UPCOMING[period] || EMPTY_UPCOMING.d30} 잡힌 공연 기록이 없어요.`;
  return `${EMPTY_RECENT[period] || EMPTY_RECENT.d30} 공연 기록이 없어요.`;
}

const SIZE_OPTIONS = Object.entries(VENUE_SIZE).map(([k, v]) => [k, v.label]);
const LEAD_PERIOD = Object.freeze({ week: '이번 주', month: '이번 달', d30: '앞으로 30일' });

function selectHtml(key, label, allText, options, value) {
  const opts = options.map(([v, t]) => `<option value="${esc(v)}"${v === value ? ' selected' : ''}>${esc(t)}</option>`).join('');
  return `<select class="pp-select" data-pp-f="${key}" aria-label="${esc(label)}"><option value="">${esc(allText)}</option>${opts}</select>`;
}

/** 필터 줄 — 1줄: 기간·우리 후보만·초기화 / 2줄: 장르·크기·인디/대형 */
function filtersHtml(f, genres) {
  const seg = Object.entries(PERIODS).map(([k, p]) => `<button type="button" class="pp-seg-btn" data-pp-f="period" data-v="${k}" aria-pressed="${f.period === k}" title="${esc(p.tip)}">${esc(p.label)}</button>`).join('');
  const genreList = f.genre && !genres.includes(f.genre) ? [f.genre, ...genres] : genres;
  const row1 = [
    `<div class="pp-seg" role="group" aria-label="기간">${seg}</div>`,
    `<button type="button" class="pp-chip" data-pp-f="cand" aria-pressed="${Boolean(f.cand)}">우리 후보 출연만</button>`,
    hasActiveFilters(f) ? '<button type="button" class="pp-reset" data-pp-reset>초기화</button>' : '',
  ].join('');
  const row2 = [
    selectHtml('genre', '장르', '장르 전체', genreList.map(g => [g, g]), f.genre),
    selectHtml('size', '공연장 크기', '크기 전체', SIZE_OPTIONS, f.size),
    selectHtml('scene', '인디·대형', '인디·대형 전체', Object.entries(SCENES), f.scene),
  ].join('');
  return `<div class="pp-filters" role="group" aria-label="목록 거르기">${row1 ? `<div class="pp-frow">${row1}</div>` : ''}<div class="pp-frow is-selects">${row2}</div></div>`;
}

/**
 * 패널 HTML.
 * @param {{ areas: object, tab: string, gigs: {upcoming: object[], recent: object[]}, venueInfo: Map<string, object>,
 *   candRank: Map<string, {rank: number}>, areaOf?: Map<string, string>, asOf?: string, filters?: object,
 *   genres?: string[], fresh?: {text: string, stale: boolean}|null }} p
 *   areaOf = 공연장 → 구(시·도 단계에서 줄 오른쪽에) · filters = city_filters 상태 · fresh = 최근 업데이트 줄
 */
export function panelHtml({
  areas, tab = 'upcoming', gigs: rawGigs, venueInfo: rawInfo, candRank, areaOf = null, asOf = '', filters = null, genres = [], fresh = null,
}) {
  const tabKey = PANEL_TABS.some(t => t.key === tab) ? tab : 'upcoming';
  const f = { ...DEFAULT_FILTERS, ...(filters || {}) };
  const ctx = { asOf, venueInfo: rawInfo, candRank };
  const gigs = asOf ? {
    upcoming: filterGigs(rawGigs.upcoming || [], f, { ...ctx, dir: 'upcoming' }),
    recent: filterGigs(rawGigs.recent || [], f, { ...ctx, dir: 'recent' }),
  } : rawGigs;
  const venueInfo = new Map(filterVenues([...rawInfo.values()], f).map(v => [v.name, v]));
  const counts = tabCounts(areas, gigs, venueInfo);
  const upcomingHere = gigsIn(gigs.upcoming || [], areas.primary.venues);
  const cands = new Set(upcomingHere.flatMap(g => g.teams.filter(t => candRank.has(t.key)).map(t => t.key)));
  // 공연장은 탭 대신 공연장 목록(지도 보기)으로 — ia_audit A안 '도시 지도 공연장 탭 없앰'
  const venuesLink = `<a class="pp-tab is-link" href="${esc(panelVenuesHref(f))}">이 지역 공연장 보기 <span class="pp-count">${fmt(counts.venues)}</span> →</a>`;
  const tabs = PANEL_TABS.map(t => {
    const on = t.key === tabKey;
    const off = !counts[t.key] && !on;
    return `<button type="button" class="pp-tab" role="tab" data-pp-tab="${t.key}" aria-selected="${on}"${off ? ' aria-disabled="true"' : ''}>${esc(t.label)} <span class="pp-count">${fmt(counts[t.key])}</span></button>`;
  }).join('');
  const primaryItems = itemsFor(tabKey, areas.primary, gigs);
  const opts = { candRank, areaOf, asOf };
  const seeAll = seeAllHtml(panelGigsHref({ tab: tabKey, filters: f }), '공연 일정에서 모두 보기');
  const body = primaryItems.length
    ? groupHtml(areas.primary, primaryItems, { ...opts, max: PRIMARY_MAX, primary: true })
    : `<section class="pp-group is-primary"><h3 class="pp-group-head"><span class="pp-group-name">${esc(areas.primary.label)}</span></h3><p class="pp-empty">${esc(emptyText(tabKey, f.period))}</p></section>`;
  const near = areas.neighbors
    .map(a => ({ a, items: itemsFor(tabKey, a, gigs) }))
    .filter(x => x.items.length)
    .map(x => groupHtml(x.a, x.items, { ...opts, max: NEIGHBOR_MAX, primary: false }));
  return `<div class="pp" data-place-panel>
    <div class="pp-head">
      ${fresh ? `<p class="pp-fresh${fresh.stale ? ' is-stale' : ''}">${esc(fresh.text)}</p>` : ''}
      <h2 class="pp-title">${esc(areas.primary.label)}</h2>
      <p class="pp-lead">이 지역 ${LEAD_PERIOD[f.period] || LEAD_PERIOD.d30} 볼 만한 공연 <strong>${fmt(upcomingHere.length)}</strong>건${cands.size ? ` · 우리 후보 <strong>${fmt(cands.size)}</strong>팀 출연` : ''}</p>
    </div>
    <div class="pp-tabs" role="tablist" aria-label="목록 고르기">${tabs}${venuesLink}</div>
    ${filtersHtml(f, genres)}
    <div class="pp-body">${body}${seeAll}${near.length ? `<p class="pp-near-title">가까운 지역</p>${near.join('')}` : ''}</div>
  </div>`;
}
