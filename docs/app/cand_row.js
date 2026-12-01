/**
 * 발굴 표 팀 칸 (2026-11-29 발굴 정리 — 공연장 탭과 같은 결). 팀 이름 자체가 팀 페이지 링크이고,
 * 옆에 사진·▸(미리보기)·▶(듣기) 단추를 두지 않는다(미리보기는 줄 누르기·→ 키로 그대로).
 * 휴대폰 칩에는 '순위 ▲197 · 최근 활동 ▲76%'처럼 무슨 숫자인지 붙인다.
 * 쓰는 곳: views/candidates.js · 시험: tests/js/cand_row.test.mjs
 */
import { escapeHtml } from './util.js';

/**
 * '#' 칸 = 늘 점수 순위 (2026-12-01 사용자: 이름순일 때 # 이 줄 번호로 보여 헷갈림). 지금 걸러진 목록 안에서 점수 높은 순,
 * 같은 점수는 먼저 온 팀이 앞, 점수 없는 팀은 맨 뒤.
 * @param {{team_key:string, score?:number|null}[]} list
 * @returns {Map<string, number>} team_key → 순위(1부터)
 */
export function scoreRanks(list) {
  const val = r => (r.score === null || r.score === undefined || !Number.isFinite(Number(r.score)) ? -Infinity : Number(r.score));
  const ordered = (list || []).map((r, i) => ({ r, i })).sort((a, b) => val(b.r) - val(a.r) || a.i - b.i);
  return new Map(ordered.map(({ r }, i) => [r.team_key, i + 1]));
}

/**
 * @param {{team_key:string, display_name?:string}} r
 * @param {{idx:number, rank?:number, badgesHtml?:string, subRowHtml?:string, whyTxt?:string, rankDeltaHtml?:string, actHtml?:string, nextGigText?:string}} o
 */
export function candTeamCellHtml(r, o = {}) {
  const name = r.display_name || r.team_key;
  const chips = [
    o.rankDeltaHtml ? `<span class="cand-mobile-chip">순위 ${o.rankDeltaHtml}</span>` : '',
    o.actHtml ? `<span class="cand-mobile-chip">최근 활동 ${o.actHtml}</span>` : '',
    o.nextGigText ? `<span class="next-gig-chip">${escapeHtml(o.nextGigText)}</span>` : '',
  ].filter(Boolean).join('');
  return `
            <div class="row-team-cell">
              <div class="row-team-text">
                <div class="row-team-name">
                  <span class="cand-mobile-rank">#${Number(o.rank) || (Number(o.idx) || 0) + 1}</span>
                  <strong class="cell-truncate" title="${escapeHtml(name)}"><a class="row-team-link" href="#/team/${encodeURIComponent(r.team_key)}">${escapeHtml(name)}</a></strong>
                  ${o.badgesHtml || ''}
                </div>
                ${o.subRowHtml || ''}
                <div class="cand-mobile-meta">
                  ${o.whyTxt ? `<span class="cand-mobile-why why-clamp" title="${escapeHtml(o.whyTxt)}">${escapeHtml(o.whyTxt)}</span>` : ''}
                  ${chips ? `<div class="cand-mobile-chips">${chips}</div>` : ''}
                </div>
              </div>
            </div>`;
}
