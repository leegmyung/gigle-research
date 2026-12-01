/**
 * 공연 일정 #/gigs (2026-12-01 정보 구조 A안 · 탐색 › 공연 일정 — docs/ux/2026-12-01/ia/ia_audit.md 2-1 D1·부록 '라이브 이벤트')
 *
 * ▶ 메뉴·라우트 연결용: export async function renderGigsPage(root: HTMLElement)
 *   (같은 함수를 renderGigsView · default 로도 내보냄 — app.js loadGigsView 가 찾는 이름)
 *   - root 안을 통째로 그린다. 필터는 주소 #/gigs?… 에서 직접 읽고(window.location.hash), 바꿀 때 replaceState 로 쓴다.
 *   - 주소 쿼리 이름: GIGS_QS_KEYS (gigs_filters.js) = period · sido · gu · size · scene · gg · kind · cand · q
 *
 * 8곳에 흩어진 다가오는/최근 공연을 한 목록으로: 왼쪽 필터(검색어 · 기간 · 종류 · 지역 시·도→시·군·구 · 공연장 크기 ·
 * 인디/대형 · 장르 · 우리 후보 출연만) + 오른쪽 결과 표(공연장 목록과 같은 vl- 틀). 맨 위 '최근 업데이트 … · N시간 전'.
 * 자료: signals 공연 갈래(db_venue.queryGigsAround — 지난 60일 ~ 앞으로 30일) + 페스티벌 회차(festival_profiles.json)
 *   + 공연장 크기·인디/대형(venue_profiles.json) + 시·군·구(venue_districts.csv) + 지금 후보 상위 300(순위).
 * 필터·줄 만들기는 순수 함수: gigs_filters.js · 표 줄: gigs_rows.js (node 테스트).
 */
import { appState, exportTableToCsv } from '../state.js';
import { fetchText, loadVenueProfiles, parseCsvObjects, queryCandidates } from '../db.js';
import { loadFestivalProfiles, queryGigsAround } from '../db_venue.js';
import { escapeHtml, fmtInt, naCell } from '../ui.js';
import { sidoOfCity } from '../components/region_map.js';
import { districtIndex, placeOf as venuePlaceOf, updatedLine } from '../venue_filters.js';
import { genreOptions } from '../city_filters.js';
import { VENUE_SIZE, venueSizeLabel, venueSizeTip } from '../easy_terms.js';
import { festivalItemsInRange } from './festival_rows.js';
import {
  GIGS_AHEAD_DAYS, GIGS_DEFAULTS, GIGS_PAST_DAYS, GIGS_PERIODS, GIG_KINDS, GIG_SCENES, buildGigRows, filterGigRows,
  gigsCsv, gigsEmptyText, gigsQsString, hasActiveGigFilters, parseGigsQs, placeOptions, sortGigRows,
} from '../gigs_filters.js';
import { gigRowHtml, gigsTableHtml, pinnedFiltersHtml } from './gigs_rows.js';

const ROWS_FIRST = 50;     // 처음 보이는 줄 수 ('더 보기'로 50줄씩)
const GENRES_SHOWN = 30;   // 장르 고르기 목록 길이
const CAND_LIMIT = 300;    // 후보 = 지금 점수 상위 300
const DAY_MS = 86400000;
const addDays = (iso, n) => new Date(Date.parse(`${iso}T00:00:00Z`) + n * DAY_MS).toISOString().slice(0, 10);

const hashQuery = () => String(window.location.hash || '').split('?')[1] || '';

/** 자료 한 번에 받기 — 하나가 실패해도 나머지로 그린다 */
async function loadGigsData() {
  const [vp, fp, distText, cands] = await Promise.all([
    loadVenueProfiles().catch(() => null),
    loadFestivalProfiles().catch(() => null),
    fetchText('lab/data/venue_districts.csv', true).catch(() => ''),
    queryCandidates({ limit: CAND_LIMIT }).catch(() => []),
  ]);
  const asOf = appState.dataEnd || vp?.as_of || fp?.as_of || '';
  const gigRows = asOf ? await queryGigsAround(asOf, GIGS_PAST_DAYS, GIGS_AHEAD_DAYS) : [];
  const festItems = asOf ? festivalItemsInRange(fp, addDays(asOf, -GIGS_PAST_DAYS), addDays(asOf, GIGS_AHEAD_DAYS)) : [];
  const venues = vp?.venues || {};
  const distIdx = districtIndex(distText ? parseCsvObjects(distText) : []);
  const placeMemo = new Map();
  const placeOf = (name) => {
    if (!placeMemo.has(name)) placeMemo.set(name, venuePlaceOf({ name, city: venues[name]?.city }, distIdx, sidoOfCity));
    return placeMemo.get(name);
  };
  return {
    asOf,
    rows: buildGigRows(gigRows, festItems),
    venueInfo: new Map(Object.entries(venues)),
    venueName: name => venues[name]?.display_name || name,
    cityOf: name => String(venues[name]?.city || ''),
    festName: key => fp?.festivals?.[key]?.label || key,
    placeOf,
    candRank: new Map((cands || []).map((r, i) => [r.team_key, { rank: Number(r.rank) || i + 1 }])),
  };
}

const optHtml = (value, label, n, cur) => `<option value="${escapeHtml(value)}"${cur === value ? ' selected' : ''}>${escapeHtml(label)}${n !== undefined ? ` (${fmtInt(n)})` : ''}</option>`;
const radioHtml = (name, value, label, n, cur, tip = '') => `<label class="vl-check"${tip ? ` title="${escapeHtml(tip)}"` : ''}><input type="radio" name="${name}" value="${escapeHtml(value)}" data-gg-${name}${cur === value ? ' checked' : ''}> <span>${escapeHtml(label)}</span>${n !== undefined ? `<span class="vl-f-n">${fmtInt(n)}</span>` : ''}</label>`;

/** 왼쪽 필터 — 한 줄에 하나씩(공연장 목록과 같은 vl- 틀). 숫자 = 그 칸만 바꿨을 때 나올 줄 수 */
function sidebarHtml(st, data) {
  const count = patch => filterGigRows(data.rows, { ...st, ...patch }, data).length;
  const inPeriod = filterGigRows(data.rows, { ...GIGS_DEFAULTS, period: st.period }, data);
  const places = placeOptions(filterGigRows(data.rows, { ...st, sido: '', gu: '' }, data), data.placeOf, st.sido);
  const genres = genreOptions(inPeriod).slice(0, GENRES_SHOWN);
  const genreList = st.genre && !genres.includes(st.genre) ? [st.genre, ...genres] : genres;
  return `
    <form class="vl-filter" role="search" aria-label="공연 일정 거르기" data-gg-form>
      ${pinnedFiltersHtml(st, data)}
      <div class="vl-f">
        <label class="vl-f-lbl" for="ggQ">검색어</label>
        <input id="ggQ" type="search" class="input" data-gg-q value="${escapeHtml(st.q)}" placeholder="팀·공연장·페스티벌 이름" autocomplete="off">
      </div>
      <fieldset class="vl-f">
        <legend class="vl-f-lbl">기간</legend>
        ${Object.entries(GIGS_PERIODS).map(([k, p]) => radioHtml('period', k, p.label, count({ period: k }), st.period, p.tip)).join('')}
      </fieldset>
      <fieldset class="vl-f">
        <legend class="vl-f-lbl">종류</legend>
        ${radioHtml('kind', '', '모든 일정', count({ kind: '' }), st.kind)}
        ${Object.entries(GIG_KINDS).map(([k, label]) => radioHtml('kind', k, label, count({ kind: k }), st.kind)).join('')}
      </fieldset>
      <div class="vl-f">
        <label class="vl-f-lbl" for="ggSido">지역</label>
        <select id="ggSido" class="select" data-gg-sido>
          <option value="">모든 시·도</option>
          ${places.sidos.map(o => optHtml(o.value, o.value, o.n, st.sido)).join('')}
        </select>
        <select class="select" data-gg-gu aria-label="시·군·구"${st.sido ? '' : ' disabled'}>
          <option value="">${st.sido ? `${escapeHtml(st.sido)} 전체` : '시·도를 먼저 고르세요'}</option>
          ${places.gus.map(o => optHtml(o.value, o.value, o.n, st.gu)).join('')}
        </select>
      </div>
      <div class="vl-f">
        <label class="vl-f-lbl" for="ggSize">공연장 크기</label>
        <select id="ggSize" class="select" data-gg-size>
          <option value="">모든 크기</option>
          ${Object.keys(VENUE_SIZE).map(k => `<option value="${k}" title="${escapeHtml(venueSizeTip(k))}"${st.size === k ? ' selected' : ''}>${escapeHtml(venueSizeLabel(k))} (${fmtInt(count({ size: k }))})</option>`).join('')}
        </select>
      </div>
      <fieldset class="vl-f">
        <legend class="vl-f-lbl">인디·대형</legend>
        ${radioHtml('scene', '', '모두', count({ scene: '' }), st.scene)}
        ${Object.entries(GIG_SCENES).map(([k, label]) => radioHtml('scene', k, label, count({ scene: k }), st.scene)).join('')}
      </fieldset>
      <div class="vl-f">
        <label class="vl-f-lbl" for="ggGenre">장르</label>
        <select id="ggGenre" class="select" data-gg-genre>
          <option value="">모든 장르</option>
          ${genreList.map(g => optHtml(g, g, undefined, st.genre)).join('')}
        </select>
      </div>
      <div class="vl-f">
        <label class="vl-check" title="지금 점수 상위 ${CAND_LIMIT} 신인이 한 팀이라도 서는 공연만"><input type="checkbox" data-gg-cand${st.cand ? ' checked' : ''}> <span>우리 후보 출연만</span><span class="vl-f-n">${fmtInt(count({ cand: true }))}</span></label>
        <label class="vl-check" title="공연장 이름 대신 인스타 기획·레이블 계정(@…)만 적힌 공연 — 공연장 목록처럼 기본으로 숨김"><input type="checkbox" data-gg-acct${st.acct ? ' checked' : ''}> <span>계정으로만 적힌 공연도 보기</span><span class="vl-f-n">${fmtInt(count({ acct: true }) - count({ acct: false }))}</span></label>
      </div>
      ${hasActiveGigFilters(st) ? '<button type="button" class="btn btn-sm vl-reset" data-gg-reset>조건 모두 지우기</button>' : ''}
    </form>`;
}

function moreRowHtml(shownN, total) {
  return total > shownN
    ? `<div class="more-row"><span>${fmtInt(shownN)} / ${fmtInt(total)}건</span><button type="button" class="btn btn-sm" data-gg-more="1">${fmtInt(Math.min(ROWS_FIRST, total - shownN))}건 더 보기</button></div>`
    : '';
}

/** 결과 머리 — 'N건 · 우리 후보 M팀 출연' + CSV 내려받기 */
function resultsHeadHtml(list, candRank) {
  const cands = new Set(list.flatMap(r => r.teams.filter(t => candRank.has(t.key)).map(t => t.key)));
  return `
    <div class="vl-results-head">
      <p class="vl-count"><strong>${fmtInt(list.length)}건</strong>${cands.size ? ` <span class="muted">· 우리 후보 ${fmtInt(cands.size)}팀 출연</span>` : ''}</p>
      <button type="button" class="btn btn-sm" data-gg-csv${list.length ? '' : ' disabled'}>CSV 내려받기</button>
    </div>`;
}

/** 공연 일정 화면 — 다시 불려도 손잡이가 겹치지 않게 root 안에 새 칸을 만들어 그 안에만 그린다 */
export async function renderGigsPage(target) {
  target.innerHTML = '<div class="gg-page"><div class="vl-page-head"><div><h1 class="vl-title">공연 일정</h1></div></div><p class="small muted">공연 기록을 불러오는 중…</p></div>';
  const root = target.querySelector('.gg-page');
  const data = await loadGigsData();
  if (!root.isConnected) return;   // 기다리는 사이 다른 화면으로 옮겨 감
  if (!data.asOf) {
    root.innerHTML = `<section class="block">${naCell('기준일을 몰라 공연 일정을 그릴 수 없어요', { block: true })}</section>`;
    return;
  }
  let st = { ...parseGigsQs(hashQuery()), limit: ROWS_FIRST };
  let lastList = [];

  const writeUrl = () => {
    const qs = gigsQsString(st);
    const base = String(window.location.hash || '#/gigs').split('?')[0] || '#/gigs';
    const next = qs ? `${base}?${qs}` : base;
    if (next !== window.location.hash) window.history.replaceState(null, '', next);
  };

  const paint = () => {
    lastList = sortGigRows(filterGigRows(data.rows, st, data), st.period);
    const shown = lastList.slice(0, st.limit);
    const updated = updatedLine(appState.meta);
    const sideOpen = window.innerWidth >= 900;   // 휴대폰은 필터를 접어 두고 결과부터
    root.innerHTML = `
      <div class="vl-page-head">
        <div>
          <h1 class="vl-title">공연 일정</h1>
          <p class="small muted vl-updated">${escapeHtml([updated, `기준 ${data.asOf}`].filter(Boolean).join(' · '))}</p>
        </div>
      </div>
      <div class="vl-layout">
        <details class="vl-side"${sideOpen ? ' open' : ''}>
          <summary class="vl-side-sum">조건 고르기</summary>
          ${sidebarHtml(st, data)}
        </details>
        <section class="block vl-results" aria-label="공연 일정 목록">
          ${resultsHeadHtml(lastList, data.candRank)}
          ${shown.length ? gigsTableHtml(shown, data) : `<p class="small muted vl-empty">${escapeHtml(gigsEmptyText(st))}</p>`}
          ${moreRowHtml(shown.length, lastList.length)}
          <p class="small muted">공연 = 우리가 모은 공연 기록(KOPIS·인스타·인디스트리트 등, 같은 날·같은 공연장은 한 줄) · 페스티벌 = 라인업 표·페스티벌라이프 목록 · 후보 = 지금 점수 상위 ${fmtInt(CAND_LIMIT)} 신인(이름 뒤 #순위)</p>
        </section>
      </div>`;
    writeUrl();
  };

  // '더 보기': 이미 그린 줄은 두고 다음 50줄만 붙인다
  const appendMore = () => {
    const tbody = root.querySelector('.gg-table tbody');
    const from = st.limit;
    const to = Math.min(lastList.length, from + ROWS_FIRST);
    if (!tbody || to <= from) return;
    tbody.insertAdjacentHTML('beforeend', lastList.slice(from, to).map(r => gigRowHtml(r, data)).join(''));
    st.limit = to;
    const oldMore = root.querySelector('.more-row');
    const html = moreRowHtml(to, lastList.length);
    if (oldMore && html) oldMore.outerHTML = html; else oldMore?.remove();
    const nextBtn = root.querySelector('[data-gg-more]');
    if (nextBtn) nextBtn.focus(); else tbody.children[from]?.querySelector('a')?.focus();
  };

  const downloadCsv = () => {
    const { headers, body } = gigsCsv(lastList, data);
    exportTableToCsv(`공연일정_${data.asOf}_${st.period}.csv`, headers, body);
  };

  const repaint = (focusSel) => {
    st.limit = ROWS_FIRST;
    paint();
    if (focusSel) root.querySelector(focusSel)?.focus();
  };

  root.addEventListener('click', (e) => {
    if (e.target.closest('[data-gg-reset]')) { st = { ...GIGS_DEFAULTS, limit: ROWS_FIRST }; repaint('#ggQ'); return; }
    if (e.target.closest('[data-gg-more]')) { appendMore(); return; }
    const pin = e.target.closest('[data-gg-unpin]');
    if (pin) { st = { ...st, [pin.dataset.ggUnpin]: '' }; repaint('#ggQ'); return; }
    if (e.target.closest('[data-gg-csv]')) downloadCsv();
  });
  root.addEventListener('submit', e => e.preventDefault());
  root.addEventListener('change', (e) => {
    const el = e.target;
    if (el.matches('[data-gg-sido]')) { st = { ...st, sido: el.value, gu: '' }; return repaint('[data-gg-sido]'); }
    if (el.matches('[data-gg-gu]')) { st = { ...st, gu: el.value }; return repaint('[data-gg-gu]'); }
    if (el.matches('[data-gg-period]')) { st = { ...st, period: el.value }; return repaint(`[data-gg-period][value="${el.value}"]`); }
    if (el.matches('[data-gg-kind]')) { st = { ...st, kind: el.value }; return repaint(`[data-gg-kind][value="${el.value}"]`); }
    if (el.matches('[data-gg-scene]')) { st = { ...st, scene: el.value }; return repaint(`[data-gg-scene][value="${el.value}"]`); }
    if (el.matches('[data-gg-size]')) { st = { ...st, size: el.value }; return repaint('[data-gg-size]'); }
    if (el.matches('[data-gg-genre]')) { st = { ...st, genre: el.value }; return repaint('[data-gg-genre]'); }
    if (el.matches('[data-gg-cand]')) { st = { ...st, cand: el.checked }; return repaint('[data-gg-cand]'); }
    if (el.matches('[data-gg-acct]')) { st = { ...st, acct: el.checked }; return repaint('[data-gg-acct]'); }
    return undefined;
  });
  let qTimer = null;
  root.addEventListener('input', (e) => {
    if (!e.target.matches('[data-gg-q]')) return;
    st = { ...st, q: e.target.value };
    clearTimeout(qTimer);
    qTimer = setTimeout(() => {
      const pos = e.target.selectionStart;
      repaint();
      const inp = root.querySelector('[data-gg-q]');
      inp?.focus();
      inp?.setSelectionRange(pos, pos);
    }, 250);
  });
  paint();
}

export { renderGigsPage as renderGigsView };
export default renderGigsPage;
