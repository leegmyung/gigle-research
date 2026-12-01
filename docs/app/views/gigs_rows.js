/**
 * 공연 일정 #/gigs 표 줄 — 날짜(오늘·예정·지남 꼬리표) · 공연장·페스티벌 이름(링크) · 출연 팀(링크, 후보면 #순위) · 지역.
 * 이름 = 링크: 옆에 단추·아이콘을 두지 않는다(docs/layout_rules.md 4절). 꼬리표·순위 모양은 도시 지도 목록(place_panel)과 같은 pp- 글자.
 * 칸 안 글자는 한 덩어리(gg-cell)로 감싼다 — 375 폭 쌓인 표에서 칸이 flex 라 링크마다 따로 눌려 글자가 세로로 쪼개짐.
 * 브라우저 전용 모듈(DuckDB)을 불러오지 않아 node 테스트로 검사한다 (tests/js/gigs_rows.test.mjs).
 */
import { escapeHtml as esc } from '../util.js';
import { fmtInt } from '../ui.js';
import { gigDateLabel } from '../components/place_panel.js';
import { GIG_KINDS, placeText, rowStatus } from '../gigs_filters.js';

export const TEAMS_SHOWN = 6;   // 한 줄에 팀 이름 몇 개까지 (나머지는 '외 N팀')

/** '12.10 (목)' · 여러 날이면 '12.10 (목) ~ 12.11' */
export function gigDateText(r) {
  const first = gigDateLabel(r.date);
  return r.end && r.end !== r.date ? `${first} ~ ${r.end.slice(5, 7)}.${r.end.slice(8, 10)}` : first;
}

/** 후보 먼저(순위 순), 나머지는 원래 순서 */
function orderTeams(teams, candRank) {
  const rank = t => candRank?.get(t.key)?.rank ?? Infinity;
  return teams.map((t, i) => ({ t, i })).sort((a, b) => rank(a.t) - rank(b.t) || a.i - b.i).map(x => x.t);
}

function teamsHtml(r, candRank) {
  if (!r.teams.length) {
    return `<span class="small muted">${r.kind === 'fest' ? '라인업 자료 없음' : '출연 팀 기록 없음'}</span>`;
  }
  const ordered = orderTeams(r.teams, candRank);
  const shown = ordered.slice(0, TEAMS_SHOWN).map((t) => {
    const rank = candRank?.get(t.key)?.rank;
    const tag = rank ? `<span class="pp-rank" title="우리 후보 순위">#${fmtInt(rank)}</span>` : '';
    return `<a href="#/team/${encodeURIComponent(t.key)}">${esc(t.name)}</a>${tag}`;
  });
  const more = ordered.length - shown.length;
  return `${shown.join('<span class="pp-sep"> · </span>')}${more > 0 ? `<span class="pp-more"> 외 ${fmtInt(more)}팀</span>` : ''}`;
}

function nameHtml(r, venueName) {
  if (r.kind === 'fest') {
    const name = r.festival
      ? `<a href="#/festival/${encodeURIComponent(r.festival)}"><strong>${esc(r.name)}</strong></a>`
      : `<strong>${esc(r.name)}</strong>`;
    const src = !r.festival && r.url ? ` <a class="small" href="${esc(r.url)}" target="_blank" rel="noopener noreferrer" title="근거 글(페스티벌라이프)">근거</a>` : '';
    return `${name} <span class="gg-kind">${GIG_KINDS.fest}</span>${src}${r.venue ? ` <span class="small muted">${esc(r.venue)}</span>` : ''}`;
  }
  return `<a href="#/venue/${encodeURIComponent(r.venue)}"><strong>${esc(venueName(r.venue))}</strong></a>`;
}

/**
 * 한 줄.
 * @param {ReturnType<import('../gigs_filters.js').buildGigRows>[number]} r
 * @param {{asOf: string, placeOf: Function, candRank: Map<string, {rank: number}>, venueName?: (v: string) => string}} ctx
 */
export function gigRowHtml(r, { asOf, placeOf, candRank, venueName = v => v }) {
  const st = rowStatus(r, asOf);
  const area = placeText(r.venue, placeOf);
  return `
    <tr>
      <td class="col-fit" data-label="날짜"><span class="pp-date"><span class="mono">${esc(gigDateText(r))}</span><span class="pp-status is-${st.key}">${st.label}</span></span></td>
      <td class="col-name" data-label="공연장·페스티벌"><span class="gg-cell">${nameHtml(r, venueName)}</span></td>
      <td data-label="출연 팀"><span class="gg-cell">${teamsHtml(r, candRank)}</span></td>
      <td class="col-fit" data-label="지역">${area ? esc(area) : '<span class="muted">—</span>'}</td>
    </tr>`;
}

/** 표 (빈 목록이면 '') */
export function gigsTableHtml(rows, ctx) {
  if (!Array.isArray(rows) || !rows.length) return '';
  return `
    <div class="table-wrap">
      <table class="data-table stack-table gg-table">
        <thead><tr><th class="col-fit">날짜</th><th>공연장·페스티벌</th><th>출연 팀</th><th class="col-fit">지역</th></tr></thead>
        <tbody>${rows.map(r => gigRowHtml(r, ctx)).join('')}</tbody>
      </table>
    </div>`;
}

const PINS = Object.freeze([['venue', '공연장'], ['fest', '페스티벌'], ['city', '도시']]);

/**
 * 다른 화면의 '공연 일정에서 모두 보기 →'가 걸고 온 공연장·페스티벌·도시 — 지울 수 있는 칩 (2단계 2026-12-01).
 * @param {{venue?: string, fest?: string, city?: string}} st
 * @param {{venueName?: (v: string) => string, festName?: (k: string) => string}} names
 */
export function pinnedFiltersHtml(st, { venueName = v => v, festName = k => k } = {}) {
  const shown = { venue: venueName, fest: festName, city: c => c };
  const chips = PINS.filter(([k]) => st[k]).map(([k, label]) => `<span class="gg-pin">${label}: <strong>${esc(shown[k](st[k]))}</strong><button type="button" class="gg-pin-x" data-gg-unpin="${k}" aria-label="${label} 조건 지우기">✕</button></span>`);
  return chips.length ? `<div class="vl-f gg-pins" role="group" aria-label="걸린 조건">${chips.join('')}</div>` : '';
}
