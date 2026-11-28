/**
 * 장소 목록(도시 카드 · 페스티벌 표)은 처음 15개만 보이고 나머지는 'N곳 더 보기'로 (2026-11-29 — 두 화면이 5,600px 안팎).
 * 줄은 그대로 그려 두고 숨기기만 한다(찾기·인쇄 영향 없음). list_more.js 의 collapseRows 와 같은 방식에 단위('곳'·'회차')만 다르다.
 * 쓰는 곳: views/city.js(도시 카드) · views/festivals.js(라인업 표·날짜만 표) · 시험: tests/js/place_more.test.mjs
 */

export const PLACE_FIRST = 15;
const HIDDEN = 'ux-row-extra';   // css/ux.css 에서 숨김

/** @returns {string} 단추 글자 (남은 게 없으면 '') */
export function placeMoreLabel(total, shown, unit = '곳') {
  const rest = Number(total) - Number(shown);
  return rest > 0 ? `${rest}${unit} 더 보기` : '';
}

/**
 * 목록 상자 안의 줄을 처음 first 개만 보이게 하고, 상자 뒤에 '더 보기' 단추를 붙인다.
 * @param {Element|null} list 목록 상자(ul · tbody)
 * @param {string} itemSelector 줄 고르는 말 (예: ':scope > li')
 * @param {{first?: number, unit?: string, doc?: Document}} [opts]
 */
export function collapseItems(list, itemSelector, { first = PLACE_FIRST, unit = '곳', doc = globalThis.document } = {}) {
  if (!list) return;
  const items = [...list.querySelectorAll(itemSelector)];
  const label = placeMoreLabel(items.length, first, unit);
  if (!label || !doc) return;
  items.slice(first).forEach(it => it.classList.add(HIDDEN));
  const btn = doc.createElement('button');
  btn.type = 'button';
  btn.className = 'btn btn-sm ux-more-btn';
  btn.textContent = label;
  btn.addEventListener('click', () => {
    items.forEach(it => it.classList.remove(HIDDEN));
    btn.remove();
  });
  const anchor = list.closest ? (list.closest('table') || list) : list;
  anchor.after(btn);
}
