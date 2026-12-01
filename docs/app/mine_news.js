/**
 * 내 목록 소식 — 홈 맛보기 한 칸 + 내 목록 관심 팀 칸의 알림 안내 (2026-12-01 메뉴 A안 2단계, ia_audit.md 2-1 D2·D3·D4).
 * 진짜 목록은 내 목록(#/mine 관심 팀 · ?tab=venues 구독 공연장 · ?tab=filters 저장한 필터)이고,
 * 홈엔 목록마다 3줄 + 그 탭으로 가는 '모두 보기 →' 하나. 예전 홈의 '저장 필터에 새로 들어온 팀'·'구독 공연장 소식' 두 칸과
 * 알림 요약 속 관심 팀 소식을 한 칸으로 모았다. 순수 함수 (tests/js/stage2_tools_home.test.mjs).
 */
import { escapeHtml, fmtInt } from './ui.js';
import { alertBodyText, alertTeamHref, isPastAlert, sortAlerts } from './views/today_alerts.js';
import { alertsForSubscribedVenues } from './venue_subs.js';

export const MINE_NEWS_LINES = 3;

const seeAll = href => `<a class="hmn-all" href="${escapeHtml(href)}">모두 보기 →</a>`;

function colHtml(kind, title, metaText, href, rowsHtml, emptyText, moreText = '') {
  return `
    <div class="hmn-col" data-mine-news="${kind}">
      <div class="hmn-head"><h3>${escapeHtml(title)}</h3>${metaText ? `<span class="small muted">${escapeHtml(metaText)}</span>` : ''}${seeAll(href)}</div>
      ${rowsHtml ? `<ul class="hmn-list">${rowsHtml}</ul>` : `<p class="small muted hmn-empty">${escapeHtml(emptyText)}</p>`}
      ${moreText ? `<p class="small muted hmn-more">${escapeHtml(moreText)}</p>` : ''}
    </div>`;
}

function watchCol(alertsData, watchKeys) {
  const all = Array.isArray(alertsData?.alerts) ? alertsData.alerts : [];
  const mine = all.filter(a => watchKeys.has(a.team_key) && !isPastAlert(a));   // 옛 기록 되짚기는 이번 주 소식 아님
  const top = sortAlerts(mine, null).slice(0, MINE_NEWS_LINES);
  const types = alertsData?.types || {};
  const rows = top.map(({ a }) => `
        <li class="hmn-row"><a class="hmn-name" href="${alertTeamHref(a)}">${escapeHtml(a.name || a.team_key)}</a>
          <span class="hmn-text">${escapeHtml(alertBodyText(a.text, types[a.type] || ''))}</span></li>`).join('');
  const teams = new Set(mine.map(a => a.team_key)).size;
  return colHtml('watch', '관심 팀 이번 주 소식', mine.length ? `${fmtInt(teams)}팀 · ${fmtInt(mine.length)}건` : `${fmtInt(watchKeys.size)}팀`,
    '#/mine', rows, '이번 주 관심 팀에 새 소식이 없어요.');
}

function venuesCol(alertsData, subVenues) {
  const byVenue = alertsForSubscribedVenues(alertsData, subVenues);
  const ordered = [...subVenues].sort((x, y) => (byVenue.get(y)?.length || 0) - (byVenue.get(x)?.length || 0));
  const rows = ordered.slice(0, MINE_NEWS_LINES).map((v) => {
    const list = (byVenue.get(v) || []).slice().sort((a, b) => (Number(b.importance) || 0) - (Number(a.importance) || 0));
    const first = list[0];
    return `
        <li class="hmn-row"><a class="hmn-name" href="#/venue/${encodeURIComponent(v)}">${escapeHtml(v)}</a>
          <span class="hmn-text">${list.length ? `${fmtInt(list.length)}건 · ${escapeHtml(first.name || first.team_key)} — ${escapeHtml(alertBodyText(first.text))}` : '이번 주 소식 없음'}</span></li>`;
  }).join('');
  const total = [...byVenue.values()].reduce((n, l) => n + l.length, 0);
  const more = subVenues.length > MINE_NEWS_LINES ? `외 ${fmtInt(subVenues.length - MINE_NEWS_LINES)}곳` : '';
  return colHtml('venues', '구독 공연장 소식', `${fmtInt(subVenues.length)}곳 · ${fmtInt(total)}건`, '#/mine?tab=venues', rows, '', more);
}

function savedCol(saved) {
  const rows = saved.slice(0, MINE_NEWS_LINES).map(it => `
        <li class="hmn-row"><button type="button" class="hmn-name hmn-apply" data-saved-apply="${escapeHtml(it.id)}" title="팀 목록에서 이 조건으로 보기">${escapeHtml(it.name)}</button>
          <span class="hmn-text" data-saved-slot="${escapeHtml(it.id)}">새로 맞은 팀 계산 중…</span></li>`).join('');
  const more = saved.length > MINE_NEWS_LINES ? `외 ${fmtInt(saved.length - MINE_NEWS_LINES)}개` : '';
  return colHtml('saved', '저장한 조건에 새로 들어온 팀', `${fmtInt(saved.length)}개`, '#/mine?tab=filters', rows, '', more);
}

/**
 * 홈 '내 목록 소식' 한 칸. 담은 것이 하나도 없으면 '' ('처음 시작하기' 카드가 같은 안내).
 * @param {{alertsData: object|null, watchKeys: Set<string>, subVenues: string[], saved: {id:string, name:string}[]}} d
 */
export function mineNewsCardHtml({ alertsData = null, watchKeys = new Set(), subVenues = [], saved = [] } = {}) {
  const cols = [
    watchKeys.size ? watchCol(alertsData, watchKeys) : '',
    subVenues.length ? venuesCol(alertsData, subVenues) : '',
    saved.length ? savedCol(saved) : '',
  ].filter(Boolean);
  if (!cols.length) return '';
  return `
    <section class="block home-mine-news" id="homeMineNews" aria-label="내 목록 소식">
      <div class="block-head">
        <div>
          <h2>내 목록 소식</h2>
          <span class="block-meta">담은 팀·구독 공연장·저장한 조건의 이번 주 변화 — 고치기·지우기는 내 목록에서</span>
        </div>
      </div>
      <div class="hmn-grid">${cols.join('')}</div>
    </section>`;
}

/** 저장한 조건 줄에 '새로 n팀' 채우기 (db_saved.js querySavedNewMatches 결과) */
export function savedSlotText(res) {
  if (!res) return '계산하지 못했어요';
  const n = res.added?.length || 0;
  return n ? `새로 ${fmtInt(n)}팀 · 지금 ${fmtInt(res.total)}팀` : `새 팀 없음 · 지금 ${fmtInt(res.total)}팀`;
}

/**
 * 내 목록 관심 팀 칸의 알림 안내 — 옛 알림 '알림 규칙' 탭의 '관심 팀 알림' 문장을 옮김.
 * @param {{watchCount:number, mineAlertCount:number}} d
 */
export function mineAlertNoteHtml({ watchCount = 0, mineAlertCount = 0 } = {}) {
  if (!watchCount) return '';
  return `<p class="small muted mine-alert-note">관심 팀의 새 수상·선정·단계 상승·공연 알림은 따로 규칙 없이 알림에 모여요 · <a href="#/alerts?mine=1">알림에서 내 것만 보기 (${fmtInt(mineAlertCount)}건) →</a></p>`;
}
