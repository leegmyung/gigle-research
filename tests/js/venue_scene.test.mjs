// 공연장 인디/대형 보기 (2026-11-29): venue_profiles.scene — 목록 기본은 인디만, 시·도 지도 숫자는 전체/인디 단추. node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { aggregateVenuesBySido } from '../../docs/app/components/region_map.js';

const VENUES = {
  롤링홀: { city: '서울', scene: 'indie', monthly: { '2026-10': 10, '2026-11': 5 }, teams_1y: 40 },
  KSPO: { city: '서울', scene: 'mainstream', monthly: { '2026-11': 3 }, teams_1y: 3 },
  오방가르드: { city: '부산', scene: 'indie', monthly: { '2024-01': 9 }, teams_1y: 0 },
  어딘가: { city: '', scene: 'indie', monthly: { '2026-11': 1 } },
};

test('시·도 합계: 공연장 수·최근 12개월 공연 날짜 (scene 고르면 그것만)', () => {
  const all = aggregateVenuesBySido(VENUES, '2026-11-29');
  assert.equal(all.bySido.서울.venues, 2);
  assert.equal(all.bySido.서울.nights, 18);
  assert.equal(all.bySido.부산.nights, 0);              // 12개월 밖
  const indie = aggregateVenuesBySido(VENUES, '2026-11-29', { scene: 'indie' });
  assert.equal(indie.bySido.서울.venues, 1);
  assert.equal(indie.bySido.서울.nights, 15);
  assert.deepEqual(indie.unknown, ['어딘가']);
});

test('팀 수는 공연장별로 더하면 겹치므로 넘겨준 도시 기준 값을 그대로 쓴다', () => {
  const r = aggregateVenuesBySido(VENUES, '2026-11-29', { scene: 'indie', teamsBySido: { 서울: { teams: 99 } } });
  assert.equal(r.bySido.서울.teams, 99);
  assert.equal(r.bySido.부산.teams, 0);
});

const src = f => readFileSync(new URL(`../../docs/app/views/${f}`, import.meta.url), 'utf8');

test('공연장 목록: 대형·대중 공연장은 기본으로 숨기고 \'대형까지 전체\'를 고르면 보임 (2026-11-29 필터 정리)', async () => {
  const s = src('venues_list.js');
  const { VL_DEFAULTS } = await import('../../docs/app/venue_filters.js');
  assert.equal(VL_DEFAULTS.scope, 'indie');
  assert.match(s, /st\.scope === 'all' \|\| v\.scene !== 'mainstream'/);
  assert.match(s, /data-vl-scope/);
});

test('도시 목록 지도: 인디/전체 단추', () => {
  const s = src('city.js');
  assert.match(s, /data-map-scope="indie"/);
  assert.match(s, /data-map-scope="all"/);
  assert.match(s, /aggregateVenuesBySido\(/);
});
