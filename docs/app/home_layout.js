/**
 * 홈 블록 순서·접기 (2026-11-29 한 바퀴 점검 — docs/ux_review_2026-11-29.md).
 * 홈이 2,243px → 2,777px 로 길어져, '지금 할 일' 순서로 세우고 위 '지금 확인할 것'과 겹치는
 * '이번 주 숫자'·'알림 요약'은 닫힌 접힘 하나로 모은다(지우지 않음). 순수 함수 (tests/js/home_layout.test.mjs).
 */

/** 위에서부터: 확인할 것 → 볼 신인 → 처음 시작하기 → 떠오르는·갓 데뷔 → 다가오는 공연 → 저장 필터 → 구독 공연장 */
export const HOME_ORDER = Object.freeze(['brief', 'picks', 'onboarding', 'charts', 'upcoming', 'saved', 'venueSubs']);
const FOLDED = ['numbers', 'alerts'];

/**
 * @param {{brief?:string, picks?:string, onboarding?:string, charts?:string, upcoming?:string, saved?:string,
 *          venueSubs?:string, numbers?:string, alerts?:string, healthWarn?:string, footer?:string}} parts HTML 조각
 * @returns {string}
 */
export function homeLayoutHtml(parts = {}) {
  const pick = k => String(parts[k] || '').trim();
  const main = HOME_ORDER.map(pick).filter(Boolean).join('\n');
  const folded = FOLDED.map(pick).filter(Boolean).join('\n');
  const fold = folded
    ? `<details class="block home-more-fold" id="homeMoreFold">
        <summary>이번 주 숫자 · 알림 요약 더 보기 <span class="small muted">(위 '지금 확인할 것'의 자세한 판)</span></summary>
        <div class="home-more-fold-body">${folded}</div>
      </details>`
    : '';
  return [main, fold, pick('healthWarn'), pick('footer')].filter(Boolean).join('\n');
}
