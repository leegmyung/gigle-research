// 도시 화면 계산(city_trend.js) — 최근 12개월 추세 · 공연장 사다리(작은 곳→큰 곳) · 이 도시 기반 신인 후보 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { baseCandidates, cityTrend, venueLadder } from '../../docs/app/city_trend.js';

test('최근 12개월 추세: 공연 날짜·출연 팀을 지난 12개월과 비교', () => {
  const monthly = { '2025-11': 5, '2025-12': 10, '2026-06': 30, '2026-11': 20, '2024-12': 99 };
  const t = cityTrend({ monthly, teams_1y: 40, teams_prev_1y: 32 }, '2026-11-29');
  assert.equal(t.nights12, 60);           // 2025-12 ~ 2026-11 (10 + 30 + 20)
  assert.equal(t.nightsPrev, 104);        // 2024-12 ~ 2025-11
  assert.equal(t.teams, 40);
  assert.equal(t.teamsPrev, 32);
  assert.match(t.text, /공연 날짜 60일/);
  assert.match(t.text, /지난 12개월 104일보다 -42%/);
  assert.match(t.text, /출연 팀 40팀 \(지난해 32팀\)/);
  const fresh = cityTrend({ monthly: { '2026-10': 3 }, teams_1y: 2 }, '2026-11-29');
  assert.match(fresh.text, /지난 12개월 기록 없음/);
});

test('공연장 사다리: 이 도시 공연장을 작은 곳→큰 곳, 칸마다 최근 12개월 공연 많은 순', () => {
  const venues = {
    큰홀: { city: '부산', tier: 'L', capacity: 500, discovery: { nights_12m: 40 }, scene: 'indie' },
    작은클럽: { city: '부산', tier: 'S', capacity: 120, discovery: { nights_12m: 80 }, scene: 'indie' },
    작은바: { city: '부산', tier: 'S', capacity: 60, discovery: { nights_12m: 90 } },
    모름: { city: '부산', tier: null, discovery: { nights_12m: 3 } },
    조용: { city: '부산', tier: 'M', discovery: { nights_12m: 0 } },            // 최근 12개월 0 → 뺌
    서울곳: { city: '서울', tier: 'S', discovery: { nights_12m: 100 } },
    '@기획': { city: '부산', tier: 'S', discovery: { nights_12m: 50 } },
  };
  const ladder = venueLadder(venues, '부산');
  assert.deepEqual(ladder.map(s => s.tier), ['S', 'L', '']);
  assert.deepEqual(ladder[0].venues.map(v => v.name), ['작은바', '작은클럽']);
  assert.match(ladder[0].label, /소형/);   // 2026-11-29 용어 통일 (easy_terms.VENUE_SIZE)
  assert.equal(ladder[2].label, '크기 모름');
});

test('이 도시 기반 신인 후보: 지방 도시는 지방 기반(local)만, 서울은 서울 기반만, 순위 유지', () => {
  const rows = [{ team_key: 'a' }, { team_key: 'b' }, { team_key: 'c' }, { team_key: 'd' }];
  const cities = new Map([
    ['a', { home_city: '부산', base: 'local', home_share_2y: 0.8, nights_2y: 10 }],
    ['b', { home_city: '부산', base: 'mixed' }],
    ['c', { home_city: '서울', base: 'seoul' }],
    ['d', { home_city: '부산', base: 'local', home_share_2y: 0.5, nights_2y: 4 }],
  ]);
  assert.deepEqual(baseCandidates(rows, cities, '부산').map(r => [r.team_key, r.rank]), [['a', 1], ['d', 4]]);
  assert.deepEqual(baseCandidates(rows, cities, '서울').map(r => r.team_key), ['c']);
  assert.deepEqual(baseCandidates(rows, new Map(), '부산'), []);
});
