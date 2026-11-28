// 홈 블록 순서·접기 (docs/app/home_layout.js) — 2026-11-29 한 바퀴 점검: 홈이 길어져 순서를 정하고 겹치는 요약은 접는다 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { homeLayoutHtml, HOME_ORDER } from '../../docs/app/home_layout.js';

const PARTS = {
  brief: '<B>', picks: '<P>', onboarding: '<O>', charts: '<C>', upcoming: '<U>',
  saved: '<S>', venueSubs: '<V>', numbers: '<N>', alerts: '<A>', healthWarn: '<H>', footer: '<F>',
};

test('홈 순서: 확인할 것 → 볼 신인 → 시작하기 → 차트 → 다가오는 공연 → 저장 필터·구독 → 접힌 요약 → 바닥', () => {
  assert.deepEqual(HOME_ORDER, ['brief', 'picks', 'onboarding', 'charts', 'upcoming', 'saved', 'venueSubs']);
  const html = homeLayoutHtml(PARTS);
  const pos = k => html.indexOf(PARTS[k]);
  const seq = ['brief', 'picks', 'onboarding', 'charts', 'upcoming', 'saved', 'venueSubs', 'numbers', 'alerts', 'healthWarn', 'footer'];
  for (let i = 1; i < seq.length; i += 1) assert.ok(pos(seq[i - 1]) < pos(seq[i]), `${seq[i - 1]} < ${seq[i]}`);
});

test('이번 주 숫자·알림 요약은 하나의 접힘(닫힌 채)으로 — 위 \'지금 확인할 것\'과 겹치므로', () => {
  const html = homeLayoutHtml(PARTS);
  assert.match(html, /<details class="block home-more-fold" id="homeMoreFold">/);
  assert.doesNotMatch(html, /<details[^>]*\bopen\b/);
  assert.match(html, /<summary>[^<]*이번 주 숫자 · 알림 요약/);
  const fold = html.slice(html.indexOf('<details'), html.indexOf('</details>'));
  assert.ok(fold.includes('<N>') && fold.includes('<A>'));
});

test('빈 조각은 건너뛰고, 접을 것이 없으면 접힘도 없음', () => {
  const html = homeLayoutHtml({ brief: '<B>', picks: '', footer: '<F>' });
  assert.equal(html.includes('<details'), false);
  assert.ok(html.indexOf('<B>') < html.indexOf('<F>'));
});
