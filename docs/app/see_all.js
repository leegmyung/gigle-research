/**
 * '맛보기 5줄 + 모두 보기 →' 공통 조각 (2026-12-01 2단계 겹침 정리, ia_audit.md 3절 원칙 3 '같은 목록은 한 곳만 진짜').
 * 다른 화면의 같은 목록은 PREVIEW_ROWS 줄만 보이고, 진짜 목록(그 화면의 걸러보기가 미리 걸린 주소)으로 가는 링크 하나를 단다.
 * 순수 함수 (tests/js/stage2_overlap.test.mjs).
 */
import { escapeHtml as esc } from './util.js';

export const PREVIEW_ROWS = 5;

/**
 * @param {string} href 진짜 목록 주소 (빈 값이면 '')
 * @param {string} label 링크 글자 — 화살표는 여기서 붙인다
 * @param {{total?: number, unit?: string}} [opts] total = 진짜 목록의 전체 수(맛보기보다 많을 때만 옆에 적음)
 */
export function seeAllHtml(href, label, { total = 0, unit = '건' } = {}) {
  if (!href) return '';
  const count = Number(total) > 0 ? ` <span class="small muted">전체 ${Number(total).toLocaleString('ko-KR')}${esc(unit)}</span>` : '';
  return `<p class="see-all-row"><a class="see-all-link" href="${esc(href)}">${esc(label)} →</a>${count}</p>`;
}
