// 팀 머리 정리 (2026-11-29) — 이름 아래 사실 줄: 발굴 단계 · 장르 · 첫 발매(+늦깎이) · 지역, 탭 순서 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { isLateBloomer, renderTeamFactsHtml } from '../../docs/app/views/team_head.js';
import { TEAM_TABS } from '../../docs/app/state.js';

const base = { teamKey: 't', stageInfo: { stage: 2 }, rc: null, homeCity: '부산', cityInfo: null, hasCityData: true, firstRelease: '2025-10-07', genre: '록·밴드' };
const order = (html, labels) => labels.map(l => html.indexOf(`>${l}<`));

test('사실 줄 순서: 발굴 단계 → 장르 → 첫 발매 → 지역, 첫 발매는 연·월까지', () => {
  const html = renderTeamFactsHtml(base);
  const idx = order(html, ['발굴 단계', '장르', '첫 발매', '지역']);
  assert.ok(idx.every(i => i >= 0), idx.join(','));
  assert.deepEqual([...idx].sort((a, b) => a - b), idx, '순서');
  assert.match(html, /2025년 10월/);
  assert.match(html, /stage/i, '단계 꼬리표(stageBadgeHtml)');
});

test("늦깎이: late_bloomer 가 참이면 첫 발매 옆 '늦깎이' 꼬리표(설명은 마우스 올림), 아니면 없음", () => {
  assert.match(renderTeamFactsHtml({ ...base, lateBloomer: true }), /첫 발매<\/span>2025년 10월 <span class="gig-base-chip late-chip" title="[^"]+">늦깎이<\/span>/);
  assert.doesNotMatch(renderTeamFactsHtml(base), /늦깎이/);
  for (const v of [true, 'true', 'TRUE', '1', 1, 'yes']) assert.equal(isLateBloomer({ late_bloomer: v }), true, String(v));
  for (const v of [false, 'false', '0', 0, '', null, undefined]) assert.equal(isLateBloomer({ late_bloomer: v }), false, String(v));
  assert.equal(isLateBloomer(null), false);
});

test('장르를 모르면 장르 칸 없음, 단계를 모르면 단계 칸 없음(빈 칸 문구 늘리지 않음)', () => {
  const html = renderTeamFactsHtml({ ...base, genre: '미분류', stageInfo: null });
  assert.doesNotMatch(html, />장르</);
  assert.doesNotMatch(html, />발굴 단계</);
});

test("탭 순서: 개요('지금까지') → 공연(지도) → 영상(바로 듣기·보기) 먼저", () => {
  assert.deepEqual(TEAM_TABS.slice(0, 3), ['overview', 'gigs', 'videos']);
  assert.equal(TEAM_TABS.length, 7);
});
