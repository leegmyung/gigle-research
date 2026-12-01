/**
 * 홈 '이번 주 다가오는 공연' 맛보기 (2026-12-01 메뉴 A안 2단계, ia_audit.md 2-1 D1).
 * 진짜 목록은 공연 일정(#/gigs). 홈은 7일 안 후보가 서는 무대 5줄(관심 팀·구독 공연장 먼저) + '공연 일정에서 모두 보기 →' 하나
 * (이번 주 · 후보 출연만 걸린 주소). 예전 '더 보기'·'접기' 단추와 '공연장·달력 보기'는 없앰.
 * 순수 함수 (tests/js/stage2_tools_home.test.mjs). 부르는 곳: views/today.js
 */
import { avatarHtml, escapeHtml, fmtInt, formatKoreanShortDate, spotifyButtonHtml } from './ui.js';
import { seeAllHtml } from './see_all.js';

export const HOME_UPCOMING_LINES = 5;
export const HOME_UPCOMING_DAYS = 7;
export const HOME_GIGS_HREF = '#/gigs?period=week&cand=1';

const DAY_MS = 86400000;

/**
 * 기준일부터 days 일 안(기준일 포함, days 번째 날 제외 — 공연 일정 '이번 주'와 같은 7일) 무대만
 * @param {{ev:{signal_date:string}}[]} items
 */
export function upcomingWithinDays(items, asOf, days = HOME_UPCOMING_DAYS) {
  const start = Date.parse(`${asOf}T00:00:00Z`);
  if (!Number.isFinite(start)) return items || [];
  const end = start + days * DAY_MS;
  return (items || []).filter(({ ev }) => {
    const t = Date.parse(`${String(ev?.signal_date || '').slice(0, 10)}T00:00:00Z`);
    return Number.isFinite(t) && t >= start && t < end;
  });
}

function rowHtml({ ev, hasWatched, isSubVenue }) {
  const otherNames = ev.otherTeams.slice(0, 3).map(t => t.display_name);
  const otherMore = ev.otherTeams.length - otherNames.length;
  const coBill = ev.otherTeams.length
    ? `<div class="cobill-note"><span class="cobill-lbl">함께 서는 팀</span> ${escapeHtml(otherNames.join(', '))}${otherMore > 0 ? ` 외 ${fmtInt(otherMore)}팀` : ''}</div>`
    : '';
  const tags = [
    hasWatched ? '<span class="home-prio-tag">관심 팀</span>' : '',
    isSubVenue ? '<span class="home-prio-tag">구독 공연장</span>' : '',
  ].join('');
  return `
    <li class="upcoming-row${hasWatched || isSubVenue ? ' is-priority' : ''}">
      <div class="upcoming-when">
        <span class="upcoming-date">${escapeHtml(formatKoreanShortDate(ev.signal_date))}</span>
        <a class="upcoming-venue inline-venue-link" href="#/venue/${encodeURIComponent(ev.venue)}">${escapeHtml(ev.venue)}</a>
        ${tags}
        ${ev.candidateTeams.length >= 2 ? `<span class="cobill-badge">후보 ${ev.candidateTeams.length}팀 함께 서는 무대</span>` : ''}
      </div>
      <div class="upcoming-teams-wrap">
        <div class="upcoming-teams">
          ${ev.candidateTeams.map(t => `
            <div class="upcoming-team-chip">
              <a class="upcoming-team-link" href="#/team/${encodeURIComponent(t.team_key)}">
                ${avatarHtml(t.team_key, t.display_name, 28, { shape: 'circle', genre: t.primary_genre })}
                <strong>${escapeHtml(t.display_name)}</strong>
                <span class="rank-pill">#${t.rank}</span>
              </a>
              ${spotifyButtonHtml(t.team_key, true, { iconOnly: true, teamName: t.display_name, slotId: 'todayUpcomingPlayerSlot' })}
            </div>`).join('')}
        </div>
        ${coBill}
      </div>
    </li>`;
}

/**
 * @param {{items: {ev:object, hasWatched:boolean, isSubVenue:boolean}[], teamCount: number}} d items = 우선순위로 정렬된 7일 안 무대
 */
export function homeUpcomingHtml({ items = [], teamCount = 0 } = {}) {
  if (!items.length) return '';
  const shown = items.slice(0, HOME_UPCOMING_LINES);
  return `
    <section class="block" id="todayUpcomingBlock" aria-label="이번 주 다가오는 공연">
      <div class="block-head">
        <div>
          <h2>이번 주 다가오는 공연</h2>
          <span class="block-meta">관심 팀·구독 공연장 먼저 · 7일 안 후보 ${fmtInt(teamCount)}팀 · ${fmtInt(items.length)}개 무대</span>
        </div>
      </div>
      <ul class="upcoming-list">${shown.map(rowHtml).join('')}</ul>
      <div class="player-slot" id="todayUpcomingPlayerSlot" data-player-slot></div>
      ${seeAllHtml(HOME_GIGS_HREF, '공연 일정에서 모두 보기', { total: items.length > shown.length ? items.length : 0, unit: '개 무대' })}
    </section>`;
}
