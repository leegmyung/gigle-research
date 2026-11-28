// 도시·페스티벌 목록 처음 15개 + '더 보기' (docs/app/place_more.js) — 2026-11-29 두 화면이 5,600px 안팎 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { PLACE_FIRST, placeMoreLabel, collapseItems } from '../../docs/app/place_more.js';

test('처음 15개, 단추에 남은 수와 단위', () => {
  assert.equal(PLACE_FIRST, 15);
  assert.equal(placeMoreLabel(110, 15), '95곳 더 보기');
  assert.equal(placeMoreLabel(40, 15, '회차'), '25회차 더 보기');
  assert.equal(placeMoreLabel(15, 15), '');
  assert.equal(placeMoreLabel(3, 15), '');
});

/** 아주 작은 가짜 DOM — 목록 상자와 그 안의 줄 */
function fakeList(n) {
  const items = Array.from({ length: n }, () => {
    const cls = new Set();
    return { classList: { add: c => cls.add(c), remove: c => cls.delete(c), contains: c => cls.has(c) } };
  });
  const after = [];
  const list = {
    querySelectorAll: () => items,
    after: el => after.push(el),
  };
  return { list, items, after };
}

test('목록 줄 숨기기: 16번째부터 숨김 + 단추 하나, 누르면 모두 보임', () => {
  const doc = { createElement: () => { const el = { listeners: {}, addEventListener: (t, f) => { el.listeners[t] = f; }, remove: () => { el.removed = true; } }; return el; } };
  const { list, items, after } = fakeList(40);
  collapseItems(list, ':scope > li', { unit: '곳', doc });
  assert.equal(items.filter(it => it.classList.contains('ux-row-extra')).length, 25);
  assert.equal(after.length, 1);
  assert.equal(after[0].textContent, '25곳 더 보기');
  after[0].listeners.click();
  assert.equal(items.filter(it => it.classList.contains('ux-row-extra')).length, 0);
  assert.ok(after[0].removed);
});

test('15개 이하면 아무것도 안 함', () => {
  const { list, items, after } = fakeList(10);
  collapseItems(list, ':scope > li', { doc: { createElement: () => ({}) } });
  assert.equal(after.length, 0);
  assert.equal(items.some(it => it.classList.contains('ux-row-extra')), false);
  collapseItems(null, 'li');   // 상자가 없어도 오류 없음
});
