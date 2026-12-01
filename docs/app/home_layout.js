/**
 * 홈 블록 순서 (2026-11-29 한 바퀴 점검 → 2026-12-01 메뉴 A안 2단계, docs/ux/2026-12-01/ia/ia_audit.md).
 * 홈 = '지금 확인할 것' 브리핑 중심, 나머지 카드는 3~5줄 맛보기 + '모두 보기 →' 하나.
 * 예전 접힘('이번 주 숫자 · 알림 요약 — 위 칸의 자세한 판')은 없앰: 숫자는 브리핑 아래 한 줄로, 알림 요약은 알림 화면이 진짜.
 * 저장 필터·구독 공연장 칸 둘 → '내 목록 소식' 한 칸(mine_news.js). 순수 함수 (tests/js/home_layout.test.mjs).
 */

/** 위에서부터: 확인할 것 → 볼 신인 → 처음 시작하기 → 떠오르는·갓 데뷔 → 다가오는 공연 → 내 목록 소식 */
export const HOME_ORDER = Object.freeze(['brief', 'picks', 'onboarding', 'charts', 'upcoming', 'mineNews']);

/**
 * @param {{brief?:string, picks?:string, onboarding?:string, charts?:string, upcoming?:string, mineNews?:string,
 *          healthWarn?:string, footer?:string}} parts HTML 조각 (모르는 조각은 무시)
 * @returns {string}
 */
export function homeLayoutHtml(parts = {}) {
  const pick = k => String(parts[k] || '').trim();
  return [...HOME_ORDER, 'healthWarn', 'footer'].map(pick).filter(Boolean).join('\n');
}
