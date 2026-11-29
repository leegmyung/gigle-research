/**
 * 4-4 공연장 목록 탭 (2026-11-29 정리) — 왼쪽 필터(검색어 · 지역 시·도→시·군·구 · 크기 · 종류 인디/전체 · 장르 · 공간 · 다가오는 공연)
 * + 오른쪽 결과 표(공연장 이름 자체가 링크). 필터 상태는 주소(#/venues?…)에 남는다(venue_filters.js · state.js venueListQs).
 * 맨 위 '최근 업데이트 … · N시간 전'(meta.json generated_at). 보기 전환 [표 | 지도 | 씬].
 * 자료: venue_profiles.json (scripts/venue_profiles.py) · venue_districts.csv (시·군·구)
 */
import { appState } from '../state.js';
import { isInstaAccountName, matchesVenueQuery, UNKNOWN_TYPE, venueTypeLabel, venueTypeOptions, venueStatusBadge } from '../components/venue_info.js';
import { fetchText, groupUpcomingEvents, loadVenueProfiles, parseCsvObjects, queryCandidates, queryUpcomingGigs } from '../db.js';
import { isClosedVenue, soonCandidateStages, soonStagesHtml } from './venue_list_parts.js';
import { entityCellHtml } from '../components/entity_cell.js';
import { matchesVenueGenre, venueGenreOptions, venueGenreTags } from '../components/venue_genre.js';
import { alignMatrix, boundaryPaths, sidoOfCity } from '../components/region_map.js';
import {
  districtIndex, guOptions, matchesPlace, parseVenueFilters, placeOf, sidoOptions, updatedLine, venueFiltersToQs,
} from '../venue_filters.js';
import { loadKrMap } from './city_page.js';
import {
  escapeHtml, fmtInt, fmtNum, INFO_TIPS, infoTip, naCell,
} from '../ui.js';
import { monthBarsHtml } from '../viz_bars.js';
import { nextPage } from '../list_more.js';
import { venueSizeLabel, venueSizeTip } from '../easy_terms.js';
import { indieOr, mapOnlyNightsText } from '../venue_map_only.js';

const TIERS = ['S', 'M', 'L', 'XL', '?'];
// 크기 글자는 easy_terms.VENUE_SIZE 한 곳에서 (2026-11-29 용어 통일)
const TIER_LABEL = { S: venueSizeLabel('S'), M: venueSizeLabel('M'), L: venueSizeLabel('L'), XL: venueSizeLabel('XL'), '?': '크기 모름' };
const CARDS_FIRST = 24;
const MONTH_SCALE_MIN = 8; // 월별 막대 눈금 최소(공연일)
const SORTS = {
  discovery: { label: '발굴 주목도', fn: v => v.discovery?.score ?? -1 },
  nights12: { label: '최근 12개월 공연', fn: v => v.discovery?.nights_12m ?? sumLast12(v) },
  share: { label: '첫 출연 비율', fn: v => v.first_timer_share_1y ?? -1 },
  winners: { label: '나중에 상 받은 팀', fn: v => v.later_winners_total ?? 0 },
  name: { label: '이름', fn: v => shownName(v) },
};
// 필터 상태 = 주소(#/venues?…)와 같은 모양 — venue_filters.parseVenueFilters / venueFiltersToQs
let st = { ...parseVenueFilters(''), limit: CARDS_FIRST };
const SOON_DAYS = 14;   // '앞으로 14일 우리 후보가 서는 무대'

/** 보기 전환 [표 | 지도 | 씬] — 표·지도는 이 화면 안에서, 씬은 #/venues/network (정보 구조 v2 묶음 D) */
export function setVenueListMode(mode) {
  st.view = mode === 'map' ? 'map' : 'table';
}

export function renderVenueViewSwitch(active) {
  const cur = key => (active === key ? ' is-active' : '');
  const aria = key => (active === key ? ' aria-current="page"' : '');
  return `<nav class="vl-view-switch" aria-label="공연장 보기 전환">
    <a class="vl-view-btn${cur('table')}" href="#/venues/list" data-venue-view="table"${aria('table')}>표</a>
    <a class="vl-view-btn${cur('map')}" href="#/venues/list" data-venue-view="map"${aria('map')}>지도</a>
    <a class="vl-view-btn${cur('scene')}" href="#/venues/network"${aria('scene')}>씬</a>
  </nav>`;
}

/** 보기 전환 링크를 누르면 표·지도 상태를 먼저 정한다(같은 화면이면 onLocalChange 로 다시 그림, 아니면 링크가 이동) */
export function wireVenueViewSwitch(container, onLocalChange = null) {
  container.addEventListener('click', (e) => {
    const a = e.target.closest('[data-venue-view]');
    if (!a) return;
    setVenueListMode(a.dataset.venueView);
    if (onLocalChange) {
      e.preventDefault();
      onLocalChange();
    }
  });
}

/** 화면 이름 (venue_profiles.display_name — '[폐관]'·'(구. …)'·한영 병기를 뗀 이름, 키는 v.name 그대로) */
const shownName = v => v.display_name || v.name;

function tierKey(v) {
  const t = String(v.tier || '').toUpperCase();
  return TIERS.includes(t) ? t : '?';
}

function lastMonths(asOf, n = 12) {
  const [y, m] = String(asOf).split('-').map(Number);
  const out = [];
  for (let i = n - 1; i >= 0; i -= 1) {
    const d = new Date(Date.UTC(y, m - 1 - i, 1));
    out.push(d.toISOString().slice(0, 7));
  }
  return out;
}

function sumLast12(v) {
  return lastMonths(appState.dataEnd || '2026-11-28').reduce((s, ym) => s + (Number(v.monthly?.[ym]) || 0), 0);
}

let distIdx = new Map();   // 공연장 이름 → {sido, gu} (venue_districts.csv)
const place = v => placeOf(v, distIdx, sidoOfCity);

function matchesType(v) {
  if (!st.type) return true;
  return st.type === UNKNOWN_TYPE ? !v.type : v.type === st.type;
}

/** 숨김 조건(인스타 계정 표기·대형·폐업)만 — 필터 옆 숫자는 이것까지 거른 목록으로 센다 */
function baseVisible(v) {
  return (st.showAccounts || !isInstaAccountName(v.name))
    && (st.scope === 'all' || v.scene !== 'mainstream')   // 기본 = 인디 공연이 있었던 곳 (venue_profiles.scene)
    && (st.showClosed || !isClosedVenue(v));       // 폐업·휴업 표시 공연장은 기본 숨김
}

function filtered(all) {
  return all.filter(v => baseVisible(v)
    && matchesPlace(v, distIdx, st.sido, st.gu, sidoOfCity)
    && matchesVenueQuery(v, st.q)
    && matchesType(v)
    && matchesVenueGenre(v, st.genre)
    && (!st.sizes.size || st.sizes.has(tierKey(v)))
    && (!st.upcoming || Number(v.upcoming_nights) > 0));
}

const optHtml = (value, label, n, cur) => `<option value="${escapeHtml(value)}"${cur === value ? ' selected' : ''}>${escapeHtml(label)}${n !== undefined ? ` (${fmtInt(n)})` : ''}</option>`;

/** 왼쪽 필터 — 한 줄에 하나씩, 이름 위·고르기 아래로 정렬. 숫자 = 지금 숨김 조건(인디/전체·폐업) 안의 공연장 수 */
function sidebarHtml(all) {
  const base = all.filter(baseVisible);
  const inPlace = base.filter(v => matchesPlace(v, distIdx, st.sido, st.gu, sidoOfCity));
  const sidos = sidoOptions(base, distIdx, sidoOfCity);
  const gus = st.sido ? guOptions(base, distIdx, st.sido, sidoOfCity) : [];
  const sizeCounts = Object.fromEntries(TIERS.map(t => [t, inPlace.filter(v => tierKey(v) === t).length]));
  const indieN = all.filter(v => v.scene !== 'mainstream' && (st.showClosed || !isClosedVenue(v)) && (st.showAccounts || !isInstaAccountName(v.name))).length;
  const allN = all.filter(v => (st.showClosed || !isClosedVenue(v)) && (st.showAccounts || !isInstaAccountName(v.name))).length;
  const accounts = all.filter(v => isInstaAccountName(v.name)).length;
  const closed = all.filter(isClosedVenue).length;
  const upN = inPlace.filter(v => Number(v.upcoming_nights) > 0).length;
  const active = [st.q, st.sido, st.sizes.size, st.scope === 'all', st.genre, st.type, st.upcoming, st.showClosed, st.showAccounts].filter(Boolean).length;
  return `
    <form class="vl-filter" role="search" aria-label="공연장 거르기" data-vl-form>
      <div class="vl-f">
        <label class="vl-f-lbl" for="vlQ">검색어</label>
        <input id="vlQ" type="search" class="input" data-vl-q value="${escapeHtml(st.q)}" placeholder="이름·별칭(한/영)" autocomplete="off">
      </div>
      <div class="vl-f">
        <label class="vl-f-lbl" for="vlSido">지역</label>
        <select id="vlSido" class="select" data-vl-sido>
          <option value="">모든 시·도</option>
          ${sidos.filter(o => o.value).map(o => optHtml(o.value, o.value, o.n, st.sido)).join('')}
        </select>
        <select class="select" data-vl-gu aria-label="시·군·구"${st.sido ? '' : ' disabled'}>
          <option value="">${st.sido ? `${escapeHtml(st.sido)} 전체` : '시·도를 먼저 고르세요'}</option>
          ${gus.filter(o => o.value).map(o => optHtml(o.value, o.value, o.n, st.gu)).join('')}
        </select>
      </div>
      <fieldset class="vl-f">
        <legend class="vl-f-lbl">크기</legend>
        ${TIERS.map(t => `<label class="vl-check" title="${escapeHtml(t === '?' ? '공연장 크기 자료 없음' : venueSizeTip(t))}"><input type="checkbox" data-vl-size="${t}"${st.sizes.has(t) ? ' checked' : ''}> <span>${TIER_LABEL[t]}</span><span class="vl-f-n">${fmtInt(sizeCounts[t])}</span></label>`).join('')}
      </fieldset>
      <fieldset class="vl-f">
        <legend class="vl-f-lbl">종류</legend>
        <label class="vl-check" title="후보·수상 팀 공연이 있었거나 소형·중형인 공연장"><input type="radio" name="vlScope" value="indie" data-vl-scope${st.scope === 'indie' ? ' checked' : ''}> <span>인디 공연장</span><span class="vl-f-n">${fmtInt(indieN)}</span></label>
        <label class="vl-check" title="대형·대중 공연장(KOPIS 대형 홀 등)까지"><input type="radio" name="vlScope" value="all" data-vl-scope${st.scope === 'all' ? ' checked' : ''}> <span>대형까지 전체</span><span class="vl-f-n">${fmtInt(allN)}</span></label>
      </fieldset>
      <div class="vl-f">
        <label class="vl-f-lbl" for="vlGenre">장르</label>
        <select id="vlGenre" class="select" data-vl-genre>
          <option value="">모든 장르</option>
          ${venueGenreOptions(base).map(o => optHtml(o.value, o.label, o.n, st.genre)).join('')}
        </select>
      </div>
      <div class="vl-f">
        <label class="vl-f-lbl" for="vlType">공간</label>
        <select id="vlType" class="select" data-vl-type>
          <option value="">모든 공간</option>
          ${venueTypeOptions(base).map(o => optHtml(o.value, o.label, o.n, st.type)).join('')}
        </select>
      </div>
      <div class="vl-f">
        <label class="vl-check"><input type="checkbox" data-vl-upcoming${st.upcoming ? ' checked' : ''}> <span>다가오는 공연 있음</span><span class="vl-f-n">${fmtInt(upN)}</span></label>
        ${closed ? `<label class="vl-check" title="공연장 목록에 폐업·휴업으로 표시된 곳 — 기본으로 숨김"><input type="checkbox" data-vl-closed${st.showClosed ? ' checked' : ''}> <span>폐업·휴업도 보기</span><span class="vl-f-n">${fmtInt(closed)}</span></label>` : ''}
        ${accounts ? `<label class="vl-check" title="공연장 이름 대신 인스타 기획·레이블 계정이 적힌 표기 — 공연장이 아니라 기본으로 숨김"><input type="checkbox" data-vl-accounts${st.showAccounts ? ' checked' : ''}> <span>인스타 계정 표기도 보기</span><span class="vl-f-n">${fmtInt(accounts)}</span></label>` : ''}
      </div>
      ${active ? '<button type="button" class="btn btn-sm vl-reset" data-vl-reset>조건 모두 지우기</button>' : ''}
    </form>`;
}

let vlMapGeo = null; // 시·도 경계(app/data/kr_sido.json) — 처음 그릴 때 받아 두고 다시 씀
let vlMapSeq = 0;

/** 위경도 → SVG 좌표(위도 36도 기준 경도 줄임). 고른 점들 범위에 맞춤. 밑에 시·도 경계(components/region_map.js)를 깐다 */
function mapHtml(list) {
  const hasNum = x => x !== null && x !== undefined && x !== '' && Number.isFinite(Number(x)); // Number(null) 은 0 이라 따로 거름
  const pts = list.filter(v => hasNum(v.lat) && hasNum(v.lon));
  if (!pts.length) return '<p class="small muted vl-map-empty">좌표가 있는 공연장이 없어요.</p>';
  const W = 320;
  const H = 360;
  const PAD = 18;
  const k = Math.cos((36 * Math.PI) / 180);
  const xs = pts.map(v => Number(v.lon) * k);
  const ys = pts.map(v => Number(v.lat));
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const span = Math.max(x1 - x0, y1 - y0, 0.02);
  const scale = (Math.min(W, H) - PAD * 2) / span;
  const px = v => PAD + (Number(v.lon) * k - x0) * scale;
  const py = v => H - PAD - (Number(v.lat) - y0) * scale;
  const toXY = (lon, lat) => [PAD + (lon * k - x0) * scale, H - PAD - (lat - y0) * scale];
  const bgId = `vlMapBg${(vlMapSeq += 1)}`;
  const bgHtml = geo => `<g transform="matrix(${alignMatrix(toXY).map(n => n.toFixed(4)).join(' ')})">${boundaryPaths(geo)
    .map(b => `<path class="vl-map-region" d="${b.d}"><title>${escapeHtml(b.full)}</title></path>`).join('')}</g>`;
  if (!vlMapGeo) {
    loadKrMap().then(geo => {
      vlMapGeo = geo;
      const el = geo && document.getElementById(bgId);
      if (el) el.innerHTML = bgHtml(geo);
    }).catch(() => { /* 경계가 없어도 점 지도는 그대로 */ });
  }
  const dots = pts
    .sort((a, b) => (a.discovery?.score ?? 0) - (b.discovery?.score ?? 0))
    .map(v => {
      const r = 3 + Math.min(6, Math.sqrt(Number(v.discovery?.nights_12m) || 0) / 2.2);
      return `<a href="#/venue/${encodeURIComponent(v.name)}" aria-label="${escapeHtml(shownName(v))}"><circle class="vl-dot tier-${tierKey(v) === '?' ? 'u' : tierKey(v).toLowerCase()}" cx="${px(v).toFixed(1)}" cy="${py(v).toFixed(1)}" r="${r.toFixed(1)}"><title>${escapeHtml(`${shownName(v)} · ${v.city || ''} · ${TIER_LABEL[tierKey(v)]}${v.discovery?.score !== undefined ? ` · 주목도 ${fmtNum(v.discovery.score, 1)}` : ''}`)}</title></circle></a>`;
    }).join('');
  const noGeo = list.length - pts.length;
  return `
    <figure class="vl-map">
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="공연장 위치 점 지도 (${fmtInt(pts.length)}곳)"><g class="vl-map-bg" id="${bgId}" aria-hidden="true">${vlMapGeo ? bgHtml(vlMapGeo) : ''}</g>${dots}</svg>
      <figcaption class="small muted">점 = 공연장(크기 = 최근 12개월 공연일, 색 = 공연장 크기) · 바탕 = 시·도 경계(Natural Earth)${noGeo ? ` · 좌표 없는 ${fmtInt(noGeo)}곳 빠짐` : ''}</figcaption>
    </figure>`;
}

function venueMonthBarsHtml(v, months) {
  // 그림 규칙: viz_bars.js (값 축 0부터 · 최근 달만 주인공 색). 눈금 최소 MONTH_SCALE_MIN — 한 달 1~2회뿐인 곳이 꽉 찬 막대로 보이지 않게
  const vals = months.map(ym => Number(v.monthly?.[ym]) || 0);
  return monthBarsHtml({ months, vals, label: '월별 공연일', wrapCls: 'vl-months', barCls: 'vl-month', scaleMin: MONTH_SCALE_MIN });
}

function cardHtml(v, months) {
  const share = v.first_timer_share_1y;
  const disc = v.discovery?.score;
  return `
    <li class="vl-card">
      <div class="vl-card-head">
        <a class="vl-card-name" href="#/venue/${encodeURIComponent(v.name)}">${escapeHtml(shownName(v))}</a>${venueStatusBadge(v, escapeHtml)}
        <span class="vl-card-disc" title="발굴 주목도 0~100">${disc !== undefined && disc !== null ? fmtNum(disc, 1) : '—'}</span>
      </div>
      <div class="vl-card-meta small muted">
        ${escapeHtml(placeText(v))} · ${TIER_LABEL[tierKey(v)]}${v.capacity ? ` (수용 약 ${fmtInt(v.capacity)}명)` : ''} · <span title="${escapeHtml(v.type_basis || '종류 근거 없음')}">${escapeHtml(venueTypeLabel(v))}</span>
        ${Number(v.upcoming_nights) > 0 ? `<span class="venue-upcoming-pill">예정 ${fmtInt(v.upcoming_nights)}일</span>` : ''}
      </div>
      ${v.genres?.length ? `<div class="vl-card-genres">${venueGenreTags(v, escapeHtml)}</div>` : ''}
      ${venueMonthBarsHtml(v, months)}
      <div class="vl-card-kpis small">
        ${mapOnlyNightsText(v) ? `<span><strong>${escapeHtml(mapOnlyNightsText(v))}</strong></span>` : `<span>12개월 <strong>${fmtInt(v.discovery?.nights_12m ?? sumLast12(v))}</strong>일</span>`}
        <span>첫 출연 <strong>${share !== null && share !== undefined ? `${Math.round(share * 100)}%` : '—'}</strong></span>
        <span>수상·선정 전 ${indieOr(v, `<strong>${fmtInt(v.later_winners_total || 0)}</strong>팀`)}</span>
      </div>
    </li>`;
}

/** 마지막 열 = 지금 정렬 기준 값 (기본 발굴 주목도) — 열을 줄여 오른쪽이 잘리지 않게 (2026-11-29) */
const METRIC = {
  discovery: { label: '발굴 주목도', tip: () => infoTip('발굴 주목도', INFO_TIPS.venue_discovery, { compact: true }), cell: v => (v.discovery?.score !== undefined && v.discovery?.score !== null ? `<strong>${fmtNum(v.discovery.score, 1)}</strong>` : '—') },
  share: { label: '첫 무대 신인', tip: () => infoTip('첫 무대 신인 비율', INFO_TIPS.first_timer_share, { compact: true }), cell: v => (v.first_timer_share_1y !== null && v.first_timer_share_1y !== undefined ? `<strong>${Math.round(v.first_timer_share_1y * 100)}%</strong>` : '—') },
  winners: { label: '수상·선정 전', tip: () => infoTip('수상·선정 전에 선 팀', INFO_TIPS.venue_pre_outcome, { compact: true }), cell: v => indieOr(v, `<strong>${fmtInt(v.later_winners_total || 0)}팀</strong>`) },
};
const metricOf = () => METRIC[st.sort] || METRIC.discovery;

const placeText = (v) => { const p = place(v); return p.sido ? `${p.sido}${p.gu ? ` ${p.gu}` : ''}` : (v.city || '지역 모름'); };

/** 결과 표 한 줄 — 공연장 이름 자체가 링크(옆 단추·아이콘 없음). 이름 아래: 공간 · 장르 · 다가오는 공연 */
function rowHtml(v, months) {
  const up = Number(v.upcoming_nights) > 0 ? `<span class="vl-up">다가오는 공연 ${fmtInt(v.upcoming_nights)}일</span>` : '';
  const typeTxt = v.type ? `<span title="${escapeHtml(v.type_basis || '종류 근거')}">${escapeHtml(venueTypeLabel(v))}</span>` : '';
  return `
    <tr>
      <td data-label="공연장" class="col-name">${entityCellHtml({
        name: `<a href="#/venue/${encodeURIComponent(v.name)}"><strong>${escapeHtml(shownName(v))}</strong></a>`,
        title: shownName(v),
        sub: `${venueStatusBadge(v, escapeHtml)}${[typeTxt, venueGenreTags(v, escapeHtml), up].filter(Boolean).join('<span class="vl-sep" aria-hidden="true">·</span>')}`,
      })}</td>
      <td class="col-fit" data-label="지역">${escapeHtml(placeText(v))}</td>
      <td class="col-fit" data-label="크기" title="${escapeHtml(`${tierKey(v) === '?' ? '공연장 크기 자료 없음' : venueSizeTip(tierKey(v))}${v.capacity ? ` · 이곳 수용 약 ${fmtInt(v.capacity)}명` : ''}`)}">${TIER_LABEL[tierKey(v)]}</td>
      <td data-label="최근 12개월" class="col-fit"><div class="vl-row-months">${venueMonthBarsHtml(v, months)}<span class="small muted vl-row-nights">${mapOnlyNightsText(v) ? escapeHtml(mapOnlyNightsText(v)) : `${fmtInt(v.discovery?.nights_12m ?? sumLast12(v))}일`}</span></div></td>
      <td class="num" data-label="${escapeHtml(metricOf().label)}">${metricOf().cell(v)}</td>
    </tr>`;
}

function moreRowHtml(shownN, total) {
  return total > shownN
    ? `<div class="more-row"><span>${fmtInt(shownN)} / ${fmtInt(total)}곳</span><button type="button" class="btn btn-sm" data-vl-more="1">${fmtInt(Math.min(CARDS_FIRST, total - shownN))}곳 더 보기</button></div>`
    : '';
}

/** 공연장 목록 화면(#/venues · #/venues/list) — 제목·보기 전환 + 목록 */
export async function renderVenueListPage(root) {
  root.innerHTML = '<div id="venueListHost"></div>';
  await renderVenueListTab(root.querySelector('#venueListHost'));
}

/** @param {HTMLElement} host */
export async function renderVenueListTab(host) {
  const [vp, distText] = await Promise.all([
    loadVenueProfiles(),
    fetchText('lab/data/venue_districts.csv', true).catch(() => ''),
  ]);
  distIdx = districtIndex(distText ? parseCsvObjects(distText) : []);
  st = { ...parseVenueFilters(appState.venueListQs || ''), limit: CARDS_FIRST };   // 주소(#/venues?…)의 필터로 시작
  if (!vp?.venues) {
    host.innerHTML = `<section class="block">${naCell('공연장 프로필(venue_profiles.json)이 아직 없어요', { block: true })}</section>`;
    return;
  }
  const all = Object.entries(vp.venues).map(([name, v]) => ({ name, ...v }));
  const months = lastMonths(vp.as_of || appState.dataEnd || '2026-11-28');

  // 앞으로 14일 우리 후보가 서는 무대 — 목록을 먼저 그리고, 후보·예정 공연을 다 받으면 이 칸만 채운다
  const asOf = vp.as_of || appState.dataEnd || '';
  let soonInner = '<p class="small muted">불러오는 중…</p>';
  const soonBlock = () => `
      <section class="block vl-soon" id="vlSoonBlock">
        <div class="block-head"><h2>앞으로 ${fmtInt(SOON_DAYS)}일, 우리 후보가 서는 무대</h2><span class="block-meta">후보 순위가 높은 무대 먼저 · 후보 = 지금 점수 상위 300 신인</span></div>
        ${soonInner}
      </section>`;
  if (asOf) {
    Promise.all([queryCandidates({ limit: 300 }), queryUpcomingGigs({ asOf, days: SOON_DAYS })]).then(([cands, gigs]) => {
      const rankMap = new Map(cands.map((r, i) => [r.team_key, { rank: i + 1, score: r.score, display_name: r.display_name || r.team_key, primary_genre: r.primary_genre || '' }]));
      const items = soonCandidateStages(groupUpcomingEvents(gigs, rankMap), asOf, SOON_DAYS);
      soonInner = items.length ? soonStagesHtml(items, { profiles: vp.venues })
        : naCell(`앞으로 ${SOON_DAYS}일 안에 지금 후보가 서는 예정 공연이 아직 없어요`, { block: true });
      const el = host.querySelector('#vlSoonBlock');
      if (el) el.outerHTML = soonBlock();
    }).catch(() => {
      soonInner = naCell('예정 공연을 불러오지 못했어요', { block: true });
      const el = host.querySelector('#vlSoonBlock');
      if (el) el.outerHTML = soonBlock();
    });
  }

  let lastList = [];   // 마지막으로 그린 조건의 전체 목록 — '더 보기'는 이 뒤를 붙이기만 함
  const paint = () => {
    const list = filtered(all).sort((a, b) => {
      const fn = SORTS[st.sort]?.fn || SORTS.discovery.fn;
      const va = fn(a);
      const vb = fn(b);
      return st.sort === 'name' ? String(va).localeCompare(String(vb)) : (vb - va) || shownName(a).localeCompare(shownName(b));
    });
    lastList = list;
    const shown = list.slice(0, st.limit);
    const more = moreRowHtml(shown.length, list.length);
    const empty = '<p class="small muted vl-empty">조건에 맞는 공연장이 없어요. 왼쪽 조건을 줄여 보세요.</p>';
    const tableHtml = shown.length ? `
      <div class="table-wrap">
        <table class="data-table stack-table vl-table">
          <thead><tr><th>공연장</th><th class="col-fit">지역</th><th class="col-fit">크기</th><th>최근 12개월${infoTip('최근 12개월 공연', INFO_TIPS.venue_nights_12m, { compact: true })}</th><th class="num">${escapeHtml(metricOf().label)}${metricOf().tip()}</th></tr></thead>
          <tbody>${shown.map(v => rowHtml(v, months)).join('')}</tbody>
        </table>
      </div>` : empty;
    const updated = updatedLine(appState.meta);
    const sideOpen = typeof window === 'undefined' || window.innerWidth >= 900;   // 휴대폰은 필터를 접어 두고 결과부터
    host.innerHTML = `
      <div class="vl-page-head">
        <div>
          <h1 class="vl-title">공연장</h1>
          <p class="small muted vl-updated">${updated ? `${escapeHtml(updated)} · ` : ''}기준 ${escapeHtml(vp.as_of || '')}</p>
        </div>
        ${renderVenueViewSwitch(st.view)}
      </div>
      <div class="vl-layout">
        <details class="vl-side"${sideOpen ? ' open' : ''}>
          <summary class="vl-side-sum">조건 고르기</summary>
          ${sidebarHtml(all)}
        </details>
        <section class="block vl-results" aria-label="공연장 목록">
          <div class="vl-results-head">
            <p class="vl-count"><strong>${fmtInt(list.length)}곳</strong> <span class="muted">/ 전체 ${fmtInt(all.length)}곳</span></p>
            <label class="vl-sort"><span class="small muted">정렬</span>
              <select class="select" data-vl-sort aria-label="정렬">
                ${Object.entries(SORTS).map(([k, x]) => `<option value="${k}"${st.sort === k ? ' selected' : ''}>${x.label}</option>`).join('')}
              </select>
            </label>
          </div>
          ${st.view === 'map' ? `
            <div class="vl-body">
              ${mapHtml(list)}
              <div class="vl-cards-wrap">${shown.length ? `<ul class="vl-cards">${shown.map(v => cardHtml(v, months)).join('')}</ul>` : empty}${more}</div>
            </div>` : `${tableHtml}${more}`}
        </section>
      </div>
      ${asOf ? soonBlock() : ''}`;
    writeUrl();
  };

  /** 필터 상태를 주소에 남긴다 — 화면을 다시 그리지 않게 replaceState (state.js 가 venueListQs 로 다시 읽음) */
  const writeUrl = () => {
    appState.venueListQs = venueFiltersToQs(st);
    const base = String(window.location.hash || '#/venues').split('?')[0];
    const next = appState.venueListQs ? `${base}?${appState.venueListQs}` : base;
    if (next !== window.location.hash) window.history.replaceState(null, '', next);
  };

  // '더 보기': 이미 그린 줄은 두고 다음 24곳만 붙인다 (예전엔 전체를 다시 그려 1,000곳쯤에서 한 번에 1초 넘게 걸림)
  const appendMore = () => {
    const { from, to } = nextPage(lastList.length, st.limit, CARDS_FIRST);
    const target = st.view === 'map' ? host.querySelector('.vl-cards') : host.querySelector('.vl-table tbody');
    if (!target || to <= from) { st.limit = to; paint(); return; }
    target.insertAdjacentHTML('beforeend', lastList.slice(from, to).map(v => (st.view === 'map' ? cardHtml(v, months) : rowHtml(v, months))).join(''));
    st.limit = to;
    const oldMore = host.querySelector('.more-row');
    const html = moreRowHtml(to, lastList.length);
    if (oldMore && html) oldMore.outerHTML = html; else oldMore?.remove();
    const nextBtn = host.querySelector('[data-vl-more]');
    if (nextBtn) nextBtn.focus();
    else target.children[from]?.querySelector('a')?.focus();   // 마지막 묶음이면 새로 붙은 첫 줄로
  };

  wireVenueViewSwitch(host, () => { st.limit = CARDS_FIRST; paint(); });
  const repaint = (focusSel) => {
    st.limit = CARDS_FIRST;
    paint();
    if (focusSel) host.querySelector(focusSel)?.focus();
  };
  host.addEventListener('click', (e) => {
    if (e.target.closest('[data-vl-reset]')) {
      st = { ...parseVenueFilters(''), view: st.view, limit: CARDS_FIRST };
      repaint('#vlQ');
      return;
    }
    if (e.target.closest('[data-vl-more]')) appendMore();
  });
  host.addEventListener('submit', e => e.preventDefault());
  host.addEventListener('change', (e) => {
    const el = e.target;
    if (el.matches('[data-vl-sido]')) { st.sido = el.value; st.gu = ''; return repaint('[data-vl-sido]'); }
    if (el.matches('[data-vl-gu]')) { st.gu = el.value; return repaint('[data-vl-gu]'); }
    if (el.matches('[data-vl-size]')) {
      const t = el.dataset.vlSize;
      st.sizes = new Set(st.sizes);
      if (el.checked) st.sizes.add(t); else st.sizes.delete(t);
      return repaint(`[data-vl-size="${t}"]`);
    }
    if (el.matches('[data-vl-scope]')) { st.scope = el.value === 'all' ? 'all' : 'indie'; return repaint(`[data-vl-scope][value="${st.scope}"]`); }
    if (el.matches('[data-vl-type]')) st.type = el.value;
    else if (el.matches('[data-vl-genre]')) st.genre = el.value;
    else if (el.matches('[data-vl-accounts]')) st.showAccounts = el.checked;
    else if (el.matches('[data-vl-closed]')) st.showClosed = el.checked;
    else if (el.matches('[data-vl-sort]')) st.sort = el.value;
    else if (el.matches('[data-vl-upcoming]')) st.upcoming = el.checked;
    else return;
    const key = [...el.attributes].find(a => a.name.startsWith('data-vl-'))?.name;
    repaint(key ? `[${key}]` : null);
  });
  let qTimer = null;
  host.addEventListener('input', (e) => {
    if (!e.target.matches('[data-vl-q]')) return;
    st.q = e.target.value;
    clearTimeout(qTimer);
    qTimer = setTimeout(() => {
      const pos = e.target.selectionStart;
      st.limit = CARDS_FIRST;
      paint();
      const inp = host.querySelector('[data-vl-q]');
      inp?.focus();
      inp?.setSelectionRange(pos, pos);
    }, 250);
  });
  paint();
}
