// 긴 목록은 처음 20줄 + '더 보기' (docs/ux_simplify_2026-11-28.md ⑧) — node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { LIST_FIRST, moreLabel } from '../../docs/app/list_more.js';

test('처음 20줄, 남은 수를 단추에', () => {
  assert.equal(LIST_FIRST, 20);
  assert.equal(moreLabel(50, 20), '30팀 더 보기');
  assert.equal(moreLabel(20, 20), '');
  assert.equal(moreLabel(12, 20), '');
});

// 공연장 목록 '24곳 더 보기' — 다시 다 그리지 않고 뒤에 붙일 범위 (views/venues_list.js, 1,142곳 속도 2026-11-29)
import { nextPage } from '../../docs/app/list_more.js';

test('더 보기 한 번: 이미 그린 줄 뒤 step 줄, 남은 수', () => {
  assert.deepEqual(nextPage(100, 24, 24), { from: 24, to: 48, rest: 52 });
  assert.deepEqual(nextPage(30, 24, 24), { from: 24, to: 30, rest: 0 }, '끝에서 멈춤');
  assert.deepEqual(nextPage(10, 24, 24), { from: 10, to: 10, rest: 0 }, '이미 다 보임');
  assert.deepEqual(nextPage(50, -3, 24), { from: 0, to: 24, rest: 26 }, '음수는 0부터');
});
