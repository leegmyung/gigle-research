// 홈 블록 순서 (docs/app/home_layout.js) — 2026-11-29 한 바퀴 점검 → 2026-12-01 메뉴 A안 2단계: 브리핑 중심, 맛보기 칸만 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { homeLayoutHtml, HOME_ORDER } from '../../docs/app/home_layout.js';

const PARTS = {
  brief: '<B>', picks: '<P>', onboarding: '<O>', charts: '<C>', upcoming: '<U>', mineNews: '<M>', healthWarn: '<H>', footer: '<F>',
};

test('홈 순서: 확인할 것 → 볼 신인 → 시작하기 → 차트 → 다가오는 공연 → 내 목록 소식 → 바닥', () => {
  assert.deepEqual(HOME_ORDER, ['brief', 'picks', 'onboarding', 'charts', 'upcoming', 'mineNews']);
  const html = homeLayoutHtml(PARTS);
  const pos = k => html.indexOf(PARTS[k]);
  const seq = ['brief', 'picks', 'onboarding', 'charts', 'upcoming', 'mineNews', 'healthWarn', 'footer'];
  for (let i = 1; i < seq.length; i += 1) assert.ok(pos(seq[i - 1]) < pos(seq[i]), `${seq[i - 1]} < ${seq[i]}`);
});

test("예전 접힘('이번 주 숫자 · 알림 요약 — 위 칸의 자세한 판')은 없음 — 숫자는 브리핑 아래 한 줄, 알림은 알림 화면", () => {
  const html = homeLayoutHtml({ ...PARTS, numbers: '<N>', alerts: '<A>' });
  assert.equal(html.includes('<details'), false);
  assert.equal(html.includes('<N>') || html.includes('<A>'), false);
});

test('빈 조각은 건너뜀', () => {
  const html = homeLayoutHtml({ brief: '<B>', picks: '', footer: '<F>' });
  assert.ok(html.indexOf('<B>') < html.indexOf('<F>'));
  assert.equal(html.split('\n').length, 2);
});
