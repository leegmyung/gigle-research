// 발굴 '주목 이유' — 그 팀만의 다른 점을 앞에 (2026-11-29 2차). 상위 100팀 다수에 나오는 이유는 뒤로,
// 드문 이유(선정 단계·첫 발매 N개월·지방 기반·큰 무대 첫 출연)를 먼저 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { whyFacts, whyParts, rankWhyLines } from '../../docs/app/why_rank.js';

const CTX = { asOf: '2026-11-27', ladderTeams: { b: { first: 'S', max: 'M', steps: 1, rise_date: '2026-08-10' }, c: { first: 'S', max: 'M', steps: 1, rise_date: '2023-01-01' } } };
const common = { venues: 7, pts_venues: 1, peer_winner: 1, pts_winner: 1, outlets: 1, pts_outlets: 1 };

test('이유 재료: 기존 점수 재료 + 첫 발매 N개월 · 지방 기반 · 최근 1년 큰 무대 첫 출연', () => {
  const keys = parts => parts.map(p => p.key);
  assert.deepEqual(keys(whyParts({ team_key: 'a', ...common }, CTX)), ['venues', 'winner', 'outlets']);
  const b = whyParts({ team_key: 'b', ...common, best_stage: 3, pts_stage: 1, first_release: '2026-02-01', home_city: '부산' }, CTX);
  assert.deepEqual(b.map(p => p.text), ['최근 2년 공연장 7곳', '선정 3단계', '수상 팀과 같은 무대', '신인 소개 매체 1곳',
    '첫 발매 9개월', '부산 기반', '중형 무대 첫 출연 (2026-08)']);
  const c = whyParts({ team_key: 'c', first_release: '2020-01-01', home_city: '서울' }, CTX);
  assert.deepEqual(c, [], '오래된 첫 발매·서울·옛날 무대 오름은 이유가 아님');
});

test('목록에서 드문 이유가 앞으로, 다수 공통 이유는 뒤로 — 최대 3개', () => {
  const rows = [
    { team_key: 'a', ...common },
    { team_key: 'b', ...common, home_city: '부산' },
    { team_key: 'd', ...common, best_stage: 3, pts_stage: 1 },
    { team_key: 'e', ...common },
  ];
  const lines = rankWhyLines(rows, { asOf: CTX.asOf });
  assert.equal(lines.get('b'), '부산 기반 · 최근 2년 공연장 7곳 · 수상 팀과 같은 무대');
  assert.equal(lines.get('d'), '선정 3단계 · 최근 2년 공연장 7곳 · 수상 팀과 같은 무대');
  assert.equal(lines.get('a'), '최근 2년 공연장 7곳 · 수상 팀과 같은 무대 · 신인 소개 매체 1곳', '드문 이유가 없으면 원래 순서');
});

test('이유가 하나도 없으면 줄을 만들지 않음(부른 쪽이 원래 문장을 씀)', () => {
  const lines = rankWhyLines([{ team_key: 'z' }], CTX);
  assert.equal(lines.has('z'), false);
});

test("숫자 이유는 '목록에서 이 값 이상인 팀 비율'로 드묾을 잼 — 매체 1곳(흔함)보다 공연장 11곳(최다)이 앞", () => {
  const base = { venues: 4, pts_venues: 1, outlets: 1, pts_outlets: 1 };
  const rows = [
    { team_key: 'top', ...base, venues: 11 },
    { team_key: 'r2', ...base, venues: 5 },
    { team_key: 'r3', ...base, venues: 4 },
    { team_key: 'r4', ...base, venues: 6, outlets: 3 },
  ];
  const lines = rankWhyLines(rows, { asOf: CTX.asOf });
  assert.equal(lines.get('top'), '최근 2년 공연장 11곳 · 신인 소개 매체 1곳');
  assert.equal(lines.get('r4'), '신인 소개 매체 3곳 · 최근 2년 공연장 6곳');
  assert.equal(lines.get('r3'), '최근 2년 공연장 4곳 · 신인 소개 매체 1곳', '둘 다 흔하면 원래 순서');
});

test("늦깎이(teams.csv late_bloomer): '늦깎이 (2006년 데뷔)' — 드문 이유라 앞에 (2026-11-29)", () => {
  const p = whyParts({ team_key: 'k', late_bloomer: true, first_release: '2006-01-01', ...common }, CTX);
  assert.ok(p.some(x => x.key === 'late' && x.text === '늦깎이 (2006년 데뷔)'));
  assert.ok(whyParts({ team_key: 'k', late_bloomer: true }, CTX).some(x => x.text === '늦깎이'), '데뷔일 모르면 늦깎이만');
  assert.equal(whyParts({ team_key: 'k', late_bloomer: false, ...common }, CTX).some(x => x.key === 'late'), false);
  const lines = rankWhyLines([
    { team_key: 'k', late_bloomer: true, first_release: '2006-01-01', ...common },
    { team_key: 'a', ...common }, { team_key: 'b', ...common },
  ], { asOf: CTX.asOf });
  assert.match(lines.get('k'), /^늦깎이 \(2006년 데뷔\) · /);
});

test('whyFacts: 화면 상태(첫 발매·활동 도시·늦깎이 목록)로 줄에 이유 재료를 채운 새 객체 (원본은 그대로)', () => {
  const state = {
    firstReleaseByTeam: new Map([['a', '2025-02-01']]),
    teamCitiesByTeam: new Map([['a', { home_city: '부산' }]]),
    lateBloomers: new Set(['a']),
  };
  const r = { team_key: 'a', score: 1 };
  const out = whyFacts(r, state);
  assert.deepEqual(out, { team_key: 'a', score: 1, first_release: '2025-02-01', home_city: '부산', late_bloomer: true });
  assert.deepEqual(r, { team_key: 'a', score: 1 });
  assert.deepEqual(whyFacts({ team_key: 'z', first_release: '2020-01-01' }, {}), { team_key: 'z', first_release: '2020-01-01', home_city: '', late_bloomer: false });
});

test("점수 v3: 최근 1년 발매 수가 후보 평균보다 많으면(pts_release > 0) '최근 1년 발매 N건' (2026-12-01)", () => {
  const p = whyParts({ team_key: 'r', rel12: 6, pts_release: 1.8 }, CTX);
  assert.deepEqual(p.map(x => [x.key, x.level, x.text]), [['release', 6, '최근 1년 발매 6건']]);
  assert.equal(whyParts({ team_key: 'r', rel12: 1, pts_release: -0.2 }, CTX).length, 0, '평균보다 적으면 이유 아님');
  assert.equal(whyParts({ team_key: 'r', rel12: 0, pts_release: 0 }, CTX).length, 0);
});
