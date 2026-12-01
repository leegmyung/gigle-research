// 사용 안내 #/help 내용 (docs/app/help_content.js) — 2026-11-29 지금 화면에 맞게 다시 씀 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { HELP_MENUS, MORNING_STEPS, HELP_FLOWS, HELP_TAGS, helpPlainText } from '../../docs/app/help_content.js';

const NAV_HTML = readFileSync(new URL('../../docs/dashboard.html', import.meta.url), 'utf8');

test("아침 10분 사용법: 홈 '지금 확인할 것' → 검수 '오늘 먼저 볼 20개' → 내 목록 관심 팀 변화, 순서대로 3단계", () => {
  assert.equal(MORNING_STEPS.length, 3);
  assert.deepEqual(MORNING_STEPS.map(s => s.href), ['#/home', '#/review', '#/mine']);
  assert.match(MORNING_STEPS[0].text, /지금 확인할 것/);
  assert.match(MORNING_STEPS[1].text, /오늘 먼저 볼 20개/);
  assert.match(MORNING_STEPS[2].text, /관심 팀/);
  assert.ok(MORNING_STEPS.every(s => /\d+분/.test(s.minutes)));
});

test('메뉴 설명이 왼쪽 메뉴 항목을 빠짐없이 덮음 (화면 이름 그대로)', () => {
  const navHrefs = [...NAV_HTML.matchAll(/class="nav-link[^"]*" href="(#\/[a-z/]+)"/g)].map(m => m[1])
    .map(h => h.replace(/\/(backtest|quality|sql)$/, '/backtest'));
  const covered = new Set(HELP_MENUS.map(m => m.href.replace(/\/(backtest|quality|sql)$/, '/backtest')));
  for (const h of new Set(navHrefs)) assert.ok(covered.has(h), `메뉴 ${h} 설명 없음`);
});

test('5분 안에 읽는 길이 (글자 2,600자 이하) · 스크린샷 없이 단추 이름으로', () => {
  const text = helpPlainText();
  assert.ok(text.length <= 2600, `길이 ${text.length}`);
  for (const btn of ['☆ 담기', '☆ 이 조건 담기', '검수 결과 올리기', '개발 중 의견', '데이터 오류 신고']) assert.ok(text.includes(btn), btn);
  assert.ok(HELP_FLOWS.length >= 2 && HELP_FLOWS.length <= 5);   // 12-01 '여러 팀 비교하기' 더해 5
  assert.ok(HELP_TAGS.length >= 3);
});

test("검수 결과 올리기 쓰는 법: 판정 → '검수 결과 올리기'(GitHub 이슈) → 반영되면 규칙 학습, 세 단계 (2026-11-29)", () => {
  const flow = HELP_FLOWS.find(f => f.title === '검수 결과 올리기');
  assert.ok(flow, '흐름 있음');
  assert.match(flow.text, /①[\s\S]*②[\s\S]*③/);
  assert.match(flow.text, /GitHub 이슈/);
  assert.match(flow.text, /개인정보/);
  assert.doesNotMatch(helpPlainText(), /내보내기/, '옛 단추 이름(검수 결과 내보내기)이 남지 않음');
});

test('어려운 안쪽 말이 없음', () => {
  assert.doesNotMatch(helpPlainText(), /백지|갈래|정답|체급|맥락 매체|발굴 매체|같은 집안|추정·약함/);
});

test("여러 팀 비교하기 쓰는 법: ⇄로 담기 → 최대 10팀 · 지표·기간 → 산점도·나란히 보기, 세 줄 (2026-12-01)", () => {
  const flow = HELP_FLOWS.find(f => f.title === '여러 팀 비교하기');
  assert.ok(flow, '흐름 있음');
  assert.match(flow.text, /①[\s\S]*②[\s\S]*③/);
  assert.match(flow.text, /10팀/);
  assert.match(flow.text, /⇄/);
});
