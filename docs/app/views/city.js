/**
 * 도시 목록 #/cities (정보 구조 v2 묶음 E) — 도시 카드(공연장 수 · 공연 날짜 · 첫 무대 신인 · 우리 기록 많음/적음 ·
 * 최근 12개월 월별 막대) → 누르면 도시 페이지 #/city/<이름> (views/city_page.js).
 * 맨 위: 시·도 지도(components/region_map.js — 색 농도·숫자·말풍선, 시·도 › 시·군·구 › 구로 눌러 들어감) + 옆 칸:
 * 전국이면 시·도 표, 지역에 들어가면 그 지역 공연·공연장 목록(components/place_panel.js — 고른 곳 맨 위, 가까운 지역 아래).
 * 자료: city_profiles.json · venue_profiles.json(좌표) · app/data/kr_sido.json(경계). 청취자(스트리밍 지역) 자료는 없다.
 */
import { appState, syncHash } from '../state.js';
import {
  fetchJson, fetchText, loadVenueProfiles, parseCsvObjects, queryCandidates,
} from '../db.js';
import {
  DEFAULT_FILTERS, cityQsString, freshness, genreOptions, parseCityQs,
} from '../city_filters.js';
import { loadCityProfiles, queryGigsAround } from '../db_venue.js';
import { escapeHtml, fmtInt, fmtNum, naCell } from '../ui.js';
import { aggregateBySido, aggregateVenuesBySido, sidoTableHtml, venuesInSido } from '../components/region_map.js';
import { loadSigungu } from '../components/district_layer.js';
import {
  groupGigs, panelHtml, resolveAreas, splitGigs, RECENT_DAYS, UPCOMING_DAYS,
} from '../components/place_panel.js';
import { kopisCreditHtml } from '../components/source_credit.js';
import { collapseItems } from '../place_more.js';
import {
  cityMonthBarsHtml, loadKrMap, LOW_COVERAGE_NIGHTS, mapVenues, mountCityRegionMap,
} from './city_page.js';

let mapMetric = 'venues'; // 고른 색 기준을 다시 들어와도 기억
const GENRES_SHOWN = 12;  // 장르 고르기 목록 길이
let mapScope = 'indie';   // 지도 숫자 범위: indie = 인디 공연이 있었던 공연장만(venue_profiles.scene), all = 전체
/** 고른 지역·목록 탭·필터 — 주소(#/cities?…, state.js cityMapQs)에서 읽고 바뀌면 다시 쓴다 (city_filters.js) */
let cityState = parseCityQs('');

function cardHtml(name, c, asOf, flow) {
  const low = (c.nights || 0) < LOW_COVERAGE_NIGHTS;
  const f = flow?.by_first_city?.[name];
  const flowTxt = name === '서울'
    ? '지방에서 올라오는 도착지'
    : (f && f.teams ? `첫 무대 ${fmtInt(f.teams)}팀 중 ${fmtInt(f.reached)}팀 서울로` : '서울 이동 기록 없음');
  return `
    <li class="place-card">
      <a class="place-card-link" href="#/city/${encodeURIComponent(name)}">
        <div class="place-card-head">
          <strong class="place-card-name">${escapeHtml(name)}</strong>
          <span class="place-badge${low ? ' is-low' : ''}">${low ? '기록 적음' : '기록 많음'}</span>
        </div>
        ${cityMonthBarsHtml(c.monthly, asOf, 12, 20)}
        <div class="place-card-kpis small">
          <span>공연장 <strong>${fmtInt(c.venues_with_gigs || 0)}</strong>곳</span>
          <span>공연 <strong>${fmtInt(c.nights || 0)}</strong>일</span>
          <span>첫 무대 신인 <strong>${fmtInt(c.first_stage_teams_1y || 0)}</strong>팀<span class="muted">/1년</span></span>
        </div>
        <p class="small muted place-card-sub">${escapeHtml(flowTxt)}${c.later_winners_total ? ` · 나중에 상 받은 팀 ${fmtInt(c.later_winners_total)}팀` : ''}</p>
      </a>
    </li>`;
}

/** @param {HTMLElement} host */
export async function renderCitiesList(host) {
  cityState = parseCityQs(appState.cityMapQs || '');
  mapScope = cityState.scope === 'all' ? 'all' : 'indie';
  const [cp, vp, geo] = await Promise.all([loadCityProfiles(), loadVenueProfiles(), loadKrMap()]);
  if (!cp?.cities) {
    host.innerHTML = `<section class="block">${naCell('도시 프로필(city_profiles.json)이 아직 없어요', { block: true })}</section>`;
    return;
  }
  const asOf = cp.as_of || appState.dataEnd || '2026-11-28';
  const cities = Object.entries(cp.cities).sort((a, b) => (b[1].nights || 0) - (a[1].nights || 0));
  const f = cp.seoul_flow || {};
  host.innerHTML = `
    <div class="vl-page-head">
      <div>
        <h1 class="vl-title">도시</h1>
        <p class="small muted">${fmtInt(cities.length)}곳 · 공연 날짜 많은 순 · 기준 ${escapeHtml(asOf)} · 청취자(스트리밍 지역) 자료는 없어 공연 기록만으로 봐요</p>
      </div>
    </div>
    <div class="rm-segs city-scope" role="group" aria-label="지도 숫자에 넣을 공연장">
      <button type="button" class="rm-seg" data-map-scope="indie" aria-pressed="${mapScope === 'indie'}" title="후보·수상 팀 공연이 있었거나 소형·중형인 공연장만 (대형·대중 공연장 뺌)">인디 공연장만</button>
      <button type="button" class="rm-seg" data-map-scope="all" aria-pressed="${mapScope === 'all'}" title="KOPIS 대형 홀까지 모든 공연장">전체 공연장</button>
    </div>
    <section class="block rm-wrap" aria-label="시·도 지도">
      <div class="rm-wrap-map" id="citiesRegionMap"></div>
      <div class="rm-wrap-table" id="citiesSidoTable"></div>
    </section>
    ${f.local_start ? `<p class="place-lead">지방에서 첫 무대를 연 <strong>${fmtInt(f.local_start)}팀</strong> 중 <strong>${fmtInt(f.reached_seoul || 0)}팀</strong>이 서울 무대에 올랐어요(걸린 기간 중앙값 ${f.median_months !== null && f.median_months !== undefined ? `${fmtNum(f.median_months, 1)}개월` : '—'}).</p>` : ''}
    <ul class="place-cards">${cities.map(([n, c]) => cardHtml(n, c, asOf, f)).join('')}</ul>
    <p class="small muted place-evidence">기록 많음/적음 = 공연 날짜 ${fmtInt(LOW_COVERAGE_NIGHTS)}일 기준 · 도시 = 우리가 정리한 공연장 목록의 도시 · 수집 상태는 <a href="#/verify/quality">검증 › 데이터 품질</a></p>
    ${kopisCreditHtml(cp.credits)}`;
  collapseItems(host.querySelector('.place-cards'), ':scope > li');   // 도시 카드 110곳 → 처음 15곳 + 더 보기 (5,600px 안팎이던 화면)
  wireRegionMap(host, { geo, cp, vp, asOf });
  host.querySelector('.city-scope')?.addEventListener('click', e => {
    const b = e.target.closest('[data-map-scope]');
    if (!b || b.dataset.mapScope === mapScope) return;
    mapScope = b.dataset.mapScope;
    cityState = { ...cityState, scope: mapScope === 'all' ? 'all' : '' };
    writeCityUrl();
    renderCitiesList(host);
  });
}

/** 지도·시·도 표 숫자: 인디 = 인디 공연장만 다시 셈(팀 수는 도시 기준 그대로), 전체 = 도시 프로필 합계 */
function scopedMap(cp, vp, asOf) {
  const all = aggregateBySido(cp.cities, asOf).bySido;
  if (mapScope !== 'indie' || !vp?.venues) return { bySido: all, vp };
  const venues = Object.fromEntries(Object.entries(vp.venues).filter(([, v]) => v.scene !== 'mainstream'));
  return { bySido: aggregateVenuesBySido(venues, asOf, { teamsBySido: all }).bySido, vp: { ...vp, venues } };
}

/** 지금 상태를 주소에 남긴다 — 화면을 다시 그리지 않게 replaceState (state.js 가 cityMapQs 로 다시 읽음) */
function writeCityUrl() {
  appState.cityMapQs = cityQsString(cityState);
  syncHash(true);
}

/** 패널 자료(공연 · 후보 순위 · 좌표 없는 공연장의 주소 구) — 지역을 처음 누를 때 한 번만 */
let panelDataPromise = null;
function loadPanelData(asOf) {
  if (!panelDataPromise) {
    panelDataPromise = Promise.all([
      queryGigsAround(asOf, RECENT_DAYS, UPCOMING_DAYS),
      queryCandidates({ limit: 300 }).catch(() => []),
      fetchText('lab/data/venue_districts.csv', true).catch(() => null),
    ]).then(([rows, cands, districtsCsv]) => ({
      gigs: splitGigs(groupGigs(rows), asOf),
      candRank: new Map((cands || []).map((r, i) => [r.team_key, { rank: Number(r.rank) || i + 1 }])),   // 후보 목록 순서 = 순위
      addressDistricts: addressDistrictRows(districtsCsv),
    })).catch(() => { panelDataPromise = null; return null; });
  }
  return panelDataPromise;
}

/** venue_districts.csv 중 좌표가 없어 주소의 구로 정한 줄(method=address) → [{ venue, sido, district }] */
function addressDistrictRows(text) {
  if (!text) return [];
  return parseCsvObjects(text).filter(r => r.method === 'address' && r.venue && r.sido && r.district)
    .map(r => ({ venue: r.venue, sido: r.sido, district: r.district }));
}

/** 지도 판정(좌표)에 주소로 정한 공연장을 더한 공연장 → 구 (지도 점은 없고 목록에만 나온다) */
function withAddressVenues(sel, rows, venueInfo) {
  if (!sel.byVenue || !rows.length) return sel;
  const byVenue = new Map(sel.byVenue);
  for (const r of rows) if (r.sido === sel.sido && venueInfo.has(r.venue) && !byVenue.has(r.venue)) byVenue.set(r.venue, r.district);
  return { ...sel, byVenue };
}
/** 줄 오른쪽에 붙일 구역 이름: 시·도 단계는 시·군·구, 구가 있는 시는 그 안의 구 */
function areaOfFor(sel) {
  if (!sel.district) return sel.byVenue || null;
  if (!sel.sub && sel.bySub?.size) return sel.bySub;
  return null;
}

/**
 * 지도 + 오른쪽 칸: 전국이면 시·도 표(줄을 누르면 지도 확대), 지역에 들어가면 그 지역 목록 패널(components/place_panel.js).
 * 패널 줄에 올리면 지도에서 그 공연장 점 강조.
 */
function wireRegionMap(host, { geo, cp, vp, asOf }) {
  const tableEl = host.querySelector('#citiesSidoTable');
  const scoped = scopedMap(cp, vp, asOf);
  const { bySido } = scoped;
  const venues = mapVenues(scoped.vp, asOf);
  const venueInfo = new Map(venues.map(v => [v.name, v]));
  let sel = { sido: null };
  let seq = 0;
  let waitingInitial = Boolean(cityState.sido && cityState.gu);   // 주소의 구는 경계를 받은 뒤에 고를 수 있다
  let keepScroll = false;   // 필터만 바꿀 때 목록 스크롤 자리 지키기
  const drawTable = () => {
    if (!tableEl || !geo) return;
    tableEl.innerHTML = sidoTableHtml({ geo, bySido, metric: mapMetric });
  };
  const drawPanel = async () => {
    if (!tableEl) return;
    if (!sel.sido) { drawTable(); return; }
    const mine = (seq += 1);
    if (!tableEl.querySelector('[data-place-panel]')) tableEl.innerHTML = '<p class="small muted pp-loading">목록을 불러오는 중이에요…</p>';
    const data = await loadPanelData(asOf);
    if (mine !== seq || !host.isConnected) return;
    if (!data) { tableEl.innerHTML = naCell('공연 목록을 불러오지 못했어요', { block: true }); return; }
    const full = withAddressVenues(sel, data.addressDistricts, venueInfo);
    const fallback = venuesInSido(venues, sel.sido, geo).map(v => v.name);
    const areas = await resolveAreas({ ...full, fallback }, venues, code => loadSigungu(code, url => fetchJson(url, true)));
    if (mine !== seq || !host.isConnected) return;
    const here = [...data.gigs.upcoming, ...data.gigs.recent].filter(g => areas.primary.venues.has(g.venue));
    const scrollTop = tableEl.querySelector('.pp-body')?.scrollTop || 0;
    tableEl.innerHTML = panelHtml({
      areas, tab: cityState.tab, gigs: data.gigs, venueInfo, candRank: data.candRank, areaOf: areaOfFor(full), asOf,
      filters: cityState, genres: genreOptions(here).slice(0, GENRES_SHOWN), fresh: freshness(appState.meta?.generated_at),
    });
    if (keepScroll) tableEl.querySelector('.pp-body')?.scrollTo({ top: scrollTop });
    keepScroll = false;
  };
  const map = mountCityRegionMap(host.querySelector('#citiesRegionMap'), {
    geo, cp, vp: scoped.vp, asOf, metric: mapMetric, bySido,
    initial: cityState.sido || null, initialDistrict: cityState.gu || null, initialSub: cityState.sub || null,
    onMetric: m => { mapMetric = m; if (!sel.sido) drawTable(); },
    onSelect: s => {
      sel = s;
      const pending = waitingInitial && s.sido === cityState.sido && !s.sg;
      if (!pending) {
        waitingInitial = false;
        cityState = { ...cityState, sido: s.sido || '', gu: s.district || '', sub: s.sub || '' };
        writeCityUrl();
      }
      drawPanel();
    },
  });
  if (!cityState.sido) drawTable();
  const update = (patch, { scroll = true } = {}) => {
    cityState = { ...cityState, ...patch };
    keepScroll = scroll;
    writeCityUrl();
    drawPanel();
  };
  tableEl?.addEventListener('click', e => {
    const tab = e.target.closest('[data-pp-tab]');
    if (tab) {
      if (tab.getAttribute('aria-disabled') === 'true' || tab.dataset.ppTab === cityState.tab) return;
      update({ tab: tab.dataset.ppTab }, { scroll: false });
      return;
    }
    const f = e.target.closest('button[data-pp-f]');
    if (f) {
      if (f.dataset.ppF === 'period') update({ period: f.dataset.v });
      else if (f.dataset.ppF === 'cand') update({ cand: !cityState.cand });
      return;
    }
    if (e.target.closest('[data-pp-reset]')) { update({ ...DEFAULT_FILTERS }); return; }
    const b = e.target.closest('[data-sido-row]');
    if (!b || !map) return;
    map.zoomTo(b.dataset.sidoRow);
    host.querySelector('#citiesRegionMap')?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  });
  tableEl?.addEventListener('change', e => {
    const sel2 = e.target.closest('select[data-pp-f]');
    if (sel2) update({ [sel2.dataset.ppF]: sel2.value });
  });
  tableEl?.addEventListener('mouseover', e => {
    const row = e.target.closest('[data-pv]');
    map?.highlightVenue(row ? row.dataset.pv : null);
  });
  tableEl?.addEventListener('mouseleave', () => map?.highlightVenue(null));
}
