/**
 * 팀 상세 3-1 '머리 띠' 사실 줄 + '비교' 버튼 + 위쪽 고정 '쪽 안 목차'(누르면 이동, 스크롤하면 현재 칸 표시).
 * team.js 가 이미 커서 따로 둔다.
 */
import {
  escapeHtml, fmtInt, genreConfidenceBadgeHtml, infoTip, naCell, plainWhyLine, stageBadgeHtml,
} from '../ui.js';
import { keyStatTiles, platformLinks } from '../team_keystats.js';
import { isLocalBase } from '../team_base.js';

const LATE_TIP = '데뷔한 지 오래됐지만 우리 기록에는 최근에야 보이기 시작한 팀이에요 (데뷔와 첫 기록이 5년 넘게 차이). 신인 판정은 지금 활동하는 이름의 데뷔일 기준이에요.';

/** 팀 표의 late_bloomer(사람이 확인한 데뷔일 — config/debut_overrides.json 에서 내보냄)가 참인가 */
export function isLateBloomer(profile) {
  const v = profile?.late_bloomer;
  if (v === true || v === 1) return true;
  return ['true', '1', 'yes'].includes(String(v ?? '').trim().toLowerCase());
}

function fact(label, valueHtml) {
  return `<span class="team-fact"><span class="team-fact-lbl">${escapeHtml(label)}</span>${valueHtml}</span>`;
}

function releaseText(iso) {
  const m = /^(\d{4})(?:-(\d{2}))?/.exec(String(iso || ''));
  if (!m) return '';
  return m[2] ? `${m[1]}년 ${Number(m[2])}월` : `${m[1]}년`;
}

/**
 * 머리 띠 사실 줄 (2026-11-29 정리): 발굴 단계 · 장르(추정 꼬리표) · 첫 발매 연·월(+늦깎이) · 지역(지방 기반).
 * 모르는 단계·장르는 칸을 빼고, 첫 발매·지역만 '없어요'로 둔다. 순위·점수는 바로 위 '💡 한 줄 이유'에 한 번만.
 * @param {{ teamKey: string, stageInfo: object|null, rc: object|null, homeCity: string, cityInfo?: object|null,
 *           hasCityData: boolean, firstRelease: string, genre: string, lateBloomer?: boolean }} f
 */
export function renderTeamFactsHtml(f) {
  const items = [];
  const stage = f.stageInfo && f.stageInfo.stage !== null && f.stageInfo.stage !== undefined ? Number(f.stageInfo.stage) : null;
  if (stage !== null && Number.isFinite(stage)) items.push(fact('발굴 단계', stageBadgeHtml(stage, { short: true })));

  if (f.genre && f.genre !== '미분류') items.push(fact('장르', `${escapeHtml(f.genre)}${genreConfidenceBadgeHtml(f.teamKey)}`));

  const rel = releaseText(f.firstRelease);
  const late = f.lateBloomer ? ` <span class="gig-base-chip late-chip" title="${escapeHtml(LATE_TIP)}">늦깎이</span>` : '';
  items.push(fact('첫 발매', rel ? `${escapeHtml(rel)}${late}` : naCell('첫 발매 기록이 없어요')));

  const localChip = isLocalBase(f.cityInfo)
    ? ' <span class="gig-base-chip is-local" title="최근 2년 공연 도시 분포로 정함 — 이 도시에서 꾸준히 공연">지방 기반</span>' : '';
  const cityHtml = f.homeCity
    ? `${escapeHtml(f.homeCity)}${localChip}`
    : naCell(f.hasCityData ? '이 팀의 공연 도시 기록이 없어요' : '팀별 활동 지역 자료가 아직 없어요');
  items.push(fact('지역', cityHtml));
  return `<div class="team-facts" aria-label="팀 요약 정보">${items.join('')}</div>`;
}

/**
 * 팀 머리 맨 위 '왜 이 팀?' 한 줄 — 점수 근거 쉬운 말 + 후보 순위·점수 (docs/ux_simplify_2026-11-28.md ②).
 * @param {object|null} scored 후보 점수 줄 (lab_scored)
 * @param {number|null} rank 후보 순위
 * @returns {string}
 */
export function teamWhyHtml(scored, rank) {
  if (!scored) return '';
  const tail = [rank ? `후보 ${fmtInt(rank)}위` : '', Number.isFinite(Number(scored.score)) ? `${Number(scored.score).toFixed(2)}점` : '']
    .filter(Boolean).join(' · ');
  return `<p class="ux-team-why"><span aria-hidden="true">💡</span> ${escapeHtml(plainWhyLine(scored))}${tail ? ` <span class="ux-team-why-tail">— ${escapeHtml(tail)}</span>` : ''}</p>`;
}

/**
 * 핵심 숫자 4개 + 연결된 플랫폼 줄. 칸마다 붙던 색 출처 꼬리표(Gigle·공연·매체·YT)는 빼고 출처는 맨 아래 한 줄에 (2026-11-29).
 * @param {{ scored: object|null, rc: object|null, videos: object[], links: Map<string,string>|null, displayName: string }} p
 */
export function renderKeyStatsHtml({ scored, rc, videos, links, displayName }) {
  const tiles = keyStatTiles({ scored, rank: rc?.rank ?? null, weekChange: rc?.week_change ?? 0, videos });
  const plats = platformLinks(links);
  const tileHtml = tiles.map(t => `
    <div class="ks-tile" title="${escapeHtml(t.tip)}">
      <span class="ks-label">${escapeHtml(t.label)}${infoTip(t.label, { what: t.tip }, { compact: true })}</span>
      <strong class="ks-value">${t.value === null ? naCell(t.tip, { label: '—' }) : escapeHtml(t.value)}</strong>
      <span class="ks-sub">${escapeHtml(t.sub)}</span>
    </div>`).join('');
  const platHtml = plats.length
    ? `<div class="ks-plats" aria-label="연결된 플랫폼">
        ${plats.map(p => `<a class="ks-plat ks-plat-${escapeHtml(p.key)}" href="${escapeHtml(p.url)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(`${displayName} · ${p.label}`)}" aria-label="${escapeHtml(`${p.abbr} — ${displayName} ${p.label}에서 열기`)}">${escapeHtml(p.abbr)}</a>`).join('')}
      </div>`
    : '<div class="ks-plats ks-plats-empty small muted">연결된 플랫폼 없음</div>';
  return `<div class="team-keystats" aria-label="핵심 숫자">${tileHtml}${platHtml}</div>`;
}

/**
 * 팀 머리 단추: 자주 쓰는 2개(듣기·담기)만 보이고 나머지(유튜브·비교·색 지도·인쇄)는 '⋯ 더보기' 안에
 * (docs/ux_simplify_2026-11-28.md ② 원리 6). 빈 항목은 뺀다. 더보기가 비면 메뉴를 만들지 않는다.
 * @param {{ primary: string[], more: string[] }} p
 */
export function teamHeadActionsHtml({ primary = [], more = [] }) {
  const front = primary.filter(Boolean).join('');
  const rest = more.filter(Boolean);
  if (!rest.length) return front;
  return `${front}<details class="ux-more"><summary class="btn" aria-label="더보기 — 유튜브·비교·인쇄">⋯ 더보기</summary><div class="ux-more-menu">${rest.join('')}</div></details>`;
}

/** '비교' = 같은 장르 후보들 사이에서 색 지도로 보기 (장르를 모르면 전체 후보) */
export function compareButtonHtml(genre) {
  const g = genre && genre !== '미분류' ? genre : '';
  const href = `#/discover?view=heat${g ? `&genre=${encodeURIComponent(g)}` : ''}`;
  const title = g ? `${g} 후보들과 색 지도로 비교` : '전체 후보와 색 지도로 비교';
  return `<a class="btn" href="${escapeHtml(href)}" title="${escapeHtml(title)}">색 지도</a>`;
}
