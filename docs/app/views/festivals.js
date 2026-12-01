/**
 * 페스티벌 목록 #/festivals (정보 구조 v2 묶음 E) — 위에서부터
 *   ① 다가오는 페스티벌(기준일부터 90일, 라인업 속 지금 후보 — 5줄 맛보기, 진짜 목록은 공연 일정 #/gigs?kind=fest, 2단계 2026-12-01) ② 라인업 있는 페스티벌 회차 표(연도마다 국내 N / 공식 M)
 *   ③ 날짜·장소만 있는 페스티벌(페스티벌라이프 목록, 라인업 페스티벌과 연결된 곳은 뺌).
 * 줄을 누르면 페스티벌 페이지 #/festival/<키> (views/festival_page.js). 표 그리기는 festival_rows.js(node 테스트).
 * 자료: festival_profiles.json · 지금 후보(상위 300)
 */
import { appState } from '../state.js';
import { queryCandidates } from '../db.js';
import { loadFestivalProfiles } from '../db_venue.js';
import { escapeHtml, fmtInt, naCell } from '../ui.js';
import { catalogTableHtml, dateOnlyRows, editionMatrixHtml, upcomingHtml, upcomingItems } from './festival_rows.js';
import { collapseItems } from '../place_more.js';
import { updatedLine } from '../venue_filters.js';
import { PREVIEW_ROWS, seeAllHtml } from '../see_all.js';
import { gigsHref } from '../gigs_filters.js';

export { editionRowHtml, festivalKindLabel, pctText } from './festival_rows.js';

const UPCOMING_DAYS = 90;

/** @param {HTMLElement} host */
export async function renderFestivalsList(host) {
  const [fp, candRows] = await Promise.all([
    loadFestivalProfiles(),
    queryCandidates({ limit: 300 }).catch(() => []),
  ]);
  if (!fp?.festivals) {
    host.innerHTML = `<section class="block">${naCell('페스티벌 프로필(festival_profiles.json)이 아직 없어요', { block: true })}</section>`;
    return;
  }
  const asOf = fp.as_of || appState.dataEnd || appState.cfg?.as_of || '';
  const candByKey = new Map(candRows.map((r, i) => [r.team_key, { score: Number(r.score), rank: i + 1 }]));
  const nLineup = Object.keys(fp.festivals).length;
  const dateOnly = dateOnlyRows(fp.catalog);
  const upcoming = asOf ? upcomingItems(fp, asOf, UPCOMING_DAYS) : [];
  host.innerHTML = `
    <div class="vl-page-head">
      <div>
        <h1 class="vl-title">페스티벌</h1>
        <p class="small muted">${escapeHtml([updatedLine(appState.meta), asOf ? `기준 ${asOf}` : ''].filter(Boolean).join(' · '))}</p>
      </div>
    </div>
    <section class="block fest-upcoming">
      <div class="block-head"><h2>다가오는 페스티벌</h2><span class="block-meta">앞으로 ${fmtInt(UPCOMING_DAYS)}일 · ${fmtInt(upcoming.length)}곳 · 날짜 순</span></div>
      ${upcoming.length
        ? `<p class="small muted">라인업이 나온 곳은 그 안의 지금 후보(상위 300)를 후보 순위 순으로 보여 줘요. 후보 = 아직 크게 알려지지 않은 신인 중 점수가 높은 팀.</p>${upcomingHtml(upcoming.slice(0, PREVIEW_ROWS), candByKey)}
          ${seeAllHtml(gigsHref({ kind: 'fest', period: 'd90' }), '공연 일정에서 모두 보기', { total: upcoming.length > PREVIEW_ROWS ? upcoming.length : 0, unit: '곳' })}`
        : naCell(`앞으로 ${UPCOMING_DAYS}일 안에 열리는 페스티벌 기록이 없어요`, { block: true })}
    </section>
    <section class="block fest-matrix">
      <div class="block-head"><h2>라인업 있는 페스티벌</h2><span class="block-meta">${fmtInt(nLineup)}곳 · 누적 출연 팀 많은 순 · 칸 = 국내 팀 / 공식 전체(해외 포함)</span></div>
      <p class="small muted">공식 포스터·주최 측 기사에서 옮긴 회차별 라인업이에요. '/ 공식' 숫자가 없는 칸은 라인업 일부만 확인한 회차예요. 이름을 누르면 회차·라인업·그 뒤 수상·선정이 나와요.</p>
      ${editionMatrixHtml(fp.festivals)}
    </section>
    ${dateOnly.length ? `
    <section class="block fest-catalog">
      <div class="block-head"><h2>날짜·장소만 있는 페스티벌</h2><span class="block-meta">${fmtInt(dateOnly.length)}곳 · 최근 회차 순 · 2021~2026</span></div>
      <p class="small muted">페스티벌라이프 '국내 페스티벌' 글에서 모은 일정·장소예요. 라인업은 포스터 그림이라 아직 팀이 없어요 — 회차 연도를 누르면 근거 글이 열려요.</p>
      ${catalogTableHtml(dateOnly)}
    </section>` : ''}
    <p class="small muted place-evidence">국내 팀 = 해외 팀을 뺀 라인업(동명 위험이 큰 이름은 팀에 붙이지 않음) · 그 뒤 수상·선정 = 회차 날짜보다 뒤에 받은 큰 수상·선정(같은 주최 수상·선정은 뺌) · 라인업은 우리가 모은 기록만이라 실제보다 적을 수 있음</p>`;
  // 표마다 처음 15곳 + 더 보기 (5,600px 안팎이던 화면 — 2026-11-29)
  collapseItems(host.querySelector('.fest-matrix-table tbody'), ':scope > tr');
  collapseItems(host.querySelector('.fest-catalog-table tbody'), ':scope > tr');
}
