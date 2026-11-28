/**
 * 긴 순위 목록은 처음 20줄만 보이고 나머지는 '더 보기'로 (docs/ux_simplify_2026-11-28.md ⑧).
 * 375 폭에서 차트 50줄이 13,590px까지 길어지던 문제를 줄인다. 줄은 그대로 그려 두고 숨기기만 한다(검색·인쇄 영향 없음).
 */

export const LIST_FIRST = 20;

/**
 * @param {number} total 전체 줄 수
 * @param {number} shown 지금 보이는 줄 수
 * @returns {string} 단추 글자 (남은 줄이 없으면 '')
 */
export function moreLabel(total, shown) {
  const rest = Number(total) - Number(shown);
  return rest > 0 ? `${rest}팀 더 보기` : '';
}

/**
 * 표 몸통(tbody)의 줄을 처음 first 줄만 보이게 하고, 표 아래에 '더 보기' 단추를 붙인다.
 * @param {HTMLElement|null} tbody
 * @param {number} [first]
 */
export function collapseRows(tbody, first = LIST_FIRST) {
  if (!tbody) return;
  const rows = [...tbody.querySelectorAll(':scope > tr')];
  const label = moreLabel(rows.length, first);
  if (!label) return;
  rows.slice(first).forEach(tr => tr.classList.add('ux-row-extra'));
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'btn btn-sm ux-more-btn';
  btn.textContent = label;
  btn.addEventListener('click', () => {
    rows.forEach(tr => tr.classList.remove('ux-row-extra'));
    btn.remove();
  });
  tbody.closest('table')?.after(btn);
}

/**
 * '더 보기' 한 번에 뒤에 붙일 줄 범위 — 이미 그린 줄은 그대로 두고 [from, to) 만 새로 그린다
 * (공연장 목록 1,142곳: 매번 전체를 다시 그리면 1,000줄쯤에서 한 번 누르는 데 1초 넘게 걸림, views/venues_list.js).
 * @param {number} total 조건에 맞는 전체 줄 수
 * @param {number} shown 지금 그려 둔 줄 수
 * @param {number} step 한 번에 더할 줄 수
 * @returns {{from: number, to: number, rest: number}}
 */
export function nextPage(total, shown, step) {
  const from = Math.min(Math.max(0, Number(shown) || 0), total);
  const to = Math.min(total, from + step);
  return { from, to, rest: total - to };
}
